"""Bodies of the web UI's sign-in routes (`ui_routes.py`); only the browser speaks them."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from meridian.control.models import NodeRuntime
from meridian.core.agent_types import OpaqueToken
from meridian.core.attention import ServerAttention
from meridian.core.capacity import NodeCapacityView
from meridian.core.client_sessions import UserFlowBlocks
from meridian.core.clients import ClientConnection, SubscriptionFormatUrl
from meridian.core.models import CoreModel
from meridian.core.server_allowances import ServerUsage
from meridian.core.telegram_web_proxy import TelegramWebProxyLink, TelegramWebProxySummary
from meridian.core.traffic import NodeTrafficEvidence

# Long enough for any passphrase the policy accepts; longer bodies are refused before hashing.
_PASSWORD = Field(min_length=1, max_length=1024)
_CODE = Field(default="", max_length=16)


class SetupLinkCheck(CoreModel):
    token: OpaqueToken


class SetupCompletion(CoreModel):
    token: OpaqueToken
    password: str = _PASSWORD


class LoginRequest(CoreModel):
    """The password and, when TOTP is on, the current code; both are checked before either is judged."""

    password: str = _PASSWORD
    code: str = _CODE


class PasswordChange(CoreModel):
    password: str = _PASSWORD


class TotpCode(CoreModel):
    code: str = Field(min_length=1, max_length=16)


class PasskeyState(CoreModel):
    """Availability follows the reviewed control domain; registered reveals no credential IDs or device facts."""

    available: bool = False
    reason: Literal["no_domain", "ready"]
    registered: bool = False


class AuthState(CoreModel):
    """What the sign-in screen needs before anyone signs in; nothing secret."""

    owner_exists: bool
    totp_enabled: bool
    signed_in: bool
    configured: bool = Field(description="False when the service does not know its secret path, so cannot sign in.")
    passkeys: PasskeyState
    session_expires_at: int | None = None


class SessionInfo(CoreModel):
    id: str
    created_at: int
    last_seen_at: int
    current: bool


class SessionList(CoreModel):
    sessions: list[SessionInfo]


class TotpEnrollment(CoreModel):
    """A pending TOTP secret: shown once, active only after a code from it is confirmed."""

    secret: str
    uri: str
    qr_svg: str = Field(description="The URI as an SVG `data:` URI QR code.")


class ServerView(NodeTrafficEvidence):
    """One agent node as the Servers screen shows it; read-only (topology changes stay in the CLI)."""

    node_id: str
    name: str = Field(default="", exclude_if=lambda value: not value)
    role: Literal["exit", "gateway", "node"]
    region: str = ""
    live: bool
    last_seen_at: str | None
    agent_version: str | None
    revision: int | None = Field(description="The newest document the service signed for the node.")
    applied_revision: int | None = Field(description="The document the agent last reported applied.")
    in_sync: bool
    failed: list[str]
    errors: list[str]
    traffic_bytes: int = Field(
        description="Durable bytes accepted across counter epochs; retained evidence is backfilled."
    )
    runtime: NodeRuntime | None = None
    runtime_available: bool = False
    capacity: NodeCapacityView | None = None
    web_proxy: TelegramWebProxySummary | None = Field(
        default=None,
        exclude_if=lambda value: value is None,
    )


class FleetView(CoreModel):
    """Applied fleet topology and public service names beside the administrative API."""

    profile_title: str
    public_url: str
    display_names: dict[str, str]
    intent_revision: int | None
    servers: list[ServerView]
    server_usage: list[ServerUsage] = Field(default_factory=list)
    server_attention: list[ServerAttention] = Field(default_factory=list)


class ShareView(CoreModel):
    """How one person connects: their subscription link and QR, and their connection page when one exists."""

    username: str
    subscription_url: str
    page_url: str
    qr_svg: str
    profile_title: str = ""
    connections: list[ClientConnection] = Field(default_factory=list)
    formats: list[SubscriptionFormatUrl] = Field(default_factory=list)
    telegram_proxies: list[TelegramWebProxyLink] = Field(
        default_factory=list,
        exclude_if=lambda value: not value,
    )
    flow_blocks: UserFlowBlocks | None = None
