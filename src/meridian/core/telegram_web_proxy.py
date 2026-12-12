"""Core models and pure link/secret helpers for the Telegram WEB proxy role (`telemt` WEB mode)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import re
import secrets
import string
from typing import Annotated, Literal
from urllib.parse import quote

from pydantic import AfterValidator, Field, field_validator

from meridian.core.docs_links import docs_url
from meridian.core.inputs import (
    HostnameValue,
    OptionalCountryCodeValue,
    PortValue,
    TopologyIdValue,
    is_ip,
    validate_hostname_value,
)
from meridian.core.models import CoreModel

TelegramWebProxyCarrier = Literal["https", "https-lanes", "websocket", "websocket-lanes"]
TelegramWebProxyPaddingMode = Literal["plain", "dd"]
TelegramWebProxyHostKind = Literal["own", "reflector", "free_ddns"]

DEFAULT_WEB_PROXY_CARRIER: TelegramWebProxyCarrier = "https"
DEFAULT_WEB_PROXY_PADDING_MODE: TelegramWebProxyPaddingMode = "dd"
AUTO_TELEGRAM_PROXY_TOKEN = "auto"
AUTO_REFLECTOR_SUFFIX = "sslip.io"

_REFLECTOR_SUFFIXES = ("sslip.io", "nip.io", "traefik.me")
_FREE_DDNS_SUFFIXES = (
    "duckdns.org",
    "dynv6.net",
    "ipv64.net",
    "dpdns.org",
    "dedyn.io",
    "ddns.net",
    "hopto.org",
    "zapto.org",
    "sytes.net",
    "no-ip.org",
    "no-ip.net",
    "no-ip.biz",
    "no-ip.info",
    "ddnss.de",
    "dynu.net",
)

_BASE_PATH_SEGMENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
_BASE_PATH_ALPHABET = string.ascii_lowercase + string.digits
_SECRET_HEX_RE = re.compile(r"^[0-9a-f]{32}$")
_SECRET_CONTEXT = "meridian-telegram-web-proxy-v1"
_API_TOKEN_CONTEXT = "meridian-telegram-web-proxy-api-v1"


def telegram_proxy_docs_url(lang: str = "en", *, anchor: str = "") -> str:
    """Return the localized website guide URL for Telegram WEB proxy."""
    return docs_url("telegram-proxy", lang=lang, anchor=anchor)


def is_auto_telegram_proxy_token(value: str) -> bool:
    """Return whether *value* asks Meridian to build a quick-test IP-reflector hostname."""
    return value.strip().lower() == AUTO_TELEGRAM_PROXY_TOKEN


def auto_reflector_hostname(address: str, *, suffix: str = AUTO_REFLECTOR_SUFFIX) -> str:
    """Build an IP-reflector hostname (for example ``198-51-100-10.sslip.io``) for *address*.

    Telegram WEB proxy rejects raw IP literals, so quick-test mode maps the exit's IP
    onto a hyphenated ``sslip.io`` hostname with zero DNS setup.
    """
    try:
        parsed = ipaddress.ip_address(address.strip())
    except ValueError as exc:
        raise ValueError("An automatic quick-test address requires a server IP address.") from exc
    if parsed.version == 4:
        label = str(parsed).replace(".", "-")
    else:
        label = parsed.compressed.replace(":", "-")
    return f"{label}.{suffix.strip().lower().strip('.')}"


def _matches_suffix(hostname: str, suffixes: tuple[str, ...]) -> bool:
    return any(hostname == suffix or hostname.endswith(f".{suffix}") for suffix in suffixes)


def classify_telegram_proxy_hostname(hostname: str) -> TelegramWebProxyHostKind:
    """Classify a Telegram WEB proxy hostname for honest operator guidance."""
    canonical = hostname.strip().lower().rstrip(".")
    if _matches_suffix(canonical, _REFLECTOR_SUFFIXES):
        return "reflector"
    if _matches_suffix(canonical, _FREE_DDNS_SUFFIXES):
        return "free_ddns"
    return "own"


def validate_optional_telegram_proxy_domain_value(value: str) -> str:
    """Validate an optional CLI/request Telegram WEB proxy domain (FQDN or literal ``auto``)."""
    cleaned = value.strip()
    if not cleaned:
        return ""
    if is_auto_telegram_proxy_token(cleaned):
        return AUTO_TELEGRAM_PROXY_TOKEN
    normalized = validate_hostname_value(cleaned)
    if is_ip(normalized):
        raise ValueError("Telegram WEB proxy requires a dedicated domain name, not an IP address.")
    return normalized


OptionalTelegramProxyDomainValue = Annotated[str, AfterValidator(validate_optional_telegram_proxy_domain_value)]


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


def derive_web_proxy_api_token(base_path: str, hostname: str, api_port: int) -> str:
    """Derive a deterministic 64-hex loopback API bearer token for `telemt` `[server.api]`."""
    key = base_path.encode("utf-8")
    message = f"{_API_TOKEN_CONTEXT}\n{hostname.strip().lower()}\n{api_port}".encode("utf-8")
    return hmac.new(key, message, hashlib.sha256).hexdigest()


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
    api_port: PortValue | None = Field(default=None, exclude_if=lambda value: value is None)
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
