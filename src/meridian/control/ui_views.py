"""Read-only views the web UI needs beyond the admin API: servers, people, and share links.

The deployer's fleet file stays the authority on topology; the service knows it
only through the secret-free intent of the last applied revision, which names each
node's role. People and their names come from the service. Nothing here changes state.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

import segno

from meridian.control.service import ControlService
from meridian.control.ui_models import FleetView, ServerView, ShareView
from meridian.core.attention import AttentionThresholds, derive_server_attention
from meridian.core.telegram_web_proxy import TelegramWebProxySummary

_QR_DARK = "#1A1D2E"
_QR_LIGHT = "#FFFFFF"


def qr_data_uri(text: str) -> str:
    """`text` as an SVG QR code in a `data:` URI (the UI's CSP allows `img-src data:`)."""
    return str(segno.make(text, error="m").svg_data_uri(scale=6, border=2, dark=_QR_DARK, light=_QR_LIGHT))


def applied_intent(service: ControlService) -> tuple[int | None, dict[str, Any]]:
    """The newest applied revision's number and intent, or (None, {}) before the first."""
    view = service.people.intent()
    return view.revision, view.intent


def fleet_view(service: ControlService) -> FleetView:
    number, intent = applied_intent(service)
    roles: dict[str, tuple[Literal["exit", "gateway", "node"], str, str]] = {}
    for exit_ in _items(intent, "exits"):
        roles[str(exit_.get("id", ""))] = ("exit", str(exit_.get("region") or ""), str(exit_.get("name") or ""))
    for gateway in _items(intent, "routing_gateways"):
        roles[str(gateway.get("id", ""))] = ("gateway", str(gateway.get("region") or ""), "")
    display_names = service.display_names()
    traffic = service.traffic.node_totals()
    settings = service.settings()
    web_proxies = {
        spec.exit_ref: TelegramWebProxySummary(
            hostname=spec.hostname,
            carrier=spec.carrier,
            padding_mode=spec.padding_mode,
        )
        for spec in settings.telegram_web_proxies
    }
    servers: list[ServerView] = []
    moment = datetime.fromisoformat(service.now())
    for status in service.list_nodes():
        role, region, display_name = roles.get(status.node_id, ("node", "", ""))
        applied = status.applied.revision if status.applied else None
        servers.append(
            ServerView(
                node_id=status.node_id,
                name=display_name,
                role=role,
                region=region,
                live=status.is_live(moment),
                last_seen_at=status.last_seen_at,
                agent_version=status.agent_version,
                revision=status.revision,
                applied_revision=applied,
                in_sync=status.in_sync,
                failed=list(status.failed),
                errors=list(status.errors),
                traffic_bytes=traffic.get(status.node_id, 0),
                runtime=status.runtime,
                runtime_available=status.runtime_available(moment),
                capacity=service.capacity.view(status.node_id),
                web_proxy=web_proxies.get(status.node_id),
                **status.traffic_evidence().model_dump(),
            )
        )
    usage = service.server_usage()
    return FleetView(
        server_usage=usage.servers,
        server_attention=derive_server_attention(usage.servers, AttentionThresholds(), usage.observed_at),
        profile_title=settings.profile_title,
        public_url=settings.public_url,
        display_names=display_names,
        intent_revision=number,
        servers=servers,
    )


def share_view(service: ControlService, username: str) -> ShareView:
    """Every person's subscription is also their connection page, including console invitees."""
    connection_view = service.user_connections(username)
    subscription = connection_view.subscription_url
    return ShareView(
        username=username,
        subscription_url=subscription,
        page_url=subscription,
        qr_svg=qr_data_uri(subscription) if subscription else "",
        profile_title=connection_view.profile_title,
        connections=[
            connection.model_copy(update={"qr_svg": qr_data_uri(connection.uri)})
            for connection in connection_view.connections
        ],
        formats=connection_view.formats,
        telegram_proxies=[
            proxy.model_copy(update={"qr_svg": qr_data_uri(proxy.tg_url)}) for proxy in connection_view.telegram_proxies
        ],
        flow_blocks=service.user_flow_blocks(username),
    )


def _items(intent: dict[str, Any], key: str) -> list[dict[str, Any]]:
    value = intent.get(key)
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []
