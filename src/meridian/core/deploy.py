"""Deploy request/result contracts for meridian-core clients."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from meridian.core.defaults import DEFAULT_CLIENT, DEFAULT_SNI
from meridian.core.inputs import (
    PAGE_PALETTES,
    DeployIpValue,
    NameValue,
    OptionalCountryCodeValue,
    OptionalHostnameValue,
    OptionalPaletteValue,
    OptionalServerReferenceValue,
    OptionalSshUserValue,
    is_ip,
)
from meridian.core.models import CoreModel
from meridian.core.telegram_web_proxy import (
    DEFAULT_WEB_PROXY_CARRIER,
    OptionalTelegramProxyDomainValue,
    TelegramWebProxyCarrier,
)
from meridian.core.topology import TlsFingerprint
from meridian.core.workflow import InputField, InputOption, InputSection, WorkflowPlan

DeployMode = Literal["first_deploy", "redeploy"]


class DeployRequest(CoreModel):
    """Trusted local request for deploying or redeploying a Meridian server."""

    ip: DeployIpValue = ""
    domain: OptionalHostnameValue = ""
    sni: OptionalHostnameValue = ""
    client_name: NameValue = ""
    user: OptionalSshUserValue = ""
    yes: bool = False
    harden: bool = True
    requested_server: OptionalServerReferenceValue = ""
    server_name: str = ""
    icon: str = ""
    color: OptionalPaletteValue = ""
    warp: bool = False
    geo_block: bool = True
    hysteria2: bool = True
    client_ips: bool = False
    country: OptionalCountryCodeValue = ""
    ssh_port: int = Field(default=0, ge=0, le=65535)
    fingerprint: TlsFingerprint | None = None
    # Camouflage with the operator's own hostname (sni, else domain) instead of a borrowed site.
    self_steal: bool = False
    # Dedicated domain (or literal "auto" for quick-test sslip.io) for Telegram WEB proxy.
    telegram_proxy_domain: OptionalTelegramProxyDomainValue = ""
    telegram_proxy_carrier: TelegramWebProxyCarrier = DEFAULT_WEB_PROXY_CARRIER
    no_telegram_proxy: bool = False

    @field_validator("fingerprint", mode="before")
    @classmethod
    def blank_fingerprint_keeps_saved(cls, value: object) -> object:
        return None if value == "" else value

    @field_validator("telegram_proxy_carrier", mode="before")
    @classmethod
    def blank_carrier_uses_default(cls, value: object) -> object:
        return DEFAULT_WEB_PROXY_CARRIER if value == "" else value

    @model_validator(mode="after")
    def self_steal_needs_a_hostname(self) -> Self:
        if self.self_steal and not (self.sni or self.domain):
            raise ValueError("Self-steal needs your own domain: pass it with --sni or --domain.")
        if self.no_telegram_proxy and self.telegram_proxy_domain:
            raise ValueError("Pass either --telegram-proxy-domain or --no-telegram-proxy, not both.")
        if self.telegram_proxy_domain and is_ip(self.telegram_proxy_domain):
            raise ValueError("Telegram WEB proxy requires a dedicated domain name, not an IP address.")
        return self

    @property
    def reality_sni(self) -> str:
        """The camouflage hostname this request asks for; empty keeps the saved one or picks one."""
        return self.sni or (self.domain if self.self_steal else "")


class DeployPorts(CoreModel):
    """Compiled listener ports for the deployed exit."""

    xhttp_port: int
    reality_port: int
    wss_port: int


class DeployPlan(CoreModel):
    """Dry-run preview of what `meridian deploy` would apply."""

    mode: DeployMode
    server_ip: str
    ports: DeployPorts
    secret_path: str
    xhttp_path: str
    ws_path: str
    info_page_path: str
    node_count: int
    relay_count: int


class DeployResult(CoreModel):
    """Result returned after a deploy/redeploy operation completes."""

    mode: DeployMode
    server_ip: str
    ssh_user: str
    ssh_port: int
    domain: str
    sni: str
    client_name: str
    harden: bool
    warp: bool
    geo_block: bool
    panel_url: str
    panel_secret_path: str
    connection_page_path: str
    connection_page_url: str = ""
    subscription_url: str = ""
    test_command: str = ""
    node_count: int
    relay_count: int
    summary: str


def build_deploy_workflow(request: DeployRequest) -> WorkflowPlan:
    """Describe deploy wizard inputs for CLI and future UI clients."""
    needs_input = not request.ip and not request.requested_server
    fields = _deploy_input_fields(request) if needs_input else []
    return WorkflowPlan(
        id="deploy",
        title="Deploy Meridian server",
        summary="Collect deploy target, camouflage, branding, and first-client settings.",
        needs_input=needs_input,
        fields=fields,
        sections=_deploy_input_sections(fields) if needs_input else [],
        ready_request_schema="deploy-request",
    )


def _deploy_input_fields(request: DeployRequest) -> list[InputField]:
    return [
        InputField(
            id="ip",
            label="Server IP address",
            kind="text",
            required=True,
            default=request.ip,
            help_text="Use a public server IP, or 'local' when running Meridian on the target server.",
        ),
        InputField(
            id="user",
            label="SSH user",
            kind="text",
            required=True,
            default=request.user or "root",
            help_text="Non-root users must have passwordless sudo.",
        ),
        InputField(
            id="harden",
            label="Harden SSH and firewall",
            kind="boolean",
            default=request.harden,
            help_text="Recommended unless this server already hosts other services.",
        ),
        InputField(
            id="sni",
            label="Camouflage target",
            kind="text",
            required=True,
            default=request.sni or DEFAULT_SNI,
            help_text="A popular website that Reality can impersonate during probes.",
        ),
        InputField(
            id="domain",
            label="Domain",
            kind="text",
            default=request.domain,
            help_text="Optional but strongly recommended for normal HTTPS appearance and CDN fallback.",
        ),
        InputField(
            id="server_name",
            label="Server name",
            kind="text",
            default=request.server_name or "My VPN",
            help_text="Shown on generated connection pages.",
        ),
        InputField(
            id="icon",
            label="Server icon",
            kind="text",
            default=request.icon,
            help_text="Emoji or image URL for the connection page.",
        ),
        InputField(
            id="color",
            label="Color palette",
            kind="choice",
            default=request.color or "ocean",
            options=[InputOption(value=palette, label=palette.capitalize()) for palette in PAGE_PALETTES],
        ),
        InputField(
            id="client_name",
            label="First client",
            kind="text",
            default=request.client_name or DEFAULT_CLIENT,
            help_text="Initial connection profile name.",
        ),
        InputField(
            id="warp",
            label="Cloudflare WARP",
            kind="boolean",
            default=request.warp,
            help_text="Route outgoing traffic through Cloudflare WARP.",
        ),
        InputField(
            id="geo_block",
            label="Block RU traffic",
            kind="boolean",
            default=request.geo_block,
            help_text="Blocks RU destinations on this server. Regional exit routing is configured separately.",
        ),
        InputField(
            id="telegram_proxy_domain",
            label="Telegram WEB proxy domain",
            kind="text",
            default=request.telegram_proxy_domain,
            help_text="Optional dedicated DNS-only domain for Telegram WEB proxy (telemt WEB mode).",
        ),
        InputField(
            id="confirm",
            label="Confirm deployment",
            kind="confirmation",
            required=True,
            default=False,
        ),
    ]


def _deploy_input_sections(fields: list[InputField]) -> list[InputSection]:
    field_ids = {field.id for field in fields}

    def keep(ids: list[str]) -> list[str]:
        return [field_id for field_id in ids if field_id in field_ids]

    return [
        InputSection(
            id="target",
            title="Deploy target",
            description="Where Meridian will install the panel and first node.",
            field_ids=keep(["ip", "user", "harden"]),
        ),
        InputSection(
            id="stealth",
            title="Stealth profile",
            description="Reality camouflage and optional domain mode.",
            field_ids=keep(["sni", "domain"]),
        ),
        InputSection(
            id="experience",
            title="Connection page",
            description="Branding and first client profile.",
            field_ids=keep(["server_name", "icon", "color", "client_name"]),
        ),
        InputSection(
            id="advanced",
            title="Advanced options",
            field_ids=keep(["warp", "geo_block", "telegram_proxy_domain", "confirm"]),
        ),
    ]
