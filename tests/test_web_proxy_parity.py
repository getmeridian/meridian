"""Parity tests for Telegram WEB proxy typed resources, hot reload, offline expiry, and privacy hygiene."""

from __future__ import annotations

import tomllib
from datetime import datetime
from pathlib import Path

import pytest

from meridian.compiler.models import NginxArtifactPayload, NginxRouteSpec
from meridian.control.errors import ServiceError
from meridian.control.models import NodeSpec, ServiceSettings, UserCreate, UserUpdate
from meridian.control.node_documents import with_users
from meridian.control.service import ControlService
from meridian.control.web_proxy_config import (
    WEB_PROXY_CONFIG_RESOURCE_ID,
    WEB_PROXY_UNIT_RESOURCE_ID,
    WEB_PROXY_USERS_RESOURCE_ID,
    render_telemt_toml,
    render_web_proxy_unit,
)
from meridian.core.agent_desired import (
    DesiredNodeState,
    SystemdUnitResource,
    WebProxyConfigResource,
    WebProxyUsersResource,
)
from meridian.core.agent_protocol import PollRequest
from meridian.core.telegram_web_proxy import (
    TelegramWebProxySpec,
    derive_web_proxy_api_token,
    derive_web_proxy_secret,
)
from meridian.provision import teardown_host
from meridian.reconciler.server_render import render_nginx_artifact

FLEET_ID = "11111111-2222-4333-8444-555555555555"
FUTURE = "2098-06-01T12:00:00.3Z"


def _spec(*, api_port: int | None = 20123) -> TelegramWebProxySpec:
    return TelegramWebProxySpec(
        exit_ref="main",
        hostname="tg.example.com",
        base_path="secretpath99",
        public_addr="198.51.100.10:443",
        listen_port=19123,
        decoy_port=19512,
        api_port=api_port,
        carrier="https",
        padding_mode="dd",
        region="DE",
    )


def _service_with_web_proxy(tmp_path: Path, *, api_port: int | None = 20123) -> tuple[ControlService, NodeSpec]:
    service = ControlService(tmp_path / "control.db", fleet_id=FLEET_ID, version="4.0.0")
    wp = _spec(api_port=api_port)
    spec = NodeSpec(resources=[], web_proxy=wp)
    service.put_settings(
        ServiceSettings(
            profile_title="Meridian",
            public_url="https://panel.example.com/subpath",
            telegram_web_proxies=[wp],
        )
    )
    service.put_node_spec("main", spec)
    return service, spec


def test_typed_web_proxy_capability_negotiation_expiry_and_rehello(tmp_path: Path) -> None:
    service, _ = _service_with_web_proxy(tmp_path)
    alice = service.create_user(UserCreate(username="alice"))
    bob = service.create_user(UserCreate(username="bob"))
    service.update_user("alice", UserUpdate(expire_at=FUTURE))

    def poll_doc(*, capabilities: tuple[str, ...] = (), recheck=None) -> dict:
        resp = service.poll(
            "main",
            PollRequest(have=None, wait_seconds=0),
            recheck=recheck,
            capabilities=capabilities,  # type: ignore[arg-type]
        )
        assert resp["desired"] is not None
        return resp["desired"]

    # Legacy agent (no web_proxy_* capabilities) receives legacy file + systemd_unit.
    legacy_doc = poll_doc()
    DesiredNodeState.model_validate(legacy_doc)
    kinds = {r["id"]: r["kind"] for r in legacy_doc["resources"]}
    assert kinds == {
        WEB_PROXY_CONFIG_RESOURCE_ID: "file",
        WEB_PROXY_UNIT_RESOURCE_ID: "systemd_unit",
    }

    # Upgrading agent announces web_proxy_config + web_proxy_users + offline_user_expiry -> recomposes immediately.
    service.node_seen(
        "main",
        "0.2.20",
        capabilities=["web_proxy_config", "web_proxy_users", "offline_user_expiry"],
    )
    typed_doc = poll_doc(
        capabilities=("web_proxy_config", "web_proxy_users", "offline_user_expiry"),
        recheck=lambda: True,
    )
    DesiredNodeState.model_validate(typed_doc)
    by_id = {r["id"]: r for r in typed_doc["resources"]}
    cfg = WebProxyConfigResource.model_validate(by_id[WEB_PROXY_CONFIG_RESOURCE_ID])
    users_res = WebProxyUsersResource.model_validate(by_id[WEB_PROXY_USERS_RESOURCE_ID])
    unit = SystemdUnitResource.model_validate(by_id[WEB_PROXY_UNIT_RESOURCE_ID])

    assert cfg.api_address == "127.0.0.1:20123"
    assert cfg.api_token == derive_web_proxy_api_token("secretpath99", "tg.example.com", 20123)
    assert unit.depends_on == [WEB_PROXY_CONFIG_RESOURCE_ID, WEB_PROXY_USERS_RESOURCE_ID]
    assert unit.restart_on == [WEB_PROXY_CONFIG_RESOURCE_ID, WEB_PROXY_USERS_RESOURCE_ID]
    assert unit.content == render_web_proxy_unit()

    by_user = {u.user_id: u for u in users_res.users}
    assert set(by_user) == {alice.user_id, bob.user_id}
    assert by_user[alice.user_id].secret == derive_web_proxy_secret(alice.uuid, "tg.example.com", "secretpath99")
    # Sub-second expiry rounds up (ceil) identically to Xray/Hysteria2 users.
    assert by_user[alice.user_id].expires_unix == int(datetime.fromisoformat(FUTURE).timestamp()) + 1
    assert by_user[bob.user_id].expires_unix is None

    # Stale session lacking web_proxy_config / web_proxy_users gets 401 re-hello.
    with pytest.raises(ServiceError) as exc:
        poll_doc(capabilities=("offline_user_expiry",), recheck=lambda: True)
    assert exc.value.status == 401

    # Partial capability (only web_proxy_config without web_proxy_users) falls back cleanly to legacy file.
    service.node_seen("main", "0.2.19", capabilities=["web_proxy_config"])
    fallback_doc = poll_doc()
    DesiredNodeState.model_validate(fallback_doc)
    assert {r["id"]: r["kind"] for r in fallback_doc["resources"]} == {
        WEB_PROXY_CONFIG_RESOURCE_ID: "file",
        WEB_PROXY_UNIT_RESOURCE_ID: "systemd_unit",
    }


def test_legacy_spec_without_api_port_deserializes_and_disables_api() -> None:
    raw = {
        "exit_ref": "main",
        "hostname": "tg.example.com",
        "base_path": "secretpath99",
        "public_addr": "198.51.100.10:443",
        "listen_port": 19123,
        "decoy_port": 19512,
        "carrier": "https",
        "padding_mode": "dd",
    }
    spec = TelegramWebProxySpec.model_validate(raw)
    assert spec.api_port is None
    assert "api_port" not in spec.model_dump(mode="json")

    toml = render_telemt_toml(spec, [])
    parsed = tomllib.loads(toml)
    assert parsed["server"]["api"] == {"enabled": False}
    assert parsed["access"]["users"] == {"_idle": "00000000000000000000000000000000"}
    assert parsed["access"]["user_enabled"] == {"_idle": False}

    resources = with_users(NodeSpec(resources=[], web_proxy=spec), [], typed_web_proxy=True)
    cfg = WebProxyConfigResource.model_validate(resources[0])
    assert cfg.api_address is None
    assert cfg.api_token is None


def test_api_token_derivation_is_deterministic_and_domain_separated() -> None:
    t1 = derive_web_proxy_api_token("slugA", "tg.example.com", 20123)
    t1_case = derive_web_proxy_api_token("slugA", "TG.EXAMPLE.COM", 20123)
    t_other_slug = derive_web_proxy_api_token("slugB", "tg.example.com", 20123)
    t_other_port = derive_web_proxy_api_token("slugA", "tg.example.com", 20124)
    assert len(t1) == 64
    assert t1 == t1_case
    assert t1 != t_other_slug
    assert t1 != t_other_port


def test_nginx_webproxy_x_forwarded_for_respects_forward_client_ip() -> None:
    base = NginxArtifactPayload(
        server_ref="srv-1",
        listener_port=18123,
        layer="http",
        tls_hostname="tg.example.com",
        decoy_port=19512,
        routes=[
            NginxRouteSpec(
                match="host_path",
                server_names=["tg.example.com"],
                path="secretpath99",
                backend_server_ref="srv-1",
                backend_port=19123,
                kind="webproxy",
            )
        ],
    )
    default_conf = render_nginx_artifact("nginx:main:webproxy", base, {"srv-1": "198.51.100.10"})
    assert "proxy_set_header X-Forwarded-For 127.0.0.1;" in default_conf
    assert "proxy_set_header X-Forwarded-For $remote_addr;" not in default_conf

    forwarded_conf = render_nginx_artifact(
        "nginx:main:webproxy",
        base.model_copy(update={"forward_client_ip": True}),
        {"srv-1": "198.51.100.10"},
    )
    assert "proxy_set_header X-Forwarded-For $remote_addr;" in forwarded_conf
    assert "proxy_set_header X-Forwarded-For 127.0.0.1;" not in forwarded_conf


def test_teardown_inspect_unit_accepts_silent_and_legacy_normal_netweb_units(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    units = tmp_path.resolve() / "units"
    units.mkdir()
    monkeypatch.setattr(teardown_host, "UNITS", units)

    def fake_cmd(*args: str) -> str:
        field = args[4]
        return {
            "LoadState": "loaded",
            "FragmentPath": str(units / "netweb.service"),
            "DropInPaths": "",
        }[field]

    monkeypatch.setattr(teardown_host, "command", fake_cmd)
    unit_file = units / "netweb.service"

    # New --log-level silent unit passes.
    unit_file.write_text(render_web_proxy_unit())
    assert teardown_host.inspect_unit("netweb", teardown_host.EXEC["netweb"]) is True

    # Legacy b23/b24 --log-level normal unit also passes cleanly during teardown.
    unit_file.write_text(
        "[Service]\nExecStart=/usr/local/bin/netweb run --log-level normal /etc/netagent/netweb.toml\n"
    )
    assert teardown_host.inspect_unit("netweb", teardown_host.EXEC["netweb"]) is True

    # Foreign unit is still refused.
    unit_file.write_text("[Service]\nExecStart=/usr/local/bin/other-daemon\n")
    with pytest.raises(teardown_host.Refuse):
        teardown_host.inspect_unit("netweb", teardown_host.EXEC["netweb"])


def test_people_bulk_enforces_max_users_per_inbound_on_web_proxy_users(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from meridian.control import people_bulk
    from meridian.core.people_bulk import BulkAction, BulkPreviewRequest

    service, _ = _service_with_web_proxy(tmp_path)
    service.create_user(UserCreate(username="alice"))
    service.create_user(UserCreate(username="bob"))
    service.update_user("bob", UserUpdate(status="disabled"))

    monkeypatch.setattr(people_bulk, "MAX_USERS_PER_INBOUND", 1)
    with pytest.raises(ServiceError, match="exceed 1 active people"):
        service.bulk.preview(BulkPreviewRequest(usernames=["bob"], action=BulkAction(action="enable")))
