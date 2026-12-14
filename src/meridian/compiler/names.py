"""Deterministic names for Remnawave-owned resources."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Sequence
from typing import Annotated

from pydantic import Field

REMNAWAVE_DISPLAY_NAME_PATTERN = r"^[A-Za-z0-9_ -]+$"
REMNAWAVE_USERNAME_PATTERN = r"^[A-Za-z0-9_-]+$"
REMNAWAVE_SHORT_NAME_MAX_LENGTH = 30
REMNAWAVE_TEMPLATE_NAME_MAX_LENGTH = 255
REMNAWAVE_USERNAME_MAX_LENGTH = 36
REMNAWAVE_HOST_REMARK_MAX_LENGTH = 100

_PROTOCOL_LABELS = {"reality": "Reality", "xhttp": "XHTTP", "wss": "WebSocket", "hysteria2": "Hysteria2"}
# What tells same-protocol entries apart: the ClientHello, or how the path travels.
_PATH_DETAILS = {"wss": "CDN", "hysteria2": "UDP"}
_FINGERPRINT_LABELS = {
    "chrome": "Chrome",
    "firefox": "Firefox",
    "safari": "Safari",
    "ios": "iOS",
    "android": "Android",
    "edge": "Edge",
    "random": "Random",
    "randomized": "Randomized",
}

RemnawaveConfigProfileName = Annotated[
    str,
    Field(
        min_length=2,
        max_length=REMNAWAVE_SHORT_NAME_MAX_LENGTH,
        pattern=REMNAWAVE_DISPLAY_NAME_PATTERN,
    ),
]
RemnawaveNodeName = Annotated[
    str,
    Field(
        min_length=3,
        max_length=REMNAWAVE_SHORT_NAME_MAX_LENGTH,
        pattern=REMNAWAVE_DISPLAY_NAME_PATTERN,
    ),
]
RemnawaveSquadName = Annotated[
    str,
    Field(
        min_length=2,
        max_length=REMNAWAVE_SHORT_NAME_MAX_LENGTH,
        pattern=REMNAWAVE_DISPLAY_NAME_PATTERN,
    ),
]
RemnawaveTemplateName = Annotated[
    str,
    Field(
        min_length=2,
        max_length=REMNAWAVE_TEMPLATE_NAME_MAX_LENGTH,
        pattern=REMNAWAVE_DISPLAY_NAME_PATTERN,
    ),
]
RemnawaveUsername = Annotated[
    str,
    Field(
        min_length=3,
        max_length=REMNAWAVE_USERNAME_MAX_LENGTH,
        pattern=REMNAWAVE_USERNAME_PATTERN,
    ),
]


def profile_name(workload_id: str) -> str:
    """Return the stable Config Profile name for one workload."""
    return _workload_name(workload_id)


def node_name(workload_id: str) -> str:
    """Return the stable Node name for one workload."""
    return _workload_name(workload_id)


def internal_squad_name(identity: str, label: str) -> str:
    """Fit a named access-control group inside Remnawave's short-name limit."""
    return _bounded_display_name(
        label,
        identity=f"internal-squad:{identity}",
        max_length=REMNAWAVE_SHORT_NAME_MAX_LENGTH,
        force_digest=True,
    )


def external_squad_name(identity: str) -> str:
    """Return the stable external delivery-group name."""
    return _bounded_display_name(
        f"Meridian v4 {identity}",
        identity=f"external-squad:{identity}",
        max_length=REMNAWAVE_SHORT_NAME_MAX_LENGTH,
    )


def subscription_template_name(template_id: str, template_type: str) -> str:
    """Return a stable subscription-template name using the API-safe display charset."""
    label = template_type.replace("_", " ").title()
    if template_type == "XRAY_JSON":
        label = "Xray JSON"
    elif template_type == "SINGBOX":
        label = "sing-box"
    return _bounded_display_name(
        f"Meridian v4 {template_id} {label}",
        identity=f"subscription-template:{template_id}:{template_type}",
        max_length=REMNAWAVE_TEMPLATE_NAME_MAX_LENGTH,
    )


def host_remark(protocol: str, *, fingerprint: str = "", place: str = "", via: str = "") -> str:
    """Name a subscription entry the way a user picks one: method, then what sets it apart.

    *place* names the exit (see :func:`exit_places`); *via* names the relay an entry enters
    through. Examples: ``🇩🇪 DE · Reality · Chrome``, ``finland · XHTTP · Firefox``,
    ``Reality · Chrome via moscow``, ``WebSocket · CDN``, ``Hysteria2 · UDP``.
    """
    detail = _PATH_DETAILS.get(protocol) or fingerprint_label(fingerprint)
    remark = " · ".join(part for part in (place, _PROTOCOL_LABELS[protocol], detail) if part)
    return f"{remark} via {via}" if via else remark


def exit_places(exits: Sequence[tuple[str, str] | tuple[str, str, str]]) -> dict[str, str]:
    """Name each exit in its subscription entries from ``(exit_id, region[, display_name])`` tuples.

    A known country reads ``🇩🇪 DE``; two exits in one country keep the flag and fall
    back to their display names (``🇩🇪 main``). Without a country an exit is named by its
    display name, and only when the fleet has several.
    """
    normalized = [(item[0], item[1], item[2] if len(item) == 3 and item[2] else item[0]) for item in exits]
    regions = [region for _, region, _ in normalized if region]
    places: dict[str, str] = {}
    for exit_id, region, label in normalized:
        if region and regions.count(region) == 1:
            places[exit_id] = f"{country_flag(region)} {region}"
        elif region:
            places[exit_id] = f"{country_flag(region)} {label}"
        else:
            places[exit_id] = label if len(normalized) > 1 else ""
    return places


def country_flag(code: str) -> str:
    """The emoji flag for an ISO 3166-1 alpha-2 code (regional indicator pair)."""
    return "".join(chr(0x1F1E6 + ord(letter) - ord("A")) for letter in code.upper())


def fingerprint_label(fingerprint: str) -> str:
    """Display name of a TLS fingerprint, as subscription entries show it."""
    return _FINGERPRINT_LABELS.get(fingerprint, fingerprint)


def service_username(edge_id: str) -> str:
    """Return a collision-resistant service username within the 36-character cap."""
    prefix = "meridian_svc_"
    digest = _digest(f"service-user:{edge_id}")
    slug = re.sub(r"[^a-z0-9_-]+", "-", edge_id.lower()).strip("_-") or "edge"
    slug_length = REMNAWAVE_USERNAME_MAX_LENGTH - len(prefix) - len(digest) - 1
    slug = slug[:slug_length].rstrip("_-") or "edge"
    return f"{prefix}{slug}_{digest}"


def _workload_name(workload_id: str) -> str:
    return _bounded_display_name(
        f"Meridian v4 {workload_id}",
        identity=f"workload:{workload_id}",
        max_length=REMNAWAVE_SHORT_NAME_MAX_LENGTH,
    )


def _bounded_display_name(
    value: str,
    *,
    identity: str,
    max_length: int,
    force_digest: bool = False,
) -> str:
    stripped = value.strip()
    normalized = re.sub(r"[^A-Za-z0-9_ -]+", "-", stripped)
    normalized = re.sub(r" +", " ", normalized).strip(" _-") or "Meridian"
    if not force_digest and normalized == stripped and len(normalized) <= max_length:
        return normalized

    digest_input = identity + "\0" + stripped
    suffix = f"-{_digest(digest_input)}"
    stem = normalized[: max_length - len(suffix)].rstrip(" _-") or "M4"
    return f"{stem}{suffix}"


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:8]
