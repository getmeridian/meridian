"""Node operation request and result contracts (restart, post-deploy exit edits)."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import Field, model_validator

from meridian.control.command_models import NodeCommandOutcome
from meridian.core.apply import CompiledApplyPreview, CompiledApplyResult
from meridian.core.command_inputs import NodeTargetRequest
from meridian.core.fleet_document import IntentChange
from meridian.core.inputs import (
    HostnameValue,
    NameValue,
    OptionalCountryCodeValue,
    OptionalEgressAddressValue,
    SelectorValue,
    is_ip,
)
from meridian.core.models import CoreModel
from meridian.core.topology import DEFAULT_TLS_FINGERPRINT, TlsFingerprint


class NodeRestartRequest(NodeTargetRequest):
    scope: Literal["core", "all"] = "core"
    yes: bool = False


class NodeRestartResult(CoreModel):
    scope: Literal["core", "all"]
    nodes: list[NodeCommandOutcome]


class NodeExitSettings(CoreModel):
    """Current editable settings of one deployed exit node."""

    id: str
    name: str = ""
    display_name: str
    server: str = ""
    ip: str = ""
    country: str = ""
    domain: str = ""
    sni: str = ""
    self_steal: bool = False
    warp: bool = False
    geo_block: bool = False
    block_bittorrent: bool = False
    egress_address: str = ""
    hysteria2: bool = False
    fingerprint: TlsFingerprint = DEFAULT_TLS_FINGERPRINT


class NodeSetRequest(CoreModel):
    """Validated request for `meridian node set`: omitted fields keep their current value."""

    target: SelectorValue
    name: NameValue | None = None
    country: OptionalCountryCodeValue | None = None
    domain: HostnameValue | None = None
    no_domain: bool = False
    sni: HostnameValue | None = None
    self_steal: bool | None = None
    warp: bool | None = None
    geo_block: bool | None = None
    block_bittorrent: bool | None = None
    egress_address: OptionalEgressAddressValue | None = None
    no_egress_address: bool = False
    hysteria2: bool | None = None
    fingerprint: TlsFingerprint | None = None
    dry_run: bool = False
    yes: bool = False

    @model_validator(mode="after")
    def validate_combinations(self) -> Self:
        if self.domain is not None and self.no_domain:
            raise ValueError("Pass either --domain or --no-domain, not both.")
        if self.egress_address is not None and self.no_egress_address:
            raise ValueError("Pass either --egress-address or --no-egress-address, not both.")
        if self.domain is not None and is_ip(self.domain):
            raise ValueError("Use a domain name for --domain, or --no-domain to fall back to the server IP.")
        if self.self_steal is True and self.sni is not None and is_ip(self.sni):
            raise ValueError("Self-steal requires a domain name, not an IP address.")
        return self

    @property
    def has_changes(self) -> bool:
        """True when at least one editable setting was explicitly provided."""
        return (
            any(
                value is not None
                for value in (
                    self.name,
                    self.country,
                    self.domain,
                    self.sni,
                    self.self_steal,
                    self.warp,
                    self.geo_block,
                    self.block_bittorrent,
                    self.egress_address,
                    self.hysteria2,
                    self.fingerprint,
                )
            )
            or self.no_domain
            or self.no_egress_address
        )


class NodeSetResult(CoreModel):
    """Outcome of `meridian node set`: current settings, optional diff/review, and apply result."""

    exit_id: str
    display_name: str
    dry_run: bool = False
    changed: bool = False
    settings: NodeExitSettings
    changes: list[IntentChange] = Field(default_factory=list)
    review: CompiledApplyPreview | None = None
    applied: CompiledApplyResult | None = None
