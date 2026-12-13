"""End-to-end unit and integration tests for the Telegram WEB proxy role (`telemt` WEB mode, #98)."""

from __future__ import annotations

import base64
import hashlib
import json
import tomllib
from pathlib import Path
from unittest.mock import patch

import pytest

from meridian.cluster import ClusterConfig, RealityKeyBinding
from meridian.compiler import compile_topology
from meridian.compiler.models import (
    NginxArtifactPayload,
    NodeWorkloadPayload,
    ServiceSettingsPayload,
    WebProxyRuntimePayload,
)
from meridian.config import TELEMT_SHA256, TELEMT_VERSION, WEB_PROXY_BINARY_PATH
from meridian.control.models import NodeSpec, ServiceSettings, UserCreate, UserUpdate
from meridian.control.node_documents import with_users
from meridian.control.service import ControlService
from meridian.control.telegram_links import person_telegram_web_proxies
from meridian.control.ui_views import share_view
from meridian.control.web_proxy_config import (
    WEB_PROXY_CONFIG_RESOURCE_ID,
    WEB_PROXY_UNIT_RESOURCE_ID,
    render_telemt_toml,
    render_web_proxy_unit,
)
from meridian.core.access_profiles import AccessProfileIntent
from meridian.core.agent_desired import DesiredNodeState, FileResource, SystemdUnitResource
from meridian.core.deploy import DeployRequest
from meridian.core.setup import SetupDraft
from meridian.core.telegram_web_proxy import (
    TelegramWebProxyIntent,
    derive_web_proxy_secret,
    encode_web_proxy_link_secret,
    generate_web_proxy_base_path,
    telegram_web_proxy_links,
    validate_web_proxy_base_path,
)
from meridian.core.topology import (
    AccessIntent,
    ControlPlaneIntent,
    ExitIntent,
    ProtocolPathIntent,
    SetupIntent,
)
from meridian.diagnostics.web_proxy import check_web_proxy_base_path
from meridian.host_runtime import WEB_PROXY_CONFIG, WEB_PROXY_STATE_DIR, WEB_PROXY_UNIT
from meridian.provision.web_proxy import InstallWebProxy, WebProxyContext, parse_telemt_version
from meridian.reconciler.agent_spec import build_node_spec
from meridian.reconciler.resources import build_resource_actions
from meridian.reconciler.server_drivers import ServerDriverContext
from meridian.reconciler.server_render import render_nginx_artifact
from meridian.reconciler.web_proxy_driver import WebProxyRuntimeDriver
from meridian.servers import ServerEntry, ServerRegistry
from meridian.setup.editor import add_exit_to_intent
from meridian.setup.single_server import request_intent, single_server_intent
from meridian.ssh import CommandResult
from meridian.verification import resolve_deployment_verification_context


def _make_intent(*, web_proxy: TelegramWebProxyIntent | None = None, domain: str = "vpn.example.com") -> SetupIntent:
    return SetupIntent(
        control=ControlPlaneIntent(server_ref="srv-1", public_hostname="panel.example.com"),
        exits=[
            ExitIntent(
                id="main",
                server_ref="srv-1",
                region="DE",
                paths=[
                    ProtocolPathIntent(
                        id="reality-main",
                        protocol="reality",
                        public_port=443,
                        reality_sni="www.cloudflare.com",
                    ),
                    ProtocolPathIntent(
                        id="xhttp-main",
                        protocol="xhttp",
                        public_port=443,
                        tls_sni=domain,
                        host=domain,
                        path="xhttpsecret",
                    ),
                ],
                telegram_web_proxy=web_proxy,
            )
        ],
        default_egress_ref="main",
        access=AccessIntent(),
    )


def _cmd(returncode: int = 0, stdout: str = "", stderr: str = "") -> CommandResult:
    return CommandResult(args="sh", returncode=returncode, stdout=stdout, stderr=stderr)


class _FakeConn:
    def __init__(self, responses: dict[str, CommandResult] | None = None) -> None:
        self.commands: list[str] = []
        self.responses = responses or {}

    def run(self, command: str, timeout: int = 30) -> CommandResult:
        self.commands.append(command)
        for prefix, result in self.responses.items():
            if prefix in command:
                return result
        return _cmd()


class TestTelegramWebProxyCryptoAndValidation:
    def test_upstream_0x70_plain_secret_vector(self) -> None:
        # Exact test vector documented in telegramdesktop/tproxy-server IOS.md & ANDROID.md.
        encoded = encode_web_proxy_link_secret(
            "8561944064fc730cbfa4473562d8ec59",
            base_path="phcf2vfe7zgbrslg",
            padding_mode="plain",
        )
        assert encoded == "cIVhlEBk_HMMv6RHNWLY7Fk"

    def test_0x70_dd_secret_encoding_and_links(self) -> None:
        secret = "000102030405060708090a0b0c0d0e0f"
        tg_url, web_url = telegram_web_proxy_links("TG.Example.COM", "abc/def_1", secret, padding_mode="dd")
        expected_secret = base64.urlsafe_b64encode(bytes([0x70, 0xDD]) + bytes.fromhex(secret)).rstrip(b"=").decode()
        assert tg_url == f"tg://webproxy?server=tg.example.com%2Fabc%2Fdef_1&secret={expected_secret}"
        assert web_url == f"https://t.me/webproxy?server=tg.example.com%2Fabc%2Fdef_1&secret={expected_secret}"

    def test_root_links_keep_hex_secret(self) -> None:
        secret = "000102030405060708090a0b0c0d0e0f"
        tg_dd, _ = telegram_web_proxy_links("tg.example.com", "", secret, padding_mode="dd")
        tg_plain, _ = telegram_web_proxy_links("tg.example.com", "", secret, padding_mode="plain")
        assert tg_dd == f"tg://webproxy?server=tg.example.com&secret=dd{secret}"
        assert tg_plain == f"tg://webproxy?server=tg.example.com&secret={secret}"

    def test_per_person_secret_derivation_is_domain_separated_and_rotates(self) -> None:
        u1 = "11111111-1111-4111-8111-111111111111"
        u2 = "22222222-2222-4222-8222-222222222222"
        s1 = derive_web_proxy_secret(u1, "tg.example.com", "slug1234")
        s1_again = derive_web_proxy_secret(u1.upper(), "TG.EXAMPLE.COM", "slug1234")
        s1_other_path = derive_web_proxy_secret(u1, "tg.example.com", "SLUG1234")
        s2 = derive_web_proxy_secret(u2, "tg.example.com", "slug1234")
        assert len(s1) == 32
        assert s1 == s1_again
        assert s1 != s1_other_path  # base_path is case-sensitive
        assert s1 != s2
        assert s1 != u1.replace("-", "")

    def test_base_path_validation_and_generator(self) -> None:
        generated = generate_web_proxy_base_path()
        assert len(generated) == 16
        assert validate_web_proxy_base_path(generated) == generated
        assert validate_web_proxy_base_path("Dobry-Cola/super_app") == "Dobry-Cola/super_app"
        for bad in ("", "/leading", "trailing/", "a//b", "../escape", "has space", "a" * 129, "кириллица"):
            with pytest.raises(ValueError):
                validate_web_proxy_base_path(bad)

    def test_intent_enforces_dedicated_fqdn(self) -> None:
        with pytest.raises(ValueError, match="domain name"):
            TelegramWebProxyIntent(hostname="198.51.100.10", base_path="abcd1234")
        with pytest.raises(ValueError, match="dedicated"):
            _make_intent(web_proxy=TelegramWebProxyIntent(hostname="vpn.example.com", base_path="abcd1234"))
        with pytest.raises(ValueError, match="dedicated"):
            _make_intent(web_proxy=TelegramWebProxyIntent(hostname="panel.example.com", base_path="abcd1234"))
        with pytest.raises(ValueError, match="dedicated"):
            _make_intent(web_proxy=TelegramWebProxyIntent(hostname="www.cloudflare.com", base_path="abcd1234"))


class TestCompilerAndNginxRendering:
    def test_no_web_proxy_omits_field_from_serialized_intent(self) -> None:
        intent = _make_intent(web_proxy=None)
        dumped = intent.model_dump(mode="json")
        assert "telegram_web_proxy" not in dumped["exits"][0]
        plan = compile_topology(intent)
        assert not any(isinstance(r.payload, WebProxyRuntimePayload) for r in plan.resources)

    def test_setup_draft_round_trips_web_proxy_and_masks_base_path(self) -> None:
        wp = TelegramWebProxyIntent(hostname="tg.example.com", base_path="s3cr3tSlug1234", carrier="websocket")
        intent = _make_intent(web_proxy=wp)
        round_tripped = SetupDraft.from_intent(intent).to_intent()
        assert round_tripped.exits[0].telegram_web_proxy == wp
        cluster = ClusterConfig(topology_intent=intent)
        assert "s3cr3tSlug1234" in cluster.secret_values()

    def test_compile_emits_runtime_cert_nginx_stream_and_settings(self) -> None:
        wp = TelegramWebProxyIntent(hostname="tg.example.com", base_path="secretpath99")
        intent = _make_intent(web_proxy=wp)
        plan = compile_topology(intent)

        runtime = next(r for r in plan.resources if isinstance(r.payload, WebProxyRuntimePayload))
        assert runtime.logical_id == "webproxy:main"
        assert runtime.payload.hostname == "tg.example.com"
        assert runtime.payload.base_path == "secretpath99"
        assert runtime.payload.carrier == "https"
        assert 19000 <= runtime.payload.listen_port < 19500
        assert 19500 <= runtime.payload.decoy_port < 20000
        assert runtime.payload.api_port is not None
        assert 20000 <= runtime.payload.api_port < 20500

        http_art = next(
            r
            for r in plan.resources
            if isinstance(r.payload, NginxArtifactPayload)
            and r.payload.layer == "http"
            and r.payload.tls_hostname == "tg.example.com"
        )
        assert http_art.payload.decoy_port == runtime.payload.decoy_port
        assert http_art.payload.routes[0].kind == "webproxy"
        assert http_art.payload.routes[0].path == "secretpath99"

        rendered = render_nginx_artifact(http_art.logical_id, http_art.payload, {"srv-1": "198.51.100.10"})
        assert "map $http_upgrade $meridian_upgrade_" in rendered
        assert "keepalive 64;" in rendered
        assert f"listen 127.0.0.1:{runtime.payload.decoy_port};" in rendered
        assert "client_max_body_size 2m;" in rendered
        assert "location = /secretpath99 { return 404; }" in rendered
        assert "location ^~ /secretpath99/ {" in rendered
        assert "proxy_set_header Host $host;" in rendered
        assert "proxy_set_header X-Forwarded-For 127.0.0.1;" in rendered
        assert "proxy_set_header X-Forwarded-For $remote_addr;" not in rendered
        assert "proxy_set_header Upgrade $http_upgrade;" in rendered
        assert "proxy_read_timeout 65s;" in rendered
        assert "proxy_request_buffering off;" in rendered
        assert "proxy_buffering off;" in rendered
        assert "proxy_next_upstream off;" in rendered
        assert "access_log off;" in rendered
        assert "location / { return 404; }" in rendered

        stream_art = next(
            r for r in plan.resources if isinstance(r.payload, NginxArtifactPayload) and r.payload.layer == "stream"
        )
        assert any("tg.example.com" in route.server_names for route in stream_art.payload.routes)

        workload = next(r.payload for r in plan.resources if isinstance(r.payload, NodeWorkloadPayload))
        assert workload.web_proxy is not None
        assert workload.web_proxy.hostname == "tg.example.com"
        assert workload.web_proxy.listen_port == runtime.payload.listen_port
        assert workload.web_proxy.api_port == runtime.payload.api_port

        settings = next(r.payload for r in plan.resources if isinstance(r.payload, ServiceSettingsPayload))
        assert len(settings.telegram_web_proxies) == 1
        assert settings.telegram_web_proxies[0].hostname == "tg.example.com"


class TestProvisionAndDriver:
    def test_parse_telemt_version(self) -> None:
        assert parse_telemt_version("telemt 3.5.17\n") == "3.5.17"
        assert parse_telemt_version("telemt 3.5.17-rc1") == "3.5.17-rc1"
        assert parse_telemt_version("unknown") == ""

    def test_install_skips_when_already_at_pinned_version(self) -> None:
        conn = _FakeConn({f"{WEB_PROXY_BINARY_PATH} --version": _cmd(0, f"telemt {TELEMT_VERSION}\n")})
        result = InstallWebProxy().run(conn, WebProxyContext())
        assert result.status == "ok"
        assert "already installed" in result.detail
        assert not any("curl" in cmd for cmd in conn.commands)

    def test_install_rejects_checksum_mismatch(self) -> None:
        conn = _FakeConn(
            {
                f"{WEB_PROXY_BINARY_PATH} --version": _cmd(127, "", "not found"),
                "uname -m": _cmd(0, "x86_64\n"),
                "sha256sum": _cmd(0, "0" * 64 + "\n"),
            }
        )
        result = InstallWebProxy().run(conn, WebProxyContext())
        assert result.status == "failed"
        assert "checksum mismatch" in result.detail

    def test_install_downloads_verifies_and_installs_atomically(self) -> None:
        conn = _FakeConn(
            {
                f"{WEB_PROXY_BINARY_PATH} --version": _cmd(127, "", "not found"),
                "uname -m": _cmd(0, "x86_64\n"),
                "sha256sum": _cmd(0, TELEMT_SHA256["x86_64-linux-musl"] + "\n"),
                "mktemp -d": _cmd(0, "/tmp/tmp.stage123\n"),
                "/tmp/tmp.stage123/telemt --version": _cmd(0, f"telemt {TELEMT_VERSION}\n"),
            }
        )
        result = InstallWebProxy().run(conn, WebProxyContext())
        assert result.status == "ok"
        assert any(f"mv -f {WEB_PROXY_BINARY_PATH}.new {WEB_PROXY_BINARY_PATH}" in cmd for cmd in conn.commands)

    def test_driver_observe_and_retire(self) -> None:
        wp = TelegramWebProxyIntent(hostname="tg.example.com", base_path="secretpath99")
        plan = compile_topology(_make_intent(web_proxy=wp))
        action = next(
            item
            for item in build_resource_actions(plan, generation=1)
            if isinstance(item.resource.payload, WebProxyRuntimePayload)
        )
        conn = _FakeConn(
            {
                f"{WEB_PROXY_BINARY_PATH} --version": _cmd(0, f"telemt {TELEMT_VERSION}\n"),
                f"test -d {WEB_PROXY_STATE_DIR}": _cmd(0),
            }
        )
        ctx = ServerDriverContext(
            plan=plan,
            cluster=ClusterConfig(),
            server_addresses={"srv-1": "198.51.100.10"},
            connection_for=lambda _ref: conn,
        )
        driver = WebProxyRuntimeDriver(ctx)
        obs = driver.observe(action, None)
        assert obs.exists and not obs.mismatches and obs.observed_hash == action.expected_hash


class TestControlServiceLiveSyncAndConnectionPages:
    def _setup_service(self, tmp_path: Path, *, with_profiles: bool = False) -> tuple[ControlService, NodeSpec]:
        service = ControlService(
            tmp_path / "control.db",
            fleet_id="11111111-2222-4333-8444-555555555555",
            version="4.0.0b23",
        )
        wp = TelegramWebProxyIntent(hostname="tg.example.com", base_path="secretpath99", carrier="https")
        intent = _make_intent(web_proxy=wp)
        if with_profiles:
            intent = add_exit_to_intent(
                intent,
                server_ref="srv-2",
                title="other",
                reality_sni="www.google.com",
                address="198.51.100.20",
                region="NL",
            )
            intent = intent.model_copy(
                update={
                    "access_profiles": [
                        AccessProfileIntent(id="vip", grants=["exit:main"]),
                        AccessProfileIntent(id="other-only", grants=["exit:exit-other"]),
                    ]
                }
            )
        plan = compile_topology(intent)
        workload = next(
            r.payload
            for r in plan.resources
            if isinstance(r.payload, NodeWorkloadPayload) and r.payload.workload_ref == "main"
        )
        settings_payload = next(r.payload for r in plan.resources if isinstance(r.payload, ServiceSettingsPayload))
        assert workload.web_proxy is not None
        node_wp = workload.web_proxy.model_copy(update={"public_addr": "198.51.100.10:443"})
        keys = RealityKeyBinding(
            public_key="a" * 43,
            private_key="b" * 43,
            short_id="0123456789abcdef",
        )
        spec = build_node_spec(
            workload.profile,
            reality_keys=keys,
            arch="x86_64",
            access_profiles=workload.access_profiles,
            web_proxy=node_wp,
        )
        service.put_settings(
            ServiceSettings(
                profile_title="Meridian",
                public_url="https://panel.example.com/subpath",
                access_profiles=settings_payload.access_profiles,
                telegram_web_proxies=settings_payload.telegram_web_proxies,
                exit_countries=["DE"],
            )
        )
        service.put_node_spec("main", spec)
        return service, spec

    def test_toml_and_agent_resources_parse_and_validate_with_zero_and_active_users(self, tmp_path: Path) -> None:
        service, spec = self._setup_service(tmp_path)
        assert spec.web_proxy is not None

        empty_toml = render_telemt_toml(spec.web_proxy, [])
        parsed_empty = tomllib.loads(empty_toml)
        assert parsed_empty["general"]["use_middle_proxy"] is False
        assert parsed_empty["general"]["middle_proxy_nat_probe"] is False
        assert parsed_empty["general"]["beobachten"] is False
        assert parsed_empty["general"]["unknown_dc_file_log_enabled"] is False
        assert parsed_empty["censorship"] == {"mask": False, "tls_emulation": False}
        assert parsed_empty["network"] == {"stun_use": False, "http_ip_detect_urls": []}
        assert parsed_empty["server"]["api"]["enabled"] is True
        assert parsed_empty["server"]["api"]["listen"] == f"127.0.0.1:{spec.web_proxy.api_port}"
        assert parsed_empty["server"]["api"]["whitelist"] == ["127.0.0.1/32"]
        assert parsed_empty["server"]["api"]["gray_action"] == "drop"
        assert parsed_empty["server"]["api"]["read_only"] is True
        assert parsed_empty["server"]["api"]["auth_header"].startswith("Bearer ")
        assert parsed_empty["access"]["users"] == {"_idle": "00000000000000000000000000000000"}
        assert parsed_empty["access"]["user_enabled"] == {"_idle": False}
        assert parsed_empty["web"]["enabled"] is False
        assert parsed_empty["web"]["limits"]["max_profiles"] == 10000
        assert parsed_empty["web"]["limits"]["max_sessions_global"] == 128
        assert parsed_empty["web"]["limits"]["max_sessions_per_ip"] == 128
        assert parsed_empty["web"]["limits"]["max_bootstraps_global"] == 512
        assert parsed_empty["web"]["limits"]["max_bootstraps_per_ip"] == 512
        assert "profiles" not in parsed_empty["web"]["vhosts"][0]
        assert parsed_empty["web"]["vhosts"][0]["decoy"] == {
            "mode": "http_upstream",
            "upstream": f"http://127.0.0.1:{spec.web_proxy.decoy_port}",
        }
        unit_text = render_web_proxy_unit()
        assert "--log-level silent" in unit_text
        assert "ExecReload=/bin/kill -HUP $MAINPID" in unit_text
        assert "ReadOnlyPaths=" not in unit_text

        alice = service.create_user(UserCreate(username="alice"))
        bob = service.create_user(UserCreate(username="bob"))
        service.update_user("bob", UserUpdate(status="disabled"))
        resources = with_users(spec, service.list_users())

        cfg_raw = next(r for r in resources if r["id"] == WEB_PROXY_CONFIG_RESOURCE_ID)
        unit_raw = next(r for r in resources if r["id"] == WEB_PROXY_UNIT_RESOURCE_ID)
        cfg = FileResource.model_validate(cfg_raw)
        unit = SystemdUnitResource.model_validate(unit_raw)
        assert cfg.path == WEB_PROXY_CONFIG
        assert cfg.mode == "0600"
        assert cfg.sensitive is True
        assert unit.name == WEB_PROXY_UNIT
        assert unit.restart_on == [WEB_PROXY_CONFIG_RESOURCE_ID]
        assert unit.content == render_web_proxy_unit()

        decoded = base64.b64decode(cfg.content_b64 or "").decode("utf-8")
        assert hashlib.sha256(decoded.encode("utf-8")).hexdigest() == cfg.sha256
        parsed = tomllib.loads(decoded)
        assert parsed["web"]["enabled"] is True
        assert list(parsed["access"]["users"].keys()) == [alice.user_id]
        assert bob.user_id not in parsed["access"]["users"]
        assert parsed["web"]["vhosts"][0]["profiles"] == [
            {"user": alice.user_id, "secret_mode": "dd", "max_sessions": 16}
        ]

        # DesiredNodeState signed by ControlService validates end-to-end.
        node_row = service._node("main")
        assert node_row is not None and node_row["document"]
        DesiredNodeState.model_validate_json(node_row["document"])

    def test_rotation_and_revocation_immediately_recompose_node_document(self, tmp_path: Path) -> None:
        service, _ = self._setup_service(tmp_path)
        alice = service.create_user(UserCreate(username="alice"))
        rev1 = service.node_status("main")
        assert rev1.revision is not None
        links_before = person_telegram_web_proxies(alice, service.settings())
        assert len(links_before) == 1

        rotated = service.rotate_credentials("alice", expected_generation=alice.credential_generation).user
        rev2 = service.node_status("main")
        assert rev2.revision is not None
        assert rev2.revision > rev1.revision
        links_after = person_telegram_web_proxies(rotated, service.settings())
        assert links_after[0].tg_url != links_before[0].tg_url

        service.delete_user("alice")
        rev3 = service.node_status("main")
        assert rev3.revision is not None
        assert rev3.revision > rev2.revision

    def test_connection_page_config_and_share_view_include_telegram_proxy_without_raw_secret(
        self, tmp_path: Path
    ) -> None:
        service, _ = self._setup_service(tmp_path)
        alice = service.create_user(UserCreate(username="alice"))

        cfg_resp = service.pages.render(alice.sub_token, "config.json")
        assert cfg_resp.status == 200
        cfg_data = json.loads(cfg_resp.body)
        assert len(cfg_data["telegram_proxies"]) == 1
        entry = cfg_data["telegram_proxies"][0]
        assert entry["label"] == "Telegram WEB (DE)"
        assert entry["tg_url"].startswith("tg://webproxy?server=tg.example.com%2Fsecretpath99&secret=")
        assert entry["web_url"].startswith("https://t.me/webproxy?server=tg.example.com%2Fsecretpath99&secret=")
        assert entry["qr_b64"]
        # Raw 32-hex secret must never appear unencoded in the handoff payload.
        raw_secret = derive_web_proxy_secret(alice.uuid, "tg.example.com", "secretpath99")
        assert raw_secret not in cfg_resp.body

        share = share_view(service, "alice")
        assert len(share.telegram_proxies) == 1
        assert share.telegram_proxies[0].qr_svg.startswith("data:image/svg+xml")

        # Disabled user receives no Telegram WEB proxy entries.
        service.update_user("alice", UserUpdate(status="disabled"))
        disabled_cfg = json.loads(service.pages.render(alice.sub_token, "config.json").body)
        assert "telegram_proxies" not in disabled_cfg

    def test_access_profiles_gate_telegram_web_proxy_toml_and_links(self, tmp_path: Path) -> None:
        service, spec = self._setup_service(tmp_path, with_profiles=True)
        vip = service.create_user(UserCreate(username="vipuser", profiles=["vip"]))
        other = service.create_user(UserCreate(username="otheruser", profiles=["other-only"]))
        assert len(person_telegram_web_proxies(vip, service.settings())) == 1
        assert person_telegram_web_proxies(other, service.settings()) == []

        resources = with_users(spec, service.list_users(), profiles=service.settings().access_profiles)
        cfg = FileResource.model_validate(next(r for r in resources if r["id"] == WEB_PROXY_CONFIG_RESOURCE_ID))
        parsed = tomllib.loads(base64.b64decode(cfg.content_b64 or "").decode("utf-8"))
        assert list(parsed["access"]["users"].keys()) == [vip.user_id]
        assert other.user_id not in parsed["access"]["users"]


class TestCliIntentHelpersAndActiveProbing:
    def test_single_server_intent_preserves_base_path_on_redeploy(self) -> None:
        req1 = DeployRequest(ip="198.51.100.10", telegram_proxy_domain="tg.example.com")
        intent1 = request_intent(None, req1, server_ref="srv-1", address="198.51.100.10")
        wp1 = intent1.exits[0].telegram_web_proxy
        assert wp1 is not None and wp1.hostname == "tg.example.com" and wp1.carrier == "https"

        req2 = DeployRequest(
            ip="198.51.100.10", telegram_proxy_domain="tg.example.com", telegram_proxy_carrier="websocket"
        )
        intent2 = request_intent(intent1, req2, server_ref="srv-1", address="198.51.100.10")
        wp2 = intent2.exits[0].telegram_web_proxy
        assert wp2 is not None and wp2.base_path == wp1.base_path and wp2.carrier == "websocket"

        intent3 = single_server_intent(intent2, server_ref="srv-1", address="198.51.100.10")
        assert intent3.exits[0].telegram_web_proxy == wp2

    def test_add_exit_to_intent_attaches_web_proxy(self) -> None:
        base = _make_intent()
        updated = add_exit_to_intent(
            base,
            server_ref="srv-2",
            title="finland",
            reality_sni="www.google.com",
            address="198.51.100.20",
            region="FI",
            telegram_proxy_domain="fi-tg.example.com",
            telegram_proxy_carrier="https",
        )
        added = next(e for e in updated.exits if e.server_ref == "srv-2")
        assert added.telegram_web_proxy is not None
        assert added.telegram_web_proxy.hostname == "fi-tg.example.com"

    def test_verification_context_registers_internal_ports_and_managed_route(self, tmp_path: Path) -> None:
        wp = TelegramWebProxyIntent(hostname="tg.example.com", base_path="secretpath99")
        intent = _make_intent(web_proxy=wp)
        cluster = ClusterConfig(topology_intent=intent)
        registry = ServerRegistry(tmp_path / "servers.yml")
        registry.add(ServerEntry(id="srv-1", host="198.51.100.10", name="main"))

        _, ctx, _ = resolve_deployment_verification_context(registry, "198.51.100.10", cluster=cluster)
        assert "tg.example.com" in ctx.domains
        assert ctx.web_proxy_base_paths == {"tg.example.com": "secretpath99"}
        assert any(r.kind == "managed" and r.tls_sni == "tg.example.com" for r in ctx.https_routes)
        assert any(key.startswith("webproxy/backend/") for key in ctx.internal_ports)
        assert any(key.startswith("webproxy/decoy/") for key in ctx.internal_ports)

    def test_check_web_proxy_base_path_passes_on_clean_404_and_fails_on_redirect_or_leak(self) -> None:
        clean_responses = {
            "/": (404, {"server": "nginx"}, b"404 Not Found"),
            "/slug99": (404, {"server": "nginx"}, b"404 Not Found"),
            "/slug99/": (404, {"server": "nginx"}, b"404 Not Found"),
            "/slug99/api/v1/session": (404, {"server": "nginx"}, b"404 Not Found"),
        }
        with patch(
            "meridian.diagnostics.web_proxy.https_get",
            side_effect=lambda ip, path, **kw: clean_responses[path],
        ):
            ok_check = check_web_proxy_base_path("198.51.100.10", "tg.example.com", "slug99")
        assert ok_check.status == "passed"

        leaky_responses = {
            "/": (404, {"server": "nginx"}, b"404 Not Found"),
            "/slug99": (301, {"location": "/slug99/"}, b""),
            "/slug99/": (200, {"server": "telemt"}, b"bridge"),
            "/slug99/api/v1/session": (404, {"server": "nginx"}, b"404 Not Found"),
        }
        with patch(
            "meridian.diagnostics.web_proxy.https_get",
            side_effect=lambda ip, path, **kw: leaky_responses[path],
        ):
            bad_check = check_web_proxy_base_path("198.51.100.10", "tg.example.com", "slug99")
        assert bad_check.status == "failed"
        codes = {f.code for f in bad_check.findings}
        assert "WEB_PROXY_REDIRECT_LEAK" in codes
        assert "WEB_PROXY_DECOY_DIFFERENTIAL" in codes

    def test_revision_draft_accepts_telegram_web_proxy_without_secret_path_rejection(self) -> None:
        from meridian.service_fence import RevisionDraft

        intent = _make_intent(
            web_proxy=TelegramWebProxyIntent(hostname="tg.example.com", base_path="slug99", padding_mode="plain")
        )
        plan = compile_topology(intent)
        draft = RevisionDraft.from_intent(intent, plan_hash=plan.plan_hash, review_hash=plan.plan_hash)
        assert draft.intent["exits"][0]["telegram_web_proxy"]["hostname"] == "tg.example.com"
        assert draft.intent["exits"][0]["telegram_web_proxy"]["padding_mode"] == "plain"

    def test_editor_deploy_and_fleet_document_round_trip_without_leaking_base_path(self, tmp_path: Path) -> None:
        from meridian.core.fleet_document import intent_changes
        from meridian.core.validation import CoreInputError
        from meridian.setup.editor import remove_exit_telegram_web_proxy, set_exit_telegram_web_proxy
        from meridian.setup.fleet_document import (
            dump_fleet_document,
            fleet_document,
            intent_from_document,
            parse_fleet_document,
        )

        base = _make_intent()
        added = set_exit_telegram_web_proxy(base, "main", "tg.example.com", carrier="https")
        assert added.exits[0].telegram_web_proxy is not None
        first_slug = added.exits[0].telegram_web_proxy.base_path

        # Changing carrier on same hostname preserves base_path.
        updated = set_exit_telegram_web_proxy(added, "main", "tg.example.com", carrier="websocket")
        assert updated.exits[0].telegram_web_proxy is not None
        assert updated.exits[0].telegram_web_proxy.base_path == first_slug
        assert updated.exits[0].telegram_web_proxy.carrier == "websocket"

        # Changing hostname rotates base_path.
        moved = set_exit_telegram_web_proxy(updated, "main", "tg2.example.com", carrier="https")
        assert moved.exits[0].telegram_web_proxy is not None
        assert moved.exits[0].telegram_web_proxy.base_path != first_slug

        # Fleet document strips base_path on export and carries it back on import.
        registry = ServerRegistry(tmp_path / "servers.json")
        registry.add(ServerEntry(id="srv-1", host="198.51.100.10", name="main"))
        doc = fleet_document(updated, registry)
        exported_proxy = doc["exits"][0]["telegram_web_proxy"]
        assert exported_proxy == {"hostname": "tg.example.com", "carrier": "websocket"}
        assert "base_path" not in exported_proxy

        parsed = parse_fleet_document(dump_fleet_document(doc))
        reimported = intent_from_document(parsed, updated, registry)
        assert reimported.exits[0].telegram_web_proxy is not None
        assert reimported.exits[0].telegram_web_proxy.base_path == first_slug

        # Explicitly supplying base_path in a fleet file is rejected.
        doc_with_slug = {
            **parsed,
            "exits": [{**parsed["exits"][0], "telegram_web_proxy": {**exported_proxy, "base_path": "leaked"}}],
        }
        with pytest.raises(CoreInputError, match="base_path"):
            intent_from_document(doc_with_slug, updated, registry)

        # Intent changes format clean field diffs.
        diff = intent_changes(added, updated)
        assert any(
            c.field == "telegram_web_proxy.carrier" and c.before == "https" and c.after == "websocket" for c in diff
        )

        # Removal via editor and deploy --no-telegram-proxy both clear the proxy cleanly.
        removed = remove_exit_telegram_web_proxy(updated, "main")
        assert removed.exits[0].telegram_web_proxy is None
        removed_deploy = single_server_intent(
            updated, server_ref="srv-1", address="198.51.100.10", no_telegram_proxy=True
        )
        assert removed_deploy.exits[0].telegram_web_proxy is None

    def test_fleet_view_and_person_access_surface_telegram_web_proxy_secret_free(self, tmp_path: Path) -> None:
        from meridian.control.models import NodeSpec, ServiceSettings, UserCreate
        from meridian.control.service import ControlService
        from meridian.control.ui_views import fleet_view
        from meridian.core.telegram_web_proxy import TelegramWebProxySpec

        service = ControlService(
            tmp_path / "control.sqlite",
            fleet_id="11111111-1111-4111-8111-111111111111",
            version="4.0.0",
        )
        spec = TelegramWebProxySpec(
            exit_ref="main",
            hostname="tg.example.com",
            base_path="hidden99",
            public_addr="198.51.100.10:443",
            listen_port=19000,
            decoy_port=19500,
            carrier="https",
            region="DE",
            inbound_refs=["main:vless"],
        )
        service.put_node_spec("main", NodeSpec(resources=[], web_proxy=spec))
        service.put_settings(
            ServiceSettings(
                profile_title="Test",
                public_url="https://panel.example.com",
                telegram_web_proxies=[spec],
            )
        )
        alice = service.create_user(UserCreate(username="alice"))
        fleet = fleet_view(service)
        assert len(fleet.servers) == 1
        assert fleet.servers[0].web_proxy is not None
        assert fleet.servers[0].web_proxy.hostname == "tg.example.com"
        assert fleet.servers[0].web_proxy.carrier == "https"
        assert "hidden99" not in fleet.model_dump_json()

        access = service.access.person(alice.username)
        assert len(access.telegram_proxies) == 1
        assert access.telegram_proxies[0].hostname == "tg.example.com"
        assert access.telegram_proxies[0].granted_by == ["default"]
        assert access.telegram_proxies[0].available is True

    def test_auto_reflector_and_hostname_classification_and_cli_requests(self) -> None:
        from meridian.commands.telegram_proxy import telegram_proxy_guidance_lines
        from meridian.core.command_inputs import NodeAddRequest, TelegramProxyChangeRequest
        from meridian.core.deploy import DeployRequest
        from meridian.core.telegram_web_proxy import (
            auto_reflector_hostname,
            classify_telegram_proxy_hostname,
            telegram_proxy_docs_url,
        )

        assert auto_reflector_hostname("198.51.100.10") == "198-51-100-10.sslip.io"
        assert auto_reflector_hostname("2001:db8::1") == "2001-db8--1.sslip.io"
        with pytest.raises(ValueError, match="server IP"):
            auto_reflector_hostname("exit.example.com")

        assert classify_telegram_proxy_hostname("198-51-100-10.sslip.io") == "reflector"
        assert classify_telegram_proxy_hostname("198.51.100.10.nip.io") == "reflector"
        assert classify_telegram_proxy_hostname("myvpn.dynv6.net") == "free_ddns"
        assert classify_telegram_proxy_hostname("myvpn.duckdns.org") == "free_ddns"
        assert classify_telegram_proxy_hostname("myvpn.dpdns.org") == "free_ddns"
        assert classify_telegram_proxy_hostname("tg.example.com") == "own"

        assert telegram_proxy_docs_url("ru") == "https://getmeridian.org/ru/telegram-proxy/"
        assert telegram_proxy_docs_url("unknown") == "https://getmeridian.org/en/telegram-proxy/"

        assert TelegramProxyChangeRequest(target="main", auto=True).auto is True
        assert TelegramProxyChangeRequest(target="main", domain="auto").domain == "auto"
        assert DeployRequest(ip="198.51.100.10", telegram_proxy_domain="auto").telegram_proxy_domain == "auto"
        assert NodeAddRequest(ip="198.51.100.10", telegram_proxy_domain="auto").telegram_proxy_domain == "auto"

        with pytest.raises(ValueError, match="not both"):
            TelegramProxyChangeRequest(target="main", domain="tg.example.com", auto=True)
        with pytest.raises(ValueError, match="not a combination"):
            TelegramProxyChangeRequest(target="main", auto=True, remove=True)

        reflector_lines = telegram_proxy_guidance_lines("198-51-100-10.sslip.io", exit_id="main", lang="en")
        assert any("sslip.io" in line and "Let's Encrypt" in line for line in reflector_lines)
        assert any("https://getmeridian.org/en/telegram-proxy/" in line for line in reflector_lines)
        ddns_lines = telegram_proxy_guidance_lines("myvpn.dynv6.net", exit_id="main", lang="ru")
        assert any("https://getmeridian.org/ru/telegram-proxy/" in line for line in ddns_lines)
