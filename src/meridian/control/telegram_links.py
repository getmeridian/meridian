"""Per-person Telegram WEB proxy handoff links derived from `ServiceSettings` and `UserRecord`."""

from __future__ import annotations

from meridian.control.models import ServiceSettings, UserRecord
from meridian.core.access_profiles import may_use_inbound
from meridian.core.telegram_web_proxy import (
    TelegramWebProxyLink,
    TelegramWebProxySpec,
    derive_web_proxy_secret,
    telegram_web_proxy_links,
)


def _proxy_label(spec: TelegramWebProxySpec) -> str:
    if spec.region:
        return f"Telegram WEB ({spec.region.upper()})"
    return f"Telegram WEB ({spec.exit_ref})"


def _person_may_use_proxy(user: UserRecord, settings: ServiceSettings, spec: TelegramWebProxySpec) -> bool:
    if user.status != "active":
        return False
    if not settings.access_profiles or not spec.inbound_refs:
        return True
    return any(may_use_inbound(user.profiles, settings.access_profiles, ref) for ref in spec.inbound_refs)


def person_telegram_web_proxies(
    user: UserRecord,
    settings: ServiceSettings,
    *,
    include_qr_b64: bool = False,
) -> list[TelegramWebProxyLink]:
    """Build per-person Telegram WEB proxy links for every eligible exit."""
    if not settings.telegram_web_proxies:
        return []
    links: list[TelegramWebProxyLink] = []
    for spec in settings.telegram_web_proxies:
        if not _person_may_use_proxy(user, settings, spec):
            continue
        secret_hex = derive_web_proxy_secret(user.uuid, spec.hostname, spec.base_path)
        tg_url, web_url = telegram_web_proxy_links(
            spec.hostname,
            spec.base_path,
            secret_hex,
            padding_mode=spec.padding_mode,
        )
        qr_b64 = ""
        if include_qr_b64:
            from meridian.urls import generate_qr_base64

            qr_b64 = generate_qr_base64(tg_url)
        links.append(
            TelegramWebProxyLink(
                label=_proxy_label(spec),
                hostname=spec.hostname,
                tg_url=tg_url,
                web_url=web_url,
                qr_b64=qr_b64,
            )
        )
    return links
