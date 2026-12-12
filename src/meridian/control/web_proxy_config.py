"""Render `telemt` WEB mode configuration and `netweb.service` unit for `netagent`."""

from __future__ import annotations

import base64
import hashlib
import json
from datetime import datetime
from math import ceil
from typing import Any

from meridian.control.models import UserRecord
from meridian.core.agent_desired import MAX_USERS_PER_INBOUND
from meridian.core.telegram_web_proxy import (
    TelegramWebProxySpec,
    derive_web_proxy_api_token,
    derive_web_proxy_secret,
)
from meridian.host_runtime import WEB_PROXY_BINARY, WEB_PROXY_CONFIG, WEB_PROXY_STATE_DIR, WEB_PROXY_UNIT

WEB_PROXY_CONFIG_RESOURCE_ID = "webproxy-config"
WEB_PROXY_USERS_RESOURCE_ID = "webproxy-users"
WEB_PROXY_UNIT_RESOURCE_ID = "webproxy-unit"
MAX_WEB_PROXY_PROFILES = MAX_USERS_PER_INBOUND
_IDLE_USER = "_idle"
_IDLE_SECRET = "00000000000000000000000000000000"


def _toml_str(value: str) -> str:
    return json.dumps(value, ensure_ascii=True)


def render_telemt_toml(spec: TelegramWebProxySpec, users: list[UserRecord]) -> str:
    """Render deterministic `telemt` WEB-mode TOML for *spec* and active eligible *users*.

    When no active eligible users exist, `web.enabled` stays `false` with empty profiles
    and a disabled `_idle` sentinel user so `telemt` still satisfies config validation and
    routes every unauthenticated request to the loopback stock-404 decoy upstream without
    exposing a 502 differential.
    """
    ordered = sorted(users, key=lambda item: item.user_id)
    classic = "true" if spec.padding_mode == "plain" else "false"
    secure = "true" if spec.padding_mode == "dd" else "false"
    enabled = "true" if ordered else "false"

    api_lines: list[str]
    if spec.api_port is not None:
        api_token = derive_web_proxy_api_token(spec.base_path, spec.hostname, spec.api_port)
        api_lines = [
            "[server.api]",
            "enabled = true",
            f"listen = {_toml_str(f'127.0.0.1:{spec.api_port}')}",
            'whitelist = ["127.0.0.1/32"]',
            'gray_action = "drop"',
            f"auth_header = {_toml_str(f'Bearer {api_token}')}",
            "read_only = true",
        ]
    else:
        api_lines = [
            "[server.api]",
            "enabled = false",
        ]

    lines: list[str] = [
        "# Managed by Meridian. Manual edits will be replaced.",
        "[general]",
        f"data_path = {_toml_str(WEB_PROXY_STATE_DIR)}",
        "config_strict = true",
        "use_middle_proxy = false",
        "middle_proxy_nat_probe = false",
        "beobachten = false",
        "unknown_dc_file_log_enabled = false",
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
        *api_lines,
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
    if ordered:
        for user in ordered:
            secret = derive_web_proxy_secret(user.uuid, spec.hostname, spec.base_path)
            lines.append(f"{user.user_id} = {_toml_str(secret)}")
    else:
        lines.extend(
            [
                f"{_IDLE_USER} = {_toml_str(_IDLE_SECRET)}",
                "",
                "[access.user_enabled]",
                f"{_IDLE_USER} = false",
            ]
        )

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
            f"max_profiles = {MAX_WEB_PROXY_PROFILES}",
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
        f"ExecStart={WEB_PROXY_BINARY} run --log-level silent {WEB_PROXY_CONFIG}\n"
        "ExecReload=/bin/kill -HUP $MAINPID\n"
        "Restart=on-failure\n"
        "RestartSec=3\n"
        "LimitNOFILE=65536\n"
        "NoNewPrivileges=yes\n"
        "ProtectSystem=strict\n"
        "ProtectHome=yes\n"
        "PrivateTmp=yes\n"
        f"ReadWritePaths={WEB_PROXY_STATE_DIR}\n"
        "UMask=0077\n\n"
        "[Install]\n"
        "WantedBy=multi-user.target\n"
    )


def web_proxy_resources(
    spec: TelegramWebProxySpec,
    users: list[UserRecord],
    *,
    offline_expiry: bool = False,
    typed: bool = False,
) -> list[dict[str, Any]]:
    """Build the agent resources for one exit's Telegram WEB proxy.

    When *typed* is True (agents advertising `web_proxy_config` + `web_proxy_users`),
    emit typed config + users resources so `netagent` hot-reloads user changes via SIGHUP
    and enforces local offline expiry deadlines without restarting `netweb.service`.
    Otherwise fall back to the legacy `file` + `systemd_unit` pair.
    """
    if typed:
        ordered = sorted(users, key=lambda item: item.user_id)

        def deadline(user: UserRecord) -> dict[str, int]:
            if offline_expiry and user.expire_at:
                return {"expires_unix": ceil(datetime.fromisoformat(user.expire_at).timestamp())}
            return {}

        api_address = f"127.0.0.1:{spec.api_port}" if spec.api_port is not None else None
        api_token = (
            derive_web_proxy_api_token(spec.base_path, spec.hostname, spec.api_port)
            if spec.api_port is not None
            else None
        )
        return [
            {
                "id": WEB_PROXY_CONFIG_RESOURCE_ID,
                "depends_on": [],
                "kind": "web_proxy_config",
                "path": WEB_PROXY_CONFIG,
                "hostname": spec.hostname,
                "base_path": spec.base_path,
                "public_addr": spec.public_addr,
                "listen_port": spec.listen_port,
                "decoy_port": spec.decoy_port,
                "carrier": spec.carrier,
                "padding_mode": spec.padding_mode,
                "api_address": api_address,
                "api_token": api_token,
            },
            {
                "id": WEB_PROXY_USERS_RESOURCE_ID,
                "depends_on": [WEB_PROXY_CONFIG_RESOURCE_ID],
                "kind": "web_proxy_users",
                "users": [
                    {
                        "user_id": user.user_id,
                        "secret": derive_web_proxy_secret(user.uuid, spec.hostname, spec.base_path),
                        **deadline(user),
                    }
                    for user in ordered
                ],
            },
            {
                "id": WEB_PROXY_UNIT_RESOURCE_ID,
                "depends_on": [WEB_PROXY_CONFIG_RESOURCE_ID, WEB_PROXY_USERS_RESOURCE_ID],
                "kind": "systemd_unit",
                "name": WEB_PROXY_UNIT,
                "content": render_web_proxy_unit(),
                "enabled": True,
                "state": "started",
                "restart_on": [WEB_PROXY_CONFIG_RESOURCE_ID, WEB_PROXY_USERS_RESOURCE_ID],
            },
        ]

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
