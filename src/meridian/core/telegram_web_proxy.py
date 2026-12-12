"""Core models and pure link/secret helpers for the Telegram WEB proxy role (`telemt` WEB mode)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
import string
from typing import Annotated, Literal
from urllib.parse import quote

from pydantic import AfterValidator, Field, field_validator

from meridian.core.inputs import (
    HostnameValue,
    OptionalCountryCodeValue,
    PortValue,
    TopologyIdValue,
    is_ip,
)
from meridian.core.models import CoreModel

TelegramWebProxyCarrier = Literal["https", "https-lanes", "websocket", "websocket-lanes"]
TelegramWebProxyPaddingMode = Literal["plain", "dd"]

DEFAULT_WEB_PROXY_CARRIER: TelegramWebProxyCarrier = "https"
DEFAULT_WEB_PROXY_PADDING_MODE: TelegramWebProxyPaddingMode = "dd"

_BASE_PATH_SEGMENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
_BASE_PATH_ALPHABET = string.ascii_lowercase + string.digits
_SECRET_HEX_RE = re.compile(r"^[0-9a-f]{32}$")
_SECRET_CONTEXT = "meridian-telegram-web-proxy-v1"


def validate_web_proxy_base_path(value: str) -> str:
    """Validate a case-sensitive `telemt` WEB `base_path` (no leading or trailing slash)."""
    text = value.strip()
    if not text:
        raise ValueError("Telegram WEB proxy base_path cannot be empty.")
    if len(text.encode("ascii", errors="replace")) > 128 or not text.isascii():
        raise ValueError("Telegram WEB proxy base_path must be at most 128 ASCII characters.")
    if text.startswith("/") or text.endswith("/"):
        raise ValueError("Telegram WEB proxy base_path must not start or end with '/'.")
    segments = text.split("/")
    for segment in segments:
        if not segment or segment in {".", ".."} or not _BASE_PATH_SEGMENT_RE.match(segment):
            raise ValueError(
                "Telegram WEB proxy base_path segments must match [A-Za-z0-9][A-Za-z0-9_-]* without empty segments."
            )
    return text


def generate_web_proxy_base_path(length: int = 16) -> str:
    """Generate an unguessable lowercase ASCII slug for a WEB proxy `base_path`."""
    return "".join(secrets.choice(_BASE_PATH_ALPHABET) for _ in range(length))


WebProxyBasePathValue = Annotated[str, AfterValidator(validate_web_proxy_base_path)]


def derive_web_proxy_secret(user_uuid: str, hostname: str, base_path: str) -> str:
    """Derive a deterministic 16-byte (32-hex) per-person MTProxy secret from the person's UUID.

    Domain-separated via HMAC-SHA256 so the Telegram secret never reveals the VLESS/Hysteria2
    UUID and rotates automatically whenever the person's credentials rotate or reissue.
    """
    key = user_uuid.strip().lower().encode("utf-8")
    message = f"{_SECRET_CONTEXT}\n{hostname.strip().lower()}\n{base_path}".encode("utf-8")
    return hmac.new(key, message, hashlib.sha256).digest()[:16].hex()


def encode_web_proxy_link_secret(
    secret_hex: str,
    *,
    base_path: str,
    padding_mode: TelegramWebProxyPaddingMode = DEFAULT_WEB_PROXY_PADDING_MODE,
) -> str:
    """Encode a 16-byte hex secret per Telegram's WEB proxy link contract.

    Root links keep plain hex (prefixed with ``dd`` in ``dd`` mode). Path links use
    unpadded base64url of ``0x70 || [0xdd] || raw_secret`` so older clients without
    base-path support reject them cleanly instead of connecting to an empty host.
    """
    normalized = secret_hex.strip().lower()
    if not _SECRET_HEX_RE.match(normalized):
        raise ValueError("WEB proxy secret must be 32 lowercase hex characters.")
    if not base_path:
        return f"dd{normalized}" if padding_mode == "dd" else normalized
    raw = bytes.fromhex(normalized)
    marked = bytearray([0x70])
    if padding_mode == "dd":
        marked.append(0xDD)
    marked.extend(raw)
    return base64.urlsafe_b64encode(bytes(marked)).rstrip(b"=").decode("ascii")


def telegram_web_proxy_links(
    hostname: str,
    base_path: str,
    secret_hex: str,
    *,
    padding_mode: TelegramWebProxyPaddingMode = DEFAULT_WEB_PROXY_PADDING_MODE,
) -> tuple[str, str]:
    """Return ``(tg_url, https_url)`` for one Telegram WEB proxy endpoint."""
    canonical_host = hostname.strip().lower()
    server_raw = f"{canonical_host}/{base_path}" if base_path else canonical_host
    server = quote(server_raw, safe="")
    secret = encode_web_proxy_link_secret(secret_hex, base_path=base_path, padding_mode=padding_mode)
    query = f"server={server}&secret={secret}"
    return f"tg://webproxy?{query}", f"https://t.me/webproxy?{query}"


class TelegramWebProxyIntent(CoreModel):
    """Optional Telegram WEB proxy (`telemt` WEB mode) attached to an exit server."""

    hostname: HostnameValue
    base_path: WebProxyBasePathValue
    carrier: TelegramWebProxyCarrier = Field(
        default=DEFAULT_WEB_PROXY_CARRIER,
        exclude_if=lambda value: value == DEFAULT_WEB_PROXY_CARRIER,
    )
    padding_mode: TelegramWebProxyPaddingMode = Field(
        default=DEFAULT_WEB_PROXY_PADDING_MODE,
        exclude_if=lambda value: value == DEFAULT_WEB_PROXY_PADDING_MODE,
    )

    @field_validator("hostname")
    @classmethod
    def require_fqdn(cls, value: str) -> str:
        if is_ip(value):
            raise ValueError("Telegram WEB proxy requires a dedicated domain name, not an IP address.")
        return value.lower()


class TelegramWebProxySummary(CoreModel):
    """Secret-free Telegram WEB proxy status shown on fleet and server views."""

    hostname: HostnameValue
    carrier: TelegramWebProxyCarrier = DEFAULT_WEB_PROXY_CARRIER
    padding_mode: TelegramWebProxyPaddingMode = DEFAULT_WEB_PROXY_PADDING_MODE


class TelegramWebProxySpec(CoreModel):
    """Concrete runtime specification stored in `NodeSpec` and `ServiceSettings`."""

    exit_ref: TopologyIdValue
    hostname: HostnameValue
    base_path: WebProxyBasePathValue
    public_addr: str = Field(default="", exclude_if=lambda value: not value)
    listen_port: PortValue = 19000
    decoy_port: PortValue = 19500
    carrier: TelegramWebProxyCarrier = DEFAULT_WEB_PROXY_CARRIER
    padding_mode: TelegramWebProxyPaddingMode = DEFAULT_WEB_PROXY_PADDING_MODE
    region: OptionalCountryCodeValue = Field(default="", exclude_if=lambda value: not value)
    inbound_refs: list[str] = Field(default_factory=list, exclude_if=lambda value: not value)

    @field_validator("hostname")
    @classmethod
    def require_fqdn(cls, value: str) -> str:
        if is_ip(value):
            raise ValueError("Telegram WEB proxy requires a dedicated domain name, not an IP address.")
        return value.lower()


class TelegramWebProxyLink(CoreModel):
    """Per-person Telegram WEB proxy handoff link (never printed as an MTProto host/secret pair)."""

    label: str
    hostname: str
    tg_url: str = Field(repr=False)
    web_url: str = Field(repr=False)
    qr_b64: str = Field(default="", exclude_if=lambda value: not value, repr=False)
    qr_svg: str = Field(default="", exclude_if=lambda value: not value, repr=False)
