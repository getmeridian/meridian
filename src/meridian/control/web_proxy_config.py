"""Render `telemt` WEB mode configuration and `netweb.service` unit for `netagent`."""

from __future__ import annotations

import base64
import hashlib
import json
from typing import Any

from meridian.control.models import UserRecord
from meridian.core.telegram_web_proxy import TelegramWebProxySpec, derive_web_proxy_secret
from meridian.host_runtime import WEB_PROXY_BINARY, WEB_PROXY_CONFIG, WEB_PROXY_STATE_DIR, WEB_PROXY_UNIT

WEB_PROXY_CONFIG_RESOURCE_ID = "webproxy-config"
WEB_PROXY_UNIT_RESOURCE_ID = "webproxy-unit"
_MIN_MAX_PROFILES = 512


def _toml_str(value: str) -> str:
    return json.dumps(value, ensure_ascii=True)


def render_telemt_toml(spec: TelegramWebProxySpec, users: list[UserRecord]) -> str:
    """Render deterministic `telemt` WEB-mode TOML for *spec* and active eligible *users*.

    When no active eligible users exist, `web.enabled` stays `false` with empty profiles so
    `telemt` still satisfies config validation and routes every unauthenticated request to
    the loopback stock-404 decoy upstream without exposing a 502 differential.
    """
    ordered = sorted(users, key=lambda item: item.user_id)
    classic = "true" if spec.padding_mode == "plain" else "false"
    secure = "true" if spec.padding_mode == "dd" else "false"
    max_profiles = max(_MIN_MAX_PROFILES, len(ordered))
    enabled = "true" if ordered else "false"

    lines: list[str] = [
        "# Managed by Meridian. Manual edits will be replaced.",
        "[general]",
        f"data_path = {_toml_str(WEB_PROXY_STATE_DIR)}",
        "config_strict = true",
        "use_middle_proxy = false",
        "middle_proxy_nat_probe = false",
        "",
        "[general.modes]",
        f"classic = {classic}",
        f"secure = {secure}",
        "tls = false",
        "",
        "[general.links]",
        "show = []",
        "",
        "[censorship]",
        "mask = false",
        "tls_emulation = false",
        "",
        "[network]",
        "stun_use = false",
        "http_ip_detect_urls = []",
        "",
        "[server.api]",
        "enabled = false",
        "",
        "[[server.listeners]]",
        'ip = "127.0.0.1"',
        f"port = {spec.listen_port}",
        'transport = "web"',
        "proxy_protocol = false",
        'web_client_ip_source = "x_forwarded_for"',
        'web_trusted_proxy_cidrs = ["127.0.0.1/32"]',
        "",
        "[access.users]",
    ]
    for user in ordered:
        secret = derive_web_proxy_secret(user.uuid, spec.hostname, spec.base_path)
        lines.append(f"{user.user_id} = {_toml_str(secret)}")

    lines.extend(
        [
            "",
            "[web]",
            f"enabled = {enabled}",
            f"carrier = {_toml_str(spec.carrier)}",
            'decoy_fasttrack_mode = "off"',
            'http_connection_capacity_action = "drop"',
            "",
            "[web.limits]",
            f"max_profiles = {max_profiles}",
            "max_sessions_global = 128",
            "max_sessions_per_ip = 128",
            "max_bootstraps_global = 512",
            "max_bootstraps_per_ip = 512",
            "",
            "[[web.vhosts]]",
            f"host = {_toml_str(spec.hostname)}",
            f"base_path = {_toml_str(spec.base_path)}",
            f"public_addr = {_toml_str(spec.public_addr)}",
            "",
            "[web.vhosts.decoy]",
            'mode = "http_upstream"',
            f"upstream = {_toml_str(f'http://127.0.0.1:{spec.decoy_port}')}",
        ]
    )

    for user in ordered:
        lines.extend(
            [
                "",
                "[[web.vhosts.profiles]]",
                f"user = {_toml_str(user.user_id)}",
                f"secret_mode = {_toml_str(spec.padding_mode)}",
                "max_sessions = 16",
            ]
        )

    return "\n".join(lines) + "\n"


def render_web_proxy_unit() -> str:
    """Return the neutral, hardened systemd unit for `netweb.service`."""
    return (
        "[Unit]\n"
        "Description=Network web relay\n"
        "After=network-online.target\n"
        "Wants=network-online.target\n\n"
        "[Service]\n"
        f"WorkingDirectory={WEB_PROXY_STATE_DIR}\n"
        f"ExecStart={WEB_PROXY_BINARY} run --log-level normal {WEB_PROXY_CONFIG}\n"
        "Restart=on-failure\n"
        "RestartSec=3\n"
        "LimitNOFILE=65536\n"
        "NoNewPrivileges=yes\n"
        "ProtectSystem=strict\n"
        "ProtectHome=yes\n"
        "PrivateTmp=yes\n"
        f"ReadWritePaths={WEB_PROXY_STATE_DIR}\n"
        f"ReadOnlyPaths={WEB_PROXY_CONFIG}\n"
        "UMask=0077\n\n"
        "[Install]\n"
        "WantedBy=multi-user.target\n"
    )


def web_proxy_resources(spec: TelegramWebProxySpec, users: list[UserRecord]) -> list[dict[str, Any]]:
    """Build the `file` and `systemd_unit` agent resources for one exit's Telegram WEB proxy."""
    content = render_telemt_toml(spec, users).encode("utf-8")
    return [
        {
            "id": WEB_PROXY_CONFIG_RESOURCE_ID,
            "depends_on": [],
            "kind": "file",
            "path": WEB_PROXY_CONFIG,
            "mode": "0600",
            "owner": "root",
            "group": "root",
            "size": len(content),
            "sha256": hashlib.sha256(content).hexdigest(),
            "content_b64": base64.b64encode(content).decode("ascii"),
            "sensitive": True,
        },
        {
            "id": WEB_PROXY_UNIT_RESOURCE_ID,
            "depends_on": [WEB_PROXY_CONFIG_RESOURCE_ID],
            "kind": "systemd_unit",
            "name": WEB_PROXY_UNIT,
            "content": render_web_proxy_unit(),
            "enabled": True,
            "state": "started",
            "restart_on": [WEB_PROXY_CONFIG_RESOURCE_ID],
        },
    ]
