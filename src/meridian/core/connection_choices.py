"""Reviewed subscription publication choices, independent of listener and access grants."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Self

from pydantic import Field, model_validator

from meridian.core.inputs import TopologyIdValue
from meridian.core.models import CoreModel
from meridian.core.protocols import PROTOCOL_KINDS, ProtocolKind, TlsFingerprint


class ConnectionProfileChoices(CoreModel):
    """Empty fields inherit the fleet: leaving fingerprint unset preserves existing variants."""

    protocols: list[ProtocolKind] = Field(default_factory=list, max_length=len(PROTOCOL_KINDS))
    fingerprint: TlsFingerprint | None = Field(default=None, exclude_if=lambda value: value is None)

    def __bool__(self) -> bool:
        return bool(self.protocols) or self.fingerprint is not None

    @model_validator(mode="after")
    def unique(self) -> Self:
        if len(self.protocols) != len(set(self.protocols)):
            raise ValueError("List each connection method once.")
        return self


@dataclass(frozen=True)
class ResolvedConnectionChoices:
    protocols: frozenset[ProtocolKind]
    fingerprint: TlsFingerprint | None
    conflicting_fingerprints: bool = False


class ConnectionChoices(CoreModel):
    """Fleet publication limits with optional choices for named access profiles."""

    default: ConnectionProfileChoices = Field(default_factory=ConnectionProfileChoices)
    profiles: dict[TopologyIdValue, ConnectionProfileChoices] = Field(
        default_factory=dict, max_length=64, exclude_if=lambda value: not value
    )

    def __bool__(self) -> bool:
        return bool(self.default) or any(self.profiles.values())

    @model_validator(mode="after")
    def reserved_default(self) -> Self:
        if "default" in self.profiles:
            raise ValueError("The default profile choices are the fleet block itself.")
        return self

    def resolve(self, profiles: Sequence[str]) -> ResolvedConnectionChoices:
        """Explicit memberships narrow protocols; explicit fingerprints override the fleet.

        Combining profile choices cannot expand the fleet's publication limits. Conflicting
        explicit fingerprints omit TLS endpoints instead of arbitrarily picking a profile
        or mixing fingerprints in Automatic. Hysteria2 has no TLS fingerprint choice.
        """
        protocols = set(self.default.protocols or PROTOCOL_KINDS)
        selections = [self.profiles[profile] for profile in set(profiles) if profile in self.profiles]
        for choice in selections:
            if choice.protocols:
                protocols.intersection_update(choice.protocols)
        fingerprints = {choice.fingerprint for choice in selections if choice.fingerprint is not None}
        return ResolvedConnectionChoices(
            protocols=frozenset(protocols),
            fingerprint=next(iter(fingerprints)) if len(fingerprints) == 1 else self.default.fingerprint,
            conflicting_fingerprints=len(fingerprints) > 1,
        )
