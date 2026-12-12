"""Real-browser journeys for Telegram WEB proxy on connection pages and in the owner console."""

from __future__ import annotations

import re

from playwright.sync_api import Page, expect

from meridian.control.models import NodeSpec
from meridian.control.service import ControlService
from meridian.core.telegram_web_proxy import TelegramWebProxySpec, derive_web_proxy_secret
from tests.e2e.helpers import connected, person


def _enable_web_proxy(service: ControlService) -> TelegramWebProxySpec:
    nodes = service.list_nodes()
    exit_id = nodes[0].node_id if nodes else "exit-e2e"
    spec = TelegramWebProxySpec(
        exit_ref=exit_id,
        hostname="tg.e2e.example",
        base_path="hiddenpath99",
        public_addr="198.51.100.10:443",
        listen_port=19000,
        decoy_port=19500,
        carrier="https",
        region="DE",
    )
    settings = service.settings()
    service.put_settings(settings.model_copy(update={"telegram_web_proxies": [spec]}))
    if not nodes:
        service.put_node_spec(exit_id, NodeSpec(resources=[], web_proxy=spec))
    return spec


def test_telegram_web_proxy_renders_in_pwa_and_owner_console(
    owner: Page, visitor: Page, service: ControlService, base_url: str
) -> None:
    spec = _enable_web_proxy(service)
    user = service.get_user("Luma")
    assert user is not None
    raw_secret = derive_web_proxy_secret(user.uuid, spec.hostname, spec.base_path)
    sub_url = f"{base_url}/sub/{user.sub_token}"

    # 1. Connection page (PWA) renders "Telegram only" card with tg://webproxy link and never raw secret.
    connected(visitor, sub_url, "Luma")
    tg_section = visitor.locator("details").filter(has_text="Telegram only (no VPN app)")
    expect(tg_section).to_be_visible()
    open_tg = tg_section.get_by_role("link", name="Open in Telegram")
    expect(open_tg).to_have_attribute(
        "href", re.compile(r"^tg://webproxy\?server=tg\.e2e\.example%2Fhiddenpath99&secret=")
    )
    fallback = tg_section.get_by_role("link", name="Browser link")
    expect(fallback).to_have_attribute(
        "href", re.compile(r"^https://t\.me/webproxy\?server=tg\.e2e\.example%2Fhiddenpath99&secret=")
    )
    assert raw_secret not in (visitor.content())

    # 2. Owner Console -> Servers shows read-only hostname/carrier and never leaks base_path.
    owner.get_by_role("link", name="Servers").click()
    web_proxy_cell = owner.locator("[data-server-web-proxy]")
    expect(web_proxy_cell).to_contain_text("tg.e2e.example (https)")
    assert spec.base_path not in owner.content()

    # 3. Owner Console -> Settings -> General shows read-only Telegram WEB proxy row + CLI hint + Learn more guide.
    owner.get_by_role("link", name="Settings").click()
    settings_cell = owner.locator("[data-settings-telegram-proxies]")
    expect(settings_cell).to_contain_text("tg.e2e.example (https)")
    expect(owner.get_by_text("meridian node telegram-proxy EXIT DOMAIN")).to_be_visible()
    owner.locator("details.learn-more summary").first.click()
    expect(owner.get_by_text("meridian node telegram-proxy EXIT --auto")).to_be_visible()
    tg_guide = owner.locator('a[data-docs-link="telegram-proxy"]').first
    expect(tg_guide).to_have_attribute("href", "https://getmeridian.org/en/telegram-proxy/")

    # 4. Owner Console -> Person -> Share dialog renders clickable tg://webproxy link (core.js sanitizer).
    person(owner)
    owner.get_by_role("button", name="Share", exact=True).click()
    share_tg = owner.locator("[data-telegram-proxies]")
    expect(share_tg).to_be_visible()
    share_open = share_tg.get_by_role("link", name="Open in Telegram")
    expect(share_open).to_have_attribute(
        "href", re.compile(r"^tg://webproxy\?server=tg\.e2e\.example%2Fhiddenpath99&secret=")
    )
    owner.keyboard.press("Escape")

    # 5. Owner Console -> Person -> Routing & profiles tab shows Telegram WEB proxy under effective access.
    owner.get_by_role("tab", name="Routing & profiles").click()
    expect(owner.locator("[data-effective-telegram-proxy]")).to_contain_text("tg.e2e.example")
