"""Reviewed choices of which published connection methods a fleet or one access profile offers.

An exit publishes one ``ProtocolPathIntent`` per method it can answer (Reality always,
XHTTP/WSS/Hysteria2 when a domain or IPv4 address lets them). ``ConnectionChoices`` lets an
operator narrow what clients may see without removing the path from the topology: the
compiler still runs the listener; subscriptions, connection pages, previews and the
Automatic group omit the methods that are not published for the asking profile.

The setting lives beside delivery (it decides *what* an app receives, not *where* bytes
go) and, like delivery profile policies, is fleet-wide with an optional per-profile
override keyed by access profile id. ``default`` is the unnamed fleet profile; it starts
permissive so a fleet with no ``connection_choices`` block keeps publishing everything.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Literal, Self

from pydantic import Field, model_validator

from meridian.core.models import CoreModel
from meridian.core.protocols import ProtocolKind

TlsFingerprint = Literal["chrome", "firefox", "safari", "ios", "android", "edge", "random", "randomized"]

PROTOCOL_KINDS: tuple[ProtocolKind, ...] = ("reality", "xhttp", "wss", "hysteria2")
FINGERPRINT_KINDS: tuple[TlsFingerprint, ...] = ("chrome", "firefox", "safari", "ios", "android", "edge", "random", "randomized")
FINGERPRINT_COPY_PROTOCOLS: tuple[ProtocolKind, ...] = ("reality", "xhttp")

DEFAULT_PROTOCOL_CHOICES: tuple[ProtocolKind, ...] = PROTOCOL_KINDS
DEFAULT_FINGERPRINT_CHOICE: TlsFingerprint = "chrome"


def canonical_protocol_choices(choices: Sequence[ProtocolKind]) -> list[ProtocolKind]:
    """Published protocols, ordered by protocol priority and never empty."""
    ordered = [protocol for protocol in PROTOCOL_KINDS if protocol in set(choices)]
    if not ordered:
        raise ValueError("Publish at least one connection method.")
    return ordered


def canonical_fingerprint_choice(choice: TlsFingerprint) -> TlsFingerprint:
    if choice not in FINGERPRINT_KINDS:
        raise ValueError(f"Choose a TLS fingerprint from {', '.join(FINGERPRINT_KINDS)}.")
    return choice


class ConnectionProfileChoices(CoreModel):
    """The methods and fingerprint one profile's clients may receive.

    Empty values fall back to the fleet defaults, so a profile block can narrow just one
    axis (only protocols, or only the fingerprint) and leave the rest permissive.
    """

    protocols: list[ProtocolKind] = Field(default_factory=list, min_length=0, max_length=len(PROTOCOL_KINDS))
    fingerprint: TlsFingerprint | None = Field(default=None, exclude_if=lambda value: value is None)

    def __bool__(self) -> bool:
        return bool(self.protocols) or self.fingerprint is not None

    @model_validator(mode="after")
    def reviewed(self) -> Self:
        if self.protocols and len(self.protocols) != len(set(self.protocols)):
            raise ValueError("List each connection method once.")
        return self

    def effective_protocols(self, fleet: Sequence[ProtocolKind]) -> list[ProtocolKind]:
        return canonical_protocol_choices(self.protocols or fleet)

    def effective_fingerprint(self, fleet: TlsFingerprint) -> TlsFingerprint:
        resolved = self.fingerprint or fleet
        if resolved not in FINGERPRINT_KINDS:
            raise ValueError(f"Choose a TLS fingerprint from {', '.join(FINGERPRINT_KINDS)}.")
        return resolved


class ConnectionChoices(CoreModel):
    """Fleet-wide published methods and fingerprint, with optional per-profile overrides.

    ``default`` names the unnamed fleet profile. A profile id not present here falls back
    to the fleet values, so adding an access profile never narrows what its members see.
    """

    default: ConnectionProfileChoices = Field(default_factory=ConnectionProfileChoices)
    profiles: Mapping[str, ConnectionProfileChoices] = Field(default_factory=dict, max_length=64, exclude_if=lambda value: not value)

    def __bool__(self) -> bool:
        return bool(self.default) or bool(self.profiles)

    @model_validator(mode="after")
    def reserved_default(self) -> Self:
        if "default" in self.profiles:
            raise ValueError("The default profile choices are the fleet block itself.")
        if self.default.protocols and "reality" not in self.default.effective_protocols(self.effective_fleet_protocols()):
            raise ValueError("The fleet default must keep Reality published.")
        return self

    def choices_for(self, profile: str | None) -> ConnectionProfileChoices:
        """Resolve one profile's effective choices; unknown profiles get the fleet defaults."""
        if profile is not None and profile in self.profiles:
            base = self.default
            merged = ConnectionProfileChoices(
                protocols=self.profiles[profile].protocols or base.protocols,
                fingerprint=self.profiles[profile].fingerprint if self.profiles[profile].fingerprint is not None else base.fingerprint,
            )
            return merged
        return self.default

    def effective_fleet_protocols(self) -> list[ProtocolKind]:
        return canonical_protocol_choices(self.default.protocols or list(PROTOCOL_KINDS))

    def effective_fleet_fingerprint(self) -> TlsFingerprint:
        resolved = self.default.fingerprint or DEFAULT_FINGERPRINT_CHOICE
        if resolved not in FINGERPRINT_KINDS:
            raise ValueError(f"Choose a TLS fingerprint from {', '.join(FINGERPRINT_KINDS)}.")
        return resolved


def profile_connection_choices(
    fleet_choices: ConnectionChoices, profile: str | None
) -> tuple[list[ProtocolKind], TlsFingerprint]:
    """The published methods and fingerprint resolved for one profile."""
    resolved = fleet_choices.choices_for(profile)
    protocols = resolved.effective_protocols(fleet_choices.effective_fleet_protocols())
    fingerprint = resolved.effective_fingerprint(fleet_choices.effective_fleet_fingerprint())
    return protocols, fingerprint
