"""Read a 3x-ui panel backup (SQLite) into reviewed Meridian imports without touching the panel.

The panel's own inbounds are never carried over: Meridian builds its own listeners and the
backup is read as a plain SQLite file (the panel stays untouched, the old subscription
address keeps working when the operator keeps serving it). Users become `UserImport` rows
-- UUID, subscription id, status, limits, expiry and traffic included -- so every link a
person already has keeps working under Meridian.

The reader is pure: it opens the backup read-only, maps rows, and reports what it would
create. The caller (CLI or tests) decides dry-run versus transactional apply, and the
import batch is all-or-nothing by construction (`UserImportBatch` refuses duplicates and
`replace=False` refuses overwriting an existing Meridian user).
"""

from __future__ import annotations

import sqlite3
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from meridian.control.models import SUB_TOKEN_PATTERN, LimitStrategy, UserImport, UserImportBatch, UserStatus
from meridian.core.client_limits import NEVER_EXPIRES_YEAR
from meridian.migrate import MigrationError

# 3x-ui stores its per-user settings JSON in `users.settings`; the keys below are the ones
# the panel writes (uuid, subId, status, limit, expiry, traffic). Absent keys mean the
# source field is unknown, and the import leaves the Meridian default (no expiry, no
# limit reset strategy beyond the panel's own value) rather than guessing.
SETTINGS_KEYS = (
    "uuid",
    "subId",
    "start_date",
    "expire_date",
    "data_limit",
    "used_traffic",
    "lifetime_used_traffic",
    "last_reset",
    "status",
    "note",
    "tag",
)

# 3x-ui status literals, mapped onto Meridian's statuses.
_STATUSES: dict[str, UserStatus] = {
    "active": "active",
    "disabled": "disabled",
    "limited": "limited",
    "expired": "expired",
}
_STRATEGIES: dict[str, LimitStrategy] = {
    "no_reset": "no_reset",
    "day": "day",
    "week": "week",
    "month": "month",
}
_TIMESTAMP = re.compile(r"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.\d+)?(?:Z|\+00:00)$")


@dataclass(frozen=True)
class ReadBackup:
    """What the backup described, and what it deliberately leaves behind."""

    batch: UserImportBatch
    notes: dict[str, list[str]] = field(default_factory=dict)
    unreadable: list[str] = field(default_factory=list)
    dropped_inbounds: list[str] = field(default_factory=list)


def _timestamp(value: Any) -> str | None:
    match = _TIMESTAMP.match(str(value or "").strip())
    return f"{match[1]}Z" if match else None


def _expiry(value: Any) -> str | None:
    """3x-ui 'never' is a far-future date; Meridian's is no expiry."""
    timestamp = _timestamp(value)
    if timestamp is None or int(timestamp[:4]) >= NEVER_EXPIRES_YEAR:
        return None
    return timestamp


def _settings(row: sqlite3.Row) -> dict[str, Any]:
    """Parse the panel's JSON settings blob defensively; a corrupt blob yields an empty map."""
    raw = row["settings"] if "settings" in row.keys() else None
    if raw is None:
        return {}
    if isinstance(raw, dict):
        return raw
    try:
        parsed = json.loads(raw) if isinstance(raw, str) else {}
    except Exception:
        parsed = {}
    return parsed if isinstance(parsed, dict) else {}


def _username(row: sqlite3.Row, settings: Mapping[str, Any]) -> str:
    """Prefer the panel username, else a safe slug of the uuid; never an empty token."""
    username = (row["username"] if "username" in row.keys() else None) or settings.get("username") or ""
    username = str(username).strip().lower()
    if username and re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,62}", username):
        return username
    uuid = settings.get("uuid") or ""
    slug = re.sub(r"[^a-z0-9]+", "", str(uuid).lower())
    return slug[:12] or "user"


def _sub_token(settings: Mapping[str, Any]) -> str | None:
    token = settings.get("subId") or settings.get("sub_id") or ""
    token = str(token).strip()
    if not token:
        return None
    if not re.fullmatch(SUB_TOKEN_PATTERN, token):
        return None
    return token


def _status(settings: Mapping[str, Any]) -> UserStatus:
    value = str(settings.get("status") or "active").strip().lower()
    return _STATUSES.get(value, "active")


def _strategy(settings: Mapping[str, Any]) -> LimitStrategy:
    value = str(settings.get("traffic_limit_strategy") or "no_reset").strip().lower()
    return _STRATEGIES.get(value, "no_reset")


def read_backup_users(path: str, *, wanted: Sequence[str] = (), replace: bool = False) -> ReadBackup:
    """Map the users found in a 3x-ui backup file into a Meridian import batch.

    `path` is opened read-only; the panel file is never written. Rows without a usable
    subscription id are reported in `unreadable` and skipped (an empty token never
    becomes a Meridian link). Inbounds the panel recorded are listed in `dropped_inbounds`
    and never carried over. `wanted` selects names (empty = every readable user); unknown
    names raise. `replace` is passed through to `UserImportBatch` and defaults to False so
    an existing Meridian user is never overwritten by accident.
    """
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute("SELECT * FROM users").fetchall()
    finally:
        connection.close()

    # Index every row by resolved name; one name may appear several times in a real backup.
    # Rows are merged on (uuid, sub_token): identical (uuid, token) rows are ONE user and the
    # first row wins; the same username carrying a different (uuid, token) is a real conflict
    # and stops the import before anything is written. Two different usernames sharing one
    # (uuid, token) is likewise a true conflict.
    settings_by_row: dict[int, dict[str, Any]] = {}
    rows_by_name: dict[str, list[sqlite3.Row]] = {}
    for row in rows:
        settings = _settings(row)
        settings_by_row[id(row)] = settings
        name = _username(row, settings)
        if name:
            rows_by_name.setdefault(name, []).append(row)

    def identity(settings: Mapping[str, Any]) -> tuple[str, str] | None:
        token = _sub_token(settings)
        uuid = str(settings.get("uuid") or "").strip()
        if token is None or not re.fullmatch(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", uuid):
            return None
        return (uuid, token)

    wanted_names = list(wanted) if wanted else sorted(rows_by_name)
    missing = sorted(set(wanted_names) - set(rows_by_name))
    if missing:
        raise MigrationError(
            "The backup has no user for: " + ", ".join(missing),
            hint="Check the names in the 3x-ui backup, then run the import again.",
            category="user",
        )

    imports: list[UserImport] = []
    notes: dict[str, list[str]] = {}
    unreadable: list[str] = []
    dropped_inbounds: list[str] = []
    merged: dict[str, int] = {}
    seen_identity: dict[tuple[str, str], str] = {}
    for name in wanted_names:
        candidates = rows_by_name[name]
        kept = None
        for row in candidates:
            settings = settings_by_row[id(row)]
            if identity(settings) is None:
                unreadable.append(name)
                continue
            if kept is None:
                kept = row
            elif identity(settings) == identity(settings_by_row[id(kept)]):
                merged[name] = merged.get(name, 0) + 1
            else:
                raise MigrationError(
                    f"The backup has conflicting rows for {name!r} (same username, different UUID or subscription id).",
                    hint="Clean the duplicate in the 3x-ui backup, then run the import again.",
                    category="user",
                )
        if kept is None:
            continue
        if merged.get(name):
            notes.setdefault(name, []).append("identical duplicate rows merged into one user")
        row = kept
        settings = settings_by_row[id(row)]
        token = _sub_token(settings)
        if token is None:
            unreadable.append(name)
            continue
        uuid = str(settings.get("uuid") or "").strip()
        if not re.fullmatch(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", uuid):
            unreadable.append(name)
            continue
        user_identity = (uuid, token)
        previous_name = seen_identity.get(user_identity)
        if previous_name is not None and previous_name != name:
            raise MigrationError(
                f"The backup has two users ({previous_name!r} and {name!r}) sharing one UUID and subscription id.",
                hint="Pick one row with `--user`, or clean the backup and run again.",
                category="user",
            )
        seen_identity[user_identity] = name
        status = _status(settings)
        strategy = _strategy(settings)
        created = _timestamp(settings.get("start_date"))
        if status is None or strategy is None:
            unreadable.append(name)
            continue
        import_user = UserImport(
            username=name,
            display_name=str(row["username"] if "username" in row.keys() else name).strip() or name,
            uuid=uuid,
            sub_token=token,
            status=status,
            expire_at=_expiry(settings.get("expire_date")),
            traffic_limit_bytes=max(0, int(settings.get("data_limit") or 0)),
            traffic_limit_strategy=strategy,
            used_traffic_bytes=max(0, int(settings.get("used_traffic") or 0)),
            lifetime_traffic_bytes=max(0, int(settings.get("lifetime_used_traffic") or 0)),
            traffic_reset_at=_timestamp(settings.get("last_reset")),
            created_at=created,
            note=str(settings.get("note") or ""),
            tag=str(settings.get("tag") or ""),
        )
        imports.append(import_user)
        inbound_blob = row["inbounds"] if "inbounds" in row.keys() else None
        if inbound_blob:
            notes.setdefault(name, []).append("panel inbounds are not imported")

    dropped_inbounds = ["the panel's inbounds (never imported; Meridian builds its own listeners)"]
    try:
        batch = UserImportBatch(users=imports, replace=replace)
    except ValueError as exc:
        raise MigrationError(
            "The backup has duplicate users (same username, UUID, or subscription id).",
            hint="Import a narrower set with `--user`, or clean the backup and run again.",
            category="user",
        ) from exc

    return ReadBackup(batch=batch, notes=notes, unreadable=unreadable, dropped_inbounds=dropped_inbounds)


def block_old_subscription(
    old_port: int,
    old_path: str,
    *,
    new_service_port: int = 3000,
    listen_address: str = "0.0.0.0",
    tls: bool = True,
) -> str:
    """An nginx `server` block that keeps the old subscription address serving new configs.

    The public port, path and token stay exactly as they were; requests are handed to the
    Meridian control service on ``new_service_port`` (its own TLS and app-format agreement
    apply, so a legacy app keeps negotiating its format through the unchanged URL). The
    block is returned as a string the operator drops into ``conf.d``; it is never written
    by the reader itself. ``tls`` wraps the listener in ``listen ... ssl`` (the operator
    points the existing certificate at it) so the old address's certificate survives too.
    """
    if old_port < 1 or old_port > 65535:
        raise MigrationError("The old subscription port must be between 1 and 65535.", category="user")
    if not old_path.startswith("/"):
        raise MigrationError("The old subscription path must start with '/'.", category="user")
    listen = "listen " + listen_address + ":" + str(old_port)
    if tls:
        listen += " ssl"
    lines = [
        "# 3x-ui subscription address kept working after the import. Do not edit the port or path.",
        "server {",
        "    " + listen + ";",
        "    server_name _;",
        "    location = " + old_path + " {",
        "        proxy_pass http://127.0.0.1:" + str(new_service_port) + ";",
        "        proxy_set_header Host $host;",
        "        proxy_set_header X-Real-IP $remote_addr;",
        "        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;",
        "    }",
        "}",
        "",
    ]
    return "\n".join(lines)


def conflicts_with_existing(batch: UserImportBatch, existing_usernames: Sequence[str]) -> list[str]:
    """Names in the batch that already exist and would be overwritten (`replace=False` refuses)."""
    if batch.replace:
        return []
    existing = {name.strip().lower() for name in existing_usernames}
    return [user.username for user in batch.users if user.username.strip().lower() in existing]


class BackupImportOutcome:
    """What a run did: dry-run reports, apply commits or refuses on a conflict."""

    def __init__(self, batch: UserImportBatch, *, dry_run: bool, conflicts: list[str]) -> None:
        self.batch = batch
        self.dry_run = dry_run
        self.conflicts = conflicts

    @property
    def applied(self) -> bool:
        return not self.dry_run and not self.conflicts
