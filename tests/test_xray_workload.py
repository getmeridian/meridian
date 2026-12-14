"""V4 workload rendering keeps protocol and secret state isolated."""

from __future__ import annotations

import ipaddress
import json
import re
import socket
import subprocess
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pytest

from meridian.cluster import RealityKeyBinding
from meridian.compiler.models import (
    ConfigProfilePayload,
    EgressBalancerSpec,
    InboundPayload,
    ServiceOutboundSpec,
    WorkloadRouteSpec,
)
from meridian.core.topology import OrderedRouteIntent, RoutingGatewayIntent
from meridian.host_runtime import certificate_directory
from meridian.xray_workload import (
    EXIT_DOH_RESOLVERS,
    ServiceRouteCredential,
    WorkloadConfigError,
    render_workload_config,
)
from tests.support.topology import compile_panel_pass, single_exit_intent

_EDGE_A_TAG = "meridian-edge-0dbff829e6d1bdd5"
_EDGE_B_TAG = "meridian-edge-c123917cc6e24846"


def _profile(*, warp: bool = False) -> ConfigProfilePayload:
    inbounds = [
        InboundPayload(
            workload_ref="exit-a",
            protocol="reality",
            tag="meridian-exit-a-reality",
            listen_port=10443,
            public_port=443,
            reality_sni="www.microsoft.com",
            reality_server_names=["www.microsoft.com", "relay.example.com"],
        ),
        InboundPayload(
            workload_ref="exit-a",
            protocol="xhttp",
            tag="meridian-exit-a-xhttp",
            listen_port=30443,
            public_port=443,
            tls_sni="vpn-a.example.com",
            host="vpn-a.example.com",
            path="xhttp-a",
        ),
        InboundPayload(
            workload_ref="exit-a",
            protocol="wss",
            tag="meridian-exit-a-wss",
            listen_port=20443,
            public_port=443,
            tls_sni="vpn-a.example.com",
            host="vpn-a.example.com",
            path="ws-a",
        ),
        InboundPayload(
            workload_ref="exit-a",
            protocol="hysteria2",
            tag="meridian-exit-a-hysteria2",
            listen_port=443,
            public_port=443,
            tls_sni="vpn-a.example.com",
        ),
    ]
    return ConfigProfilePayload(
        workload_id="exit-a",
        name="Meridian v4 exit-a",
        inbound_refs=[
            "inbound:exit-a:reality",
            "inbound:exit-a:xhttp",
            "inbound:exit-a:wss",
            "inbound:exit-a:hysteria2",
        ],
        inbounds=inbounds,
        outbound_tags=["warp"] if warp else ["direct"],
    )


def _keys() -> RealityKeyBinding:
    return RealityKeyBinding(
        public_key="public-a",
        private_key="private-a",
        short_id="0123456789abcdef",
    )


def test_renders_exact_reviewed_protocols_and_paths() -> None:
    config = render_workload_config(_profile(), reality_keys=_keys())

    assert [inbound["tag"] for inbound in config["inbounds"]] == [
        "meridian-exit-a-reality",
        "meridian-exit-a-xhttp",
        "meridian-exit-a-wss",
        "meridian-exit-a-hysteria2",
    ]
    reality = config["inbounds"][0]
    assert reality["streamSettings"]["realitySettings"] == {
        "dest": "www.microsoft.com:443",
        "serverNames": ["www.microsoft.com", "relay.example.com"],
        "privateKey": "private-a",
        "shortIds": ["0123456789abcdef"],
        "fingerprint": "chrome",
        "minClientVer": "1.8.0",
    }
    # Left unset, Xray 26.7.11+ requires client 26.3.27 and rejects Mihomo (1.8.2) and sing-box.
    floor = reality["streamSettings"]["realitySettings"]["minClientVer"]
    assert tuple(map(int, floor.split("."))) <= (1, 8, 2)
    assert config["inbounds"][1]["streamSettings"]["xhttpSettings"]["path"] == "/xhttp-a"
    assert config["inbounds"][2]["streamSettings"]["wsSettings"]["path"] == "/ws-a"
    hysteria_tls = config["inbounds"][3]["streamSettings"]["tlsSettings"]
    assert hysteria_tls["alpn"] == ["h3"]
    # Must match where the certificate resource issues the Hysteria2 hostname.
    cert_dir = certificate_directory("vpn-a.example.com")
    assert hysteria_tls["certificates"] == [
        {"certificateFile": f"{cert_dir}/fullchain.pem", "keyFile": f"{cert_dir}/key.pem"}
    ]
    assert [outbound["tag"] for outbound in config["outbounds"]] == ["direct", "block"]


def test_hysteria2_hides_quic_behind_a_stable_salamander_password() -> None:
    from meridian.xray_workload import salamander_password

    config = render_workload_config(_profile(), reality_keys=_keys())
    mask = config["inbounds"][3]["streamSettings"]["finalmask"]

    assert mask == {"udp": [{"type": "salamander", "settings": {"password": salamander_password(_keys())}}]}
    password = mask["udp"][0]["settings"]["password"]
    # Same keys, same password on every render: observation must never see drift.
    assert render_workload_config(_profile(), reality_keys=_keys()) == config
    assert len(password) == 32 and "private-a" not in password
    rotated = RealityKeyBinding(public_key="public-b", private_key="private-b", short_id="0123456789abcdef")
    assert salamander_password(rotated) != password


def test_geo_block_refuses_russian_destinations_only_when_reviewed() -> None:
    plain = render_workload_config(_profile(), reality_keys=_keys())
    blocked = render_workload_config(_profile().model_copy(update={"geo_block": True}), reality_keys=_keys())

    geo_rules = [
        {"type": "field", "domain": ["geosite:category-ru"], "outboundTag": "block"},
        {"type": "field", "ip": ["geoip:ru"], "outboundTag": "block"},
    ]
    assert not any(rule in plain["routing"]["rules"] for rule in geo_rules)
    assert all(rule in blocked["routing"]["rules"] for rule in geo_rules)


def test_block_bittorrent_emits_protocol_rule_ahead_of_overrides_only_when_reviewed() -> None:
    override = WorkloadRouteSpec(
        route_id="override-direct",
        priority=10,
        match="domain",
        match_values=["example.com"],
        target_type="outbound",
        target_tag="direct",
    )
    plain = render_workload_config(_profile().model_copy(update={"routing_rules": [override]}), reality_keys=_keys())
    blocked = render_workload_config(
        _profile().model_copy(update={"block_bittorrent": True, "routing_rules": [override]}),
        reality_keys=_keys(),
    )

    bt_rule = {"type": "field", "protocol": ["bittorrent"], "outboundTag": "block"}
    assert bt_rule not in plain["routing"]["rules"]
    assert blocked["routing"]["rules"][0] == {"type": "field", "ip": ["geoip:private"], "outboundTag": "block"}
    assert blocked["routing"]["rules"][1] == bt_rule
    assert blocked["routing"]["rules"][2] == {
        "type": "field",
        "ruleTag": "override-direct",
        "domain": ["domain:example.com"],
        "outboundTag": "direct",
    }


def test_every_inbound_sniffs_route_only_so_torrent_blocker_can_see_bittorrent() -> None:
    config = render_workload_config(_profile(), reality_keys=_keys())

    assert config["inbounds"]
    for inbound in config["inbounds"]:
        assert inbound["sniffing"] == {"enabled": True, "destOverride": ["http", "tls", "quic"], "routeOnly": True}


def test_access_logging_is_disabled() -> None:
    config = render_workload_config(_profile(), reality_keys=_keys())

    assert config["log"] == {"loglevel": "warning", "access": "none"}


@pytest.mark.parametrize("warp", [False, True], ids=["direct", "warp"])
def test_every_lookup_goes_to_ip_addressed_doh_and_never_the_host_resolver(warp: bool) -> None:
    dns = render_workload_config(_profile(warp=warp), reality_keys=_keys())["dns"]

    hosts = []
    for server in dns["servers"]:
        url = urlsplit(server["address"])
        # "+local" dials from the host, so a lookup never rides the routes it resolves for;
        # a hostname would need a plain bootstrap lookup, and "localhost" is the host resolver.
        assert url.scheme == "https+local", server
        hosts.append(ipaddress.ip_address(url.hostname or ""))
    # Fallbacks exist on both families, so a single-stack exit always has one to ask.
    assert {host.version for host in hosts} == {4, 6}
    assert len({resolver.operator for resolver in EXIT_DOH_RESOLVERS}) >= 2
    # Only the families this host can route: an IPv4-only exit never waits on AAAA answers.
    assert dns["queryStrategy"] == "UseSystem"
    assert dns.get("disableFallback") is not True
    # Asked at once: a resolver that silently drops packets never delays a lookup another answers.
    assert dns["enableParallelQuery"] is True


@pytest.mark.parametrize("warp", [False, True], ids=["direct", "warp"])
def test_direct_egress_resolves_through_doh_and_refuses_unresolved_names(warp: bool) -> None:
    outbounds = render_workload_config(_profile(warp=warp), reality_keys=_keys())["outbounds"]
    direct = next(outbound for outbound in outbounds if outbound["tag"] == "direct")

    # AsIs and every UseIP* strategy hand a name the DNS module could not answer to the
    # host's plain resolver; ForceIP* fails the connection instead. IPv4 first keeps an
    # IPv4-only exit from dialing an AAAA answer.
    assert direct["settings"] == {"domainStrategy": "ForceIPv4v6"}
    assert "sendThrough" not in direct


@pytest.mark.parametrize(
    ("egress_address", "expected_strategy"),
    [
        ("198.51.100.20", "ForceIPv4"),
        ("2001:db8::2", "ForceIPv6"),
    ],
)
def test_egress_address_sets_send_through_and_locks_domain_strategy_family(
    egress_address: str, expected_strategy: str
) -> None:
    profile = _profile().model_copy(update={"egress_address": egress_address})
    outbounds = render_workload_config(profile, reality_keys=_keys())["outbounds"]
    direct = next(outbound for outbound in outbounds if outbound["tag"] == "direct")

    assert direct["sendThrough"] == egress_address
    assert direct["settings"] == {"domainStrategy": expected_strategy}


def test_egress_address_config_passes_real_xray_validation(xray_binary: Path, tmp_path: Path) -> None:
    import base64

    real_keys = RealityKeyBinding(
        public_key=base64.urlsafe_b64encode(b"\x22" * 32).rstrip(b"=").decode(),
        private_key=base64.urlsafe_b64encode(b"\x11" * 32).rstrip(b"=").decode(),
        short_id="0123456789abcdef",
    )
    for egress in ("198.51.100.20", "2001:db8::2"):
        config = render_workload_config(
            _profile().model_copy(update={"egress_address": egress}),
            reality_keys=real_keys,
        )
        # Drop Hysteria2 TLS file references so `xray run -test` validates without cert files on disk.
        config["inbounds"] = [inbound for inbound in config["inbounds"] if inbound["protocol"] != "hysteria"]
        cfg_path = tmp_path / f"egress-{egress.replace(':', '-')}.json"
        cfg_path.write_text(json.dumps(config), encoding="utf-8")
        result = subprocess.run(
            [str(xray_binary), "run", "-test", "-c", str(cfg_path)],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
        assert result.returncode == 0, result.stdout + result.stderr


def test_warp_is_preferred_without_removing_direct_or_block() -> None:
    config = render_workload_config(_profile(warp=True), reality_keys=_keys())
    assert [outbound["tag"] for outbound in config["outbounds"]] == [
        "warp",
        "direct",
        "block",
    ]
    assert config["outbounds"][0]["protocol"] == "socks"


def test_gateway_renders_ordered_service_routes_and_fail_closed_balancer() -> None:
    profile = ConfigProfilePayload(
        workload_id="gateway-a",
        workload_kind="routing_gateway",
        name="Meridian v4 gateway-a",
        inbound_refs=["inbound:gateway-a:entry"],
        inbounds=[
            InboundPayload(
                workload_ref="gateway-a",
                protocol="reality",
                tag="meridian-gateway-a-reality",
                listen_port=11443,
                public_port=443,
                reality_sni="www.microsoft.com",
                reality_server_names=["www.microsoft.com"],
            )
        ],
        service_outbounds=[
            ServiceOutboundSpec(
                edge_id="gateway-a:exit-a",
                tag=_EDGE_A_TAG,
                service_user_ref="service-user:gateway-a:exit-a",
                target_workload_ref="exit-a",
                target_server_ref="srv-exit-a",
                target_inbound_ref="inbound:exit-a:bridge:gateway-a",
                target_port=41001,
                target_sni="www.microsoft.com",
            ),
            ServiceOutboundSpec(
                edge_id="gateway-a:exit-b",
                tag=_EDGE_B_TAG,
                service_user_ref="service-user:gateway-a:exit-b",
                target_workload_ref="exit-b",
                target_server_ref="srv-exit-b",
                target_inbound_ref="inbound:exit-b:bridge:gateway-a",
                target_port=41002,
                target_sni="www.cloudflare.com",
            ),
        ],
        egress_balancers=[
            EgressBalancerSpec(
                pool_id="primary",
                tag="meridian-pool-gateway-a-primary",
                outbound_tags=[_EDGE_A_TAG, _EDGE_B_TAG],
                strategy="least_ping",
                probe_url="https://www.apple.com/library/test/success.html",
            )
        ],
        routing_rules=[
            WorkloadRouteSpec(
                route_id="regional",
                priority=10,
                match="country",
                match_values=["DE"],
                target_type="outbound",
                target_tag=_EDGE_A_TAG,
            ),
            WorkloadRouteSpec(
                route_id="default",
                priority=11,
                match="all",
                match_values=[],
                target_type="balancer",
                target_tag="meridian-pool-gateway-a-primary",
            ),
        ],
    )
    credentials = {
        "gateway-a:exit-a": ServiceRouteCredential(
            address="198.51.100.10",
            vless_uuid="11111111-1111-4111-8111-111111111111",
            public_key="public-a",
            short_id="aaaaaaaaaaaaaaaa",
        ),
        "gateway-a:exit-b": ServiceRouteCredential(
            address="198.51.100.20",
            vless_uuid="22222222-2222-4222-8222-222222222222",
            public_key="public-b",
            short_id="bbbbbbbbbbbbbbbb",
        ),
    }

    config = render_workload_config(
        profile,
        reality_keys=_keys(),
        service_credentials=credentials,
    )

    assert [outbound["tag"] for outbound in config["outbounds"]] == [
        _EDGE_A_TAG,
        _EDGE_B_TAG,
        "direct",
        "block",
    ]
    assert config["outbounds"][0]["settings"]["vnext"][0]["users"][0]["flow"] == "xtls-rprx-vision"
    assert config["outbounds"][0]["streamSettings"]["realitySettings"]["publicKey"] == "public-a"
    assert config["routing"]["rules"][1]["ip"] == ["geoip:de"]
    assert config["routing"]["rules"][1]["ruleTag"] == "regional"
    assert not any("domain" in rule and "geosite:category-de" in rule["domain"] for rule in config["routing"]["rules"])
    assert config["routing"]["rules"][-1] == {
        "type": "field",
        "ruleTag": "default",
        "balancerTag": "meridian-pool-gateway-a-primary",
        "network": "tcp,udp",
    }
    assert config["routing"]["balancers"][0]["fallbackTag"] == "block"
    assert config["observatory"]["subjectSelector"] == [
        _EDGE_A_TAG,
        _EDGE_B_TAG,
    ]
    assert config["observatory"]["probeUrl"] == ("https://www.apple.com/library/test/success.html")


def _gateway_config(routes: list[OrderedRouteIntent]) -> tuple[ConfigProfilePayload, dict[str, Any]]:
    intent = single_exit_intent(
        routing_gateways=[RoutingGatewayIntent(id="gateway-a", server_ref="srv-gateway", bridge_path_ref="reality-a")],
        routes=routes,
    )
    profile = next(
        resource.payload
        for resource in compile_panel_pass(intent).resources
        if resource.logical_id == "profile:gateway-a"
    )
    assert isinstance(profile, ConfigProfilePayload)
    (edge,) = profile.service_outbounds
    credential = ServiceRouteCredential(
        address="198.51.100.20",
        vless_uuid="11111111-1111-4111-8111-111111111111",
        public_key="public-a",
        short_id="aaaaaaaaaaaaaaaa",
    )
    return profile, render_workload_config(
        profile, reality_keys=_keys(), service_credentials={edge.edge_id: credential}
    )


def test_gateway_direct_rule_leaves_through_the_gateways_freedom_outbound() -> None:
    profile, config = _gateway_config(
        [
            OrderedRouteIntent(id="zones", priority=5, match="domain", match_values=["ru", "рф"], action="direct"),
            OrderedRouteIntent(id="sites", priority=6, match="geosite", match_values=["category-ru"], action="direct"),
            OrderedRouteIntent(id="domestic", priority=10, match="country", match_values=["RU"], action="direct"),
            OrderedRouteIntent(id="ads", priority=20, match="domain", match_values=["ads.example.com"], action="block"),
        ]
    )
    (edge,) = profile.service_outbounds

    outbounds = {outbound["tag"]: outbound for outbound in config["outbounds"]}
    assert outbounds["direct"] == {"tag": "direct", "protocol": "freedom"}
    dns = config["dns"]
    routed, fallback = dns["servers"][:-1], dns["servers"][-1]
    # DoH by IP over plain https rides the gateway's routes (the default rule below sends it to the exit),
    # so the in-country network never sees a lookup; the host resolver answers only after all of them fail.
    assert [urlsplit(server["address"]).scheme for server in routed] == ["https"] * len(routed)
    assert {ipaddress.ip_address(urlsplit(server["address"]).hostname or "").version for server in routed} == {4}
    assert len({urlsplit(server["address"]).hostname for server in routed}) >= 2
    assert fallback == "localhost"
    # Parallel queries would hand every name to the host resolver at the same time.
    assert dns.get("enableParallelQuery") is not True
    assert "8.8.8.8" not in dns["servers"]
    rules = [(rule.get("ruleTag"), rule.get("outboundTag")) for rule in config["routing"]["rules"]]
    assert rules == [
        (None, "block"),  # private ranges first, always
        ("zones", "direct"),
        ("sites", "direct"),
        ("domestic", "direct"),
        ("ads", "block"),
        ("default", edge.tag),
    ]
    assert config["routing"]["rules"][1]["domain"] == ["domain:ru", "domain:xn--p1ai"]
    assert config["routing"]["rules"][2]["domain"] == ["geosite:category-ru"]
    assert config["routing"]["rules"][3]["ip"] == ["geoip:ru"]
    # The default route matches every name first, so IPIfNonMatch would never reach the country rule.
    assert config["routing"]["domainStrategy"] == "IPOnDemand"


def test_a_gateway_without_ip_routes_never_resolves_names_to_route_them() -> None:
    _profile, config = _gateway_config(
        [OrderedRouteIntent(id="zones", priority=5, match="domain", match_values=["ru"], action="direct")]
    )

    assert config["routing"]["domainStrategy"] == "IPIfNonMatch"


def test_named_destinations_reach_a_gateways_ip_rules_in_real_xray(xray_binary: Path, tmp_path: Path) -> None:
    _profile, config = _gateway_config(
        [OrderedRouteIntent(id="domestic", priority=10, match="ip", match_values=["8.8.4.4/32"], action="direct")]
    )
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    access = tmp_path / "access.log"
    config["log"] = {"loglevel": "warning", "access": str(access)}
    # geoip:private includes the documentation ranges, so this name must meet the private block.
    config["dns"]["hosts"] = {"domestic.test": "8.8.4.4", "internal.test": "198.51.100.7"}
    config["inbounds"] = [{"tag": "in", "listen": "127.0.0.1", "port": port, "protocol": "socks"}]
    config["outbounds"] = [{"tag": outbound["tag"], "protocol": "blackhole"} for outbound in config["outbounds"]]
    config.pop("observatory", None)
    (tmp_path / "config.json").write_text(json.dumps(config), encoding="utf-8")
    process = subprocess.Popen(
        [str(xray_binary), "run", "-c", str(tmp_path / "config.json")], stdout=subprocess.DEVNULL
    )
    try:
        deadline = time.monotonic() + 10
        for name in (b"domestic.test", b"internal.test"):
            while True:
                try:
                    client = socket.create_connection(("127.0.0.1", port), timeout=1)
                    break
                except OSError:
                    assert time.monotonic() < deadline, "Xray never listened"
                    time.sleep(0.1)
            with client:
                client.sendall(b"\x05\x01\x00")
                client.recv(2)
                client.sendall(b"\x05\x01\x00\x03" + bytes([len(name)]) + name + b"\x00\x50")
                client.recv(10)
        while (access.read_text(encoding="utf-8") if access.exists() else "").count("accepted") < 2:
            assert time.monotonic() < deadline, "Xray never logged both requests"
            time.sleep(0.1)
    finally:
        process.terminate()
        process.wait(timeout=10)

    routes = dict(re.findall(r"accepted tcp:(\S+):80 \[in -> (\S+)\]", access.read_text(encoding="utf-8")))
    assert routes == {"domestic.test": "direct", "internal.test": "block"}


def test_block_bittorrent_rejects_bittorrent_handshake_and_passes_http_in_real_xray(
    xray_binary: Path, tmp_path: Path
) -> None:
    config = render_workload_config(
        _profile().model_copy(update={"block_bittorrent": True}),
        reality_keys=_keys(),
    )
    sniffing = config["inbounds"][0]["sniffing"]
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    access = tmp_path / "access.log"
    config["log"] = {"loglevel": "warning", "access": str(access)}
    # Keep DNS resolution local so the test never needs internet access in CI.
    config["dns"]["hosts"] = {"example.com": "1.1.1.1"}
    config["inbounds"] = [{"tag": "in", "listen": "127.0.0.1", "port": port, "protocol": "socks", "sniffing": sniffing}]
    # Replace outbounds with blackholes so no external traffic leaves while access.log records the chosen tag.
    config["outbounds"] = [{"tag": outbound["tag"], "protocol": "blackhole"} for outbound in config["outbounds"]]
    (tmp_path / "config.json").write_text(json.dumps(config), encoding="utf-8")
    route_pattern = re.compile(r"accepted tcp:(\S+) \[in (?:->|>>) (\S+)\]")
    process = subprocess.Popen(
        [str(xray_binary), "run", "-c", str(tmp_path / "config.json")], stdout=subprocess.DEVNULL
    )
    try:
        deadline = time.monotonic() + 10
        bt_handshake = b"\x13BitTorrent protocol" + b"\x00" * 8 + b"\xaa" * 20 + b"-TR4000-0123456789ab"
        http_request = b"GET / HTTP/1.1\r\nHost: example.com\r\n\r\n"
        # Two distinct non-private destinations: one carries a BitTorrent handshake, one carries HTTP.
        cases = [(b"\x08\x08\x08\x08", 6881, bt_handshake), (b"\x01\x01\x01\x01", 80, http_request)]
        for dst_ip, dst_port, payload in cases:
            while True:
                try:
                    client = socket.create_connection(("127.0.0.1", port), timeout=1)
                    break
                except OSError:
                    assert time.monotonic() < deadline, "Xray never listened"
                    time.sleep(0.1)
            with client:
                client.sendall(b"\x05\x01\x00")
                assert client.recv(2) == b"\x05\x00"
                client.sendall(b"\x05\x01\x00\x01" + dst_ip + dst_port.to_bytes(2, "big"))
                assert client.recv(10)[:2] == b"\x05\x00"
                client.sendall(payload)
                time.sleep(0.15)
        while len(route_pattern.findall(access.read_text(encoding="utf-8") if access.exists() else "")) < 2:
            assert time.monotonic() < deadline, "Xray never logged both requests"
            time.sleep(0.1)
    finally:
        process.terminate()
        process.wait(timeout=10)

    log_text = access.read_text(encoding="utf-8")
    routes = dict(route_pattern.findall(log_text))
    assert routes == {"8.8.8.8:6881": "block", "1.1.1.1:80": "direct"}, log_text


def test_gateway_refuses_to_guess_missing_service_credentials() -> None:
    profile = _profile().model_copy(
        update={
            "service_outbounds": [
                ServiceOutboundSpec(
                    edge_id="gateway-a:exit-a",
                    tag="edge-a",
                    service_user_ref="service-user:a",
                    target_workload_ref="exit-a",
                    target_server_ref="srv-exit-a",
                    target_inbound_ref="inbound:bridge",
                    target_port=41001,
                    target_sni="www.microsoft.com",
                )
            ]
        }
    )

    with pytest.raises(WorkloadConfigError, match="credentials do not match"):
        render_workload_config(profile, reality_keys=_keys())


def test_gateway_rejects_prefix_colliding_service_outbound_tags() -> None:
    first = ServiceOutboundSpec(
        edge_id="gateway-a:exit-a",
        tag="meridian-edge-exit-a",
        service_user_ref="service-user:gateway-a:exit-a",
        target_workload_ref="exit-a",
        target_server_ref="srv-exit-a",
        target_inbound_ref="inbound:exit-a:bridge:gateway-a",
        target_port=41001,
        target_sni="www.microsoft.com",
    )
    second = first.model_copy(
        update={
            "edge_id": "gateway-a:exit-a-backup",
            "tag": "meridian-edge-exit-a-backup",
            "service_user_ref": "service-user:gateway-a:exit-a-backup",
            "target_workload_ref": "exit-a-backup",
            "target_server_ref": "srv-exit-a-backup",
            "target_inbound_ref": "inbound:exit-a-backup:bridge:gateway-a",
            "target_port": 41002,
        }
    )
    profile = _profile().model_copy(
        update={
            "service_outbounds": [first, second],
            "egress_balancers": [
                EgressBalancerSpec(
                    pool_id="primary",
                    tag="meridian-pool-gateway-a-primary",
                    outbound_tags=[first.tag, second.tag],
                    strategy="least_ping",
                    probe_url="https://www.apple.com/library/test/success.html",
                )
            ],
        }
    )
    credential = ServiceRouteCredential(
        address="198.51.100.10",
        vless_uuid="11111111-1111-4111-8111-111111111111",
        public_key="public-a",
        short_id="aaaaaaaaaaaaaaaa",
    )

    with pytest.raises(WorkloadConfigError, match="prefix-free"):
        render_workload_config(
            profile,
            reality_keys=_keys(),
            service_credentials={first.edge_id: credential, second.edge_id: credential},
        )


@pytest.mark.parametrize(
    "keys",
    [
        None,
        RealityKeyBinding(public_key="public", private_key="", short_id="short"),
        RealityKeyBinding(public_key="", private_key="private", short_id="short"),
        RealityKeyBinding(public_key="public", private_key="private", short_id=""),
    ],
)
def test_reality_rendering_fails_closed_on_incomplete_keys(
    keys: RealityKeyBinding | None,
) -> None:
    with pytest.raises(WorkloadConfigError, match="incomplete"):
        render_workload_config(_profile(), reality_keys=keys)
