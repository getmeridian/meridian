"""Read VLESS/VMess clients from a 3x-ui SQLite backup; never change the backup."""

from __future__ import annotations

import json
import re
import sqlite3
from collections import defaultdict
from collections.abc import Mapping, Sequence
from contextlib import closing
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

from pydantic import ValidationError

from meridian.control.models import SUB_TOKEN_PATTERN, USERNAME_PATTERN, UserImport, UserImportBatch, UserRecord
from meridian.core.client_limits import NEVER_EXPIRES_YEAR
from meridian.migrate import MigrationError


@dataclass(frozen=True)
class ReadBackup:
    batch: UserImportBatch
    aliases: dict[str, str] = field(repr=False)
    notes: dict[str, list[str]] = field(default_factory=dict)
    unreadable: list[str] = field(default_factory=list)


def _error(message: str) -> MigrationError:
    return MigrationError(message, category="user")


def _timestamp(value: Any) -> str | None:
    milliseconds = int(value or 0)  # 3x-ui stores Unix milliseconds.
    if milliseconds <= 0:
        return None
    date = datetime.fromtimestamp(milliseconds / 1000, UTC)
    return date.strftime("%Y-%m-%dT%H:%M:%SZ") if date.year < NEVER_EXPIRES_YEAR else None


def _positive_min(values: Sequence[int]) -> int:
    return min((value for value in values if value > 0), default=0)


def _read_rows(path: str) -> list[dict]:
    """Use actual 3x-ui client records, not the `users` table (panel administrators)."""
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if "inbounds" not in tables or "client_traffics" not in tables:
            raise _error("Not a supported 3x-ui backup: inbounds and client_traffics tables are required.")
        traffic: dict[tuple[int, str], dict] = {}
        for row in db.execute("SELECT * FROM client_traffics"):
            record = dict(row)
            key = (record["inbound_id"], record["email"])
            if key in traffic:
                raise _error("The backup contains duplicate traffic rows for a client/inbound.")
            traffic[key] = record
        clients: list[dict] = []
        if {"clients", "client_inbounds"} <= tables:
            # Current 3x-ui: the client record is authoritative; memberships identify
            # which VLESS/VMess inbounds really serve it.
            entries = db.execute(
                "SELECT c.*, i.id AS inbound_id, i.enable AS inbound_enabled "
                "FROM clients c JOIN client_inbounds ci ON ci.client_id = c.id "
                "JOIN inbounds i ON i.id = ci.inbound_id "
                "WHERE i.protocol IN ('vless', 'vmess') ORDER BY i.id, c.id"
            )
            traffic_by_email = {email: item for (_inbound, email), item in traffic.items()}
            for row in entries:
                c = dict(row)
                clients.append(
                    {
                        "id": c["uuid"],
                        "email": c["email"],
                        "subId": c["sub_id"],
                        "enable": c["enable"],
                        "expiryTime": c["expiry_time"],
                        "totalGB": c["total_gb"],
                        "comment": c.get("comment", ""),
                        "created_at": c.get("created_at", 0),
                        "reset": c.get("reset", 0),
                        "reset_day": c.get("reset_day", 0),
                        "reset_weekday": c.get("reset_weekday", 0),
                        "reset_max": c.get("reset_max", 0),
                        "trafficReset": c.get("traffic_reset", "never"),
                        "traffic": traffic.get((c["inbound_id"], c["email"]), traffic_by_email.get(c["email"], {})),
                        "inbound_enabled": bool(c["inbound_enabled"]),
                    }
                )
        else:
            # Older versions keep identity settings in each inbound JSON.
            for row in db.execute("SELECT id, protocol, settings, enable FROM inbounds ORDER BY id"):
                if row["protocol"] not in {"vless", "vmess"}:
                    continue
                settings = json.loads(row["settings"])
                for client in settings.get("clients", []):
                    client = dict(client)
                    email = client.get("email", "")
                    client["inbound_enabled"] = bool(row["enable"])
                    client["traffic"] = traffic.get((row["id"], email), {})
                    clients.append(client)
        return clients


def read_backup_users(path: str, *, wanted: Sequence[str] = (), replace: bool = False) -> ReadBackup:
    """Review real inbound clients and traffic; fail closed on conflicting identities."""
    try:
        rows = _read_rows(path)
    except (sqlite3.Error, OSError, TypeError, KeyError, ValueError, AttributeError) as exc:
        raise _error("Could not read the supported 3x-ui SQLite backup schema.") from exc
    groups: dict[str, list[dict]] = defaultdict(list)
    token_owner: dict[str, str] = {}
    name_owner: dict[str, str] = {}
    unreadable: list[str] = []
    for row in rows:
        name = str(row.get("email") or "")
        token = str(row.get("subId") or "")
        try:
            uuid = str(UUID(str(row.get("id") or "")))
        except (ValueError, AttributeError):
            unreadable.append(name or "unnamed client")
            continue
        if not re.fullmatch(SUB_TOKEN_PATTERN, token) or not re.fullmatch(USERNAME_PATTERN, name):
            unreadable.append(name or "unnamed client")
            continue
        if token_owner.setdefault(token.casefold(), uuid) != uuid:
            raise _error("Two different client UUIDs share a subscription token; refusing the entire import.")
        if name_owner.setdefault(name.casefold(), uuid) != uuid:
            raise _error("Two different client UUIDs share a username; refusing the entire import.")
        groups[uuid].append(row)
    missing = set(wanted) - {str(row.get("email") or "") for row in rows}
    if missing:
        raise _error("Requested client names were not found in the backup.")
    imports: list[UserImport] = []
    aliases: dict[str, str] = {}
    notes: dict[str, list[str]] = {}
    for uuid, group in sorted(groups.items()):
        selected = [row for row in group if not wanted or row["email"] in wanted]
        if not selected:
            continue
        # First inbound order determines canonical credentials; use the explicit name if requested.
        canonical = selected[0]
        name, token = canonical["email"], canonical["subId"]
        try:
            limits = []
            expiries = []
            counts = []
            lifetime = []
            disabled = False
            schedules = set()
            for row in group:
                stats = row["traffic"]
                source_limits = [int(row.get("totalGB", 0) or 0), int(stats.get("total", 0) or 0)]
                source_expiries = [int(row.get("expiryTime", 0) or 0), int(stats.get("expiry_time", 0) or 0)]
                if any(value < 0 for value in source_limits + source_expiries):
                    raise _error(
                        f"Client {name!r} has a negative limit or deferred expiry; resolve it before importing."
                    )
                used = int(stats.get("up", 0) or 0) + int(stats.get("down", 0) or 0)
                if used < 0:
                    raise ValueError("negative counters")
                limits.extend(source_limits)
                expiries.extend(source_expiries)
                counts.append(used)
                lifetime.append(max(used, int(stats.get("all_time", 0) or 0)))
                disabled |= not bool(row.get("enable", False)) or not bool(stats.get("enable", True))
                disabled |= not row["inbound_enabled"]
                if any(
                    int(stats.get(key, row.get(key, row.get(camel, 0))) or 0)
                    for key, camel in (
                        ("reset", "reset"),
                        ("reset_day", "resetDay"),
                        ("reset_weekday", "resetWeekday"),
                        ("reset_max", "resetMax"),
                    )
                ):
                    raise _error(f"Client {name!r} uses an automatic renewal schedule; resolve it before importing.")
                schedules.add(str(row.get("trafficReset", "never") or "never"))
            if schedules != {"never"}:
                raise _error(f"Client {name!r} uses a traffic reset schedule; resolve it before importing.")
            limit, expiry = _positive_min(limits), _positive_min(expiries)
            imports.append(
                UserImport(
                    username=name,
                    uuid=canonical["id"],
                    sub_token=token,
                    status="disabled" if disabled else "active",
                    expire_at=_timestamp(expiry),
                    traffic_limit_bytes=limit,
                    used_traffic_bytes=max(counts),
                    lifetime_traffic_bytes=max(lifetime),
                    created_at=_timestamp(canonical.get("created_at")),
                    note=str(canonical.get("comment") or ""),
                )
            )
        except (TypeError, ValueError, OverflowError, OSError) as exc:
            raise _error(f"Client {name!r} has unsupported or malformed account values.") from exc
        if len(group) > 1:
            notes[name] = [
                "Merged duplicate UUID; preserved every old token, maximum recorded traffic and strictest access."
            ]
        for row in group:
            aliases[row["subId"]] = token
    try:
        batch = UserImportBatch(users=imports, replace=replace)
    except ValidationError as exc:
        raise _error("The backup cannot form a unique import batch.") from exc
    return ReadBackup(batch, aliases, notes, sorted(set(unreadable)))


def legacy_locations(old_port: int, old_path: str, aliases: Mapping[str, str], *, service_port: int = 3000) -> str:
    """Generate private includes for the operator's existing TLS/HTTP server and fallback."""
    if not (1 <= old_port <= 65535 and 1 <= service_port <= 65535):
        raise _error("Port must be between 1 and 65535.")
    if not re.fullmatch(r"/(?:[A-Za-z0-9._~-]+/)*", old_path) or any(p in {".", ".."} for p in old_path.split("/")):
        raise _error("Old subscription path must be a literal prefix ending with '/'.")
    lines = [
        f"# Include inside the existing public subscription server on port {old_port}.",
        "# Keep its TLS certificates and existing fallback locations. This file contains private tokens.",
    ]
    for old, new in sorted(aliases.items()):
        if not all(re.fullmatch(SUB_TOKEN_PATTERN, token) for token in (old, new)):
            raise _error("Invalid subscription token in legacy mapping.")
        lines.extend(
            [
                f"location = {old_path}{old} {{",
                f"    proxy_pass http://127.0.0.1:{service_port}/sub/{new};",
                "    proxy_set_header Host $host;",
                "    access_log off;",
                "    error_log /dev/null crit;",
                "}",
            ]
        )
    return "\n".join(lines) + "\n"


def conflicts_with_existing(batch: UserImportBatch, existing: Sequence[UserRecord]) -> list[str]:
    """Review collisions (the service transaction is the final authority)."""
    conflicts = []
    for user in batch.users:
        for other in existing:
            same_name = user.username.casefold() == other.username.casefold()
            same_uuid = user.uuid.casefold() == other.uuid.casefold()
            same_token = user.sub_token.casefold() == other.sub_token.casefold()
            if (same_name and not batch.replace and not (same_uuid and same_token)) or (
                not same_name and (same_uuid or same_token)
            ):
                conflicts.append(user.username)
                break
    return conflicts
