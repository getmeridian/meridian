"""Versioned digest for runtime renderers outside compiler payload models."""

from __future__ import annotations

from meridian.compiler.models import COMPILER_VERSION, canonical_hash

_RENDERER_MANIFEST = {
    "schema": "meridian.renderer-contract/v1",
    "compiler": COMPILER_VERSION,
    "agent-runtime": "capacity-telemetry-v12",
    "agent-spec": "telegram-web-proxy-v4",
    "control-subscriptions": "app-response-rules-v10",
    "control-commands": "cut-off-disclosures-v8",
    "pwa": "telegram-web-proxy-v8",
    "control-service": "telegram-web-proxy-v68",
    "control-api": "telegram-web-proxy-v53",
    "control-ui": "telegram-web-proxy-v76",
    "firewall": "ufw-comment-v2",
    "nginx": "web-proxy-decoy-v15",
    "realm": "neutral-systemd-musl-v3",
    "web-proxy": "telemt-web-v1",
    "server-baseline": "lean-packages-v4",
    "xray-workload": "gateway-names-v10",
}

RENDERER_CONTRACT = "meridian.renderer-contract/v1@sha256:" + canonical_hash(_RENDERER_MANIFEST)


def renderer_stamp(component: str) -> str:
    """One renderer's own stamp, for attestations that must not follow every other renderer's bump."""
    return f"{component}={_RENDERER_MANIFEST[component]}"
