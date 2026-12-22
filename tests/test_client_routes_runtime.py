"""Real Xray sniffing over loopback; opt in with MERIDIAN_TEST_XRAY=/path/to/xray.

CI supplies the checksum-verified pinned runtime. No downloads happen in these
tests, and both DIRECT and the stand-in VPN outbound terminate on loopback.
"""

from __future__ import annotations

import copy
import json
import os
import select
import socket
import struct
import subprocess
import time
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path

import pytest

from meridian.compiler.delivery import xray_json_template
from meridian.control.formats.xray_json import xray_json_document
from meridian.core.delivery_policies import DeliveryPolicySettings, ResolvedDeliveryPolicy, resolve_delivery_policy
from tests.test_control_subscription_corpus import FLEETS, UUID
from tests.test_delivery_policies import delivery_data

_HANDSHAKE = b"\x13BitTorrent protocol" + bytes(8) + bytes(range(20)) + b"-MR0001-123456789012"
_DHT_PING = b"d1:ad2:id20:abcdefghij0123456789e1:q4:ping1:t2:aa1:y1:qe"


def _bound_socket(kind: socket.SocketKind) -> socket.socket:
    sock = socket.socket(socket.AF_INET, kind)
    sock.bind(("127.0.0.1", 0))
    sock.settimeout(3)
    if kind == socket.SOCK_STREAM:
        sock.listen()
    return sock


def _read_exact(sock: socket.socket, size: int) -> bytes:
    data = b""
    while len(data) < size:
        chunk = sock.recv(size - len(data))
        assert chunk, f"connection closed after {len(data)}/{size} bytes"
        data += chunk
    return data


def _socks_request(sock: socket.socket, command: int, address: bytes, port: int) -> tuple[str, int]:
    sock.sendall(b"\x05\x01\x00")
    assert _read_exact(sock, 2) == b"\x05\x00"
    sock.sendall(bytes([5, command, 0]) + address + struct.pack("!H", port))
    assert _read_exact(sock, 4) == b"\x05\x00\x00\x01"
    return socket.inet_ntoa(_read_exact(sock, 4)), struct.unpack("!H", _read_exact(sock, 2))[0]


@contextmanager
def _running_xray(
    binary: Path,
    tmp_path: Path,
    kind: socket.SocketKind,
    *,
    policy: ResolvedDeliveryPolicy | None = None,
    individual: bool = False,
) -> Iterator[tuple[dict, list, Path]]:
    with ExitStack() as stack:
        peers = [stack.enter_context(_bound_socket(kind)) for _ in range(2)]
        if individual:
            # Exercise the delivered routing unchanged. Never start an external probe.
            config = xray_json_document(FLEETS["fleet"].endpoints[:1], UUID, delivery_policy=policy)[1]
            assert "burstObservatory" not in config and "observatory" not in config
            assert "balancers" not in config["routing"]
            proxy_tag = config["outbounds"][0]["tag"]
        else:
            config = (
                xray_json_document(FLEETS["fleet"].endpoints[:1], UUID, delivery_policy=policy)[0]
                if policy is not None
                else copy.deepcopy(xray_json_template())
            )
            config.pop("remnawave", None)
            config.pop("burstObservatory")
            # Keep Automatic rules but disable external health checks for the local stand-in.
            config["routing"]["balancers"][0]["strategy"] = {"type": "random"}
            config["routing"]["balancers"][0].pop("fallbackTag")
            proxy_tag = "MERIDIAN_PROXY_TEST"
        config["outbounds"] = [outbound for outbound in config["outbounds"] if outbound["tag"] in ("DIRECT", "BLOCK")]
        config["outbounds"][0]["settings"] = {"redirect": f"127.0.0.1:{peers[0].getsockname()[1]}"}
        config["outbounds"].append(
            {
                "tag": proxy_tag,
                "protocol": "freedom",
                "settings": {"redirect": f"127.0.0.1:{peers[1].getsockname()[1]}"},
            }
        )
        ports = {}
        # Reserve distinct ephemeral ports until both have been assigned.
        with _bound_socket(socket.SOCK_STREAM) as socks, _bound_socket(socket.SOCK_STREAM) as http:
            for inbound, reserved in zip(config["inbounds"], (socks, http), strict=True):
                inbound["port"] = reserved.getsockname()[1]
                ports[inbound["tag"]] = inbound["port"]
        access = tmp_path / "access.log"
        config["log"] = {"loglevel": "debug", "access": str(access)}
        config_file = tmp_path / "xray.json"
        config_file.write_text(json.dumps(config), encoding="utf-8")
        env = {**os.environ, "XRAY_LOCATION_ASSET": str(binary.parent)}
        validation = subprocess.run(
            [str(binary), "run", "-test", "-c", str(config_file)],
            env=env,
            capture_output=True,
            text=True,
            timeout=10,
        )
        assert validation.returncode == 0, validation.stdout + validation.stderr
        log = stack.enter_context((tmp_path / "xray.log").open("w+", encoding="utf-8"))
        process = subprocess.Popen(
            [str(binary), "run", "-c", str(config_file)], env=env, stdout=log, stderr=subprocess.STDOUT
        )
        try:
            deadline = time.monotonic() + 5
            while True:
                assert process.poll() is None, (tmp_path / "xray.log").read_text()
                try:
                    with socket.create_connection(("127.0.0.1", ports["SOCKS"]), timeout=0.1):
                        break
                except OSError:
                    assert time.monotonic() < deadline, "Xray did not open SOCKS listener"
                    time.sleep(0.02)
            yield ports, peers, access
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


@pytest.mark.parametrize(
    "inbound,payload,expected",
    [
        ("SOCKS", _HANDSHAKE, 0),
        ("HTTP", _HANDSHAKE, 0),
        ("SOCKS", b"ordinary non-BitTorrent TCP payload", 1),
        ("HTTP", b"ordinary non-BitTorrent TCP payload", 1),
    ],
    ids=["socks-bittorrent", "http-bittorrent", "socks-other-vpn", "http-other-vpn"],
)
@pytest.mark.parametrize("preset", ["ru-split", "full"])
def test_public_peer_and_ordinary_tcp_follow_preset(xray_binary, tmp_path, inbound, payload, expected, preset):
    policy = resolve_delivery_policy(DeliveryPolicySettings(client_routing=preset))
    if preset == "full":
        expected = 1
    with _running_xray(xray_binary, tmp_path, socket.SOCK_STREAM, policy=policy) as (ports, peers, _):
        with socket.create_connection(("127.0.0.1", ports[inbound]), timeout=3) as client:
            # A domain avoids the private-IP bypass. The final rule matches
            # before IPIfNonMatch DNS lookup; freedom redirects to loopback.
            if inbound == "SOCKS":
                _socks_request(client, 1, b"\x03\x10peer.example.org", 6881)
            else:
                client.sendall(b"CONNECT peer.example.org:6881 HTTP/1.1\r\nHost: peer.example.org:6881\r\n\r\n")
                response = b""
                while not response.endswith(b"\r\n\r\n"):
                    response += _read_exact(client, 1)
                assert b" 200 " in response
            client.sendall(payload)
            ready, _, _ = select.select(peers, [], [], 3)
            assert ready == [peers[expected]], "payload used the wrong outbound or never arrived"
            with ready[0].accept()[0] as remote:
                remote.settimeout(3)
                assert _read_exact(remote, len(payload)) == payload
                remote.sendall(b"received")
            assert _read_exact(client, 8) == b"received"


@pytest.mark.parametrize("available", [True, False], ids=["reachable", "unreachable"])
def test_individual_tcp_443_uses_only_the_selected_proxy(xray_binary, tmp_path, available):
    with _running_xray(xray_binary, tmp_path, socket.SOCK_STREAM, individual=True) as (ports, peers, access):
        direct, proxy = peers
        if not available:
            proxy.close()
        with socket.create_connection(("127.0.0.1", ports["SOCKS"]), timeout=5) as client:
            _socks_request(client, 1, b"\x03\x10news.example.com", 443)
            payload = b"ordinary TCP payload"
            client.sendall(payload)
            if available:
                assert select.select(peers, [], [], 3)[0] == [proxy]
                with proxy.accept()[0] as remote:
                    remote.settimeout(3)
                    assert _read_exact(remote, len(payload)) == payload
            else:
                assert client.recv(1) == b""
                assert not select.select([direct], [], [], 0)[0]
        assert "[SOCKS -> MERIDIAN_PROXY]" in access.read_text()


@pytest.mark.parametrize("packet,port,blocked", [("dht", 6881, False), ("utp", 6881, False), ("dht", 443, True)])
def test_udp_limitations_and_existing_quic_block(xray_binary, tmp_path, packet, port, blocked):
    # BEP 29: ST_SYN/version 1, no extension, uint32 microsecond timestamp.
    payload = (
        struct.pack("!BBHIIIHH", 0x41, 0, 1, (time.time_ns() // 1000) & 0xFFFFFFFF, 0, 65536, 1, 0)
        if packet == "utp"
        else _DHT_PING
    )
    with _running_xray(xray_binary, tmp_path, socket.SOCK_DGRAM) as (ports, peers, access):
        with socket.create_connection(("127.0.0.1", ports["SOCKS"]), timeout=3) as control:
            relay = _socks_request(control, 3, b"\x01\x00\x00\x00\x00", 0)
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
                client.sendto(b"\x00\x00\x00\x03\x10peer.example.org" + struct.pack("!H", port) + payload, relay)
                ready, _, _ = select.select(peers, [], [], 1 if blocked else 3)
                if blocked:
                    assert not ready
                    assert "[SOCKS -> BLOCK]" in access.read_text(encoding="utf-8")
                else:
                    assert ready == [peers[1]], "pinned Xray UDP behavior changed; review the documented limit"
                    assert peers[1].recvfrom(4096)[0] == payload


def test_foreign_domains_never_reach_the_plain_dns_servers(xray_binary, tmp_path):
    """Plain DNS to 1.1.1.1/8.8.8.8 is redirected inside Russia, so the template's `dns` block must stay unused.

    IPIfNonMatch resolves only when no rule matched the domain; the final balancer rule
    matches everything first. Moving or narrowing it would start plain lookups.
    """
    with _running_xray(xray_binary, tmp_path, socket.SOCK_STREAM) as (ports, peers, _):
        with socket.create_connection(("127.0.0.1", ports["SOCKS"]), timeout=3) as client:
            _socks_request(client, 1, b"\x03\x10news.example.com", 443)
            client.sendall(b"ordinary non-BitTorrent TCP payload")
            ready, _, _ = select.select(peers, [], [], 3)
            assert ready == [peers[1]], "a foreign domain left outside the tunnel"
    log = (tmp_path / "xray.log").read_text(encoding="utf-8")
    assert "querying DNS for" not in log and "app/dns: UDP:" not in log


@pytest.mark.parametrize(
    "host,payload,expected",
    [
        ("blocked.example.org", b"ordinary payload", None),
        ("video.example.org", b"ordinary payload", 0),
        ("peer.example.org", b"ordinary payload", 1),
        ("127.0.0.1", b"ordinary payload", 0),
        ("peer.example.org", _HANDSHAKE, 1),
    ],
    ids=["blocked-name", "direct-name", "tunnel-fallthrough", "lan-ip", "bittorrent"],
)
def test_named_xray_dns_does_not_resolve_before_domain_rules_or_the_catchall(
    xray_binary: Path, tmp_path: Path, host: str, payload: bytes, expected: int | None
) -> None:
    with _bound_socket(socket.SOCK_DGRAM) as dns:
        data = delivery_data()
        data["delivery_policies"][0]["rules"][0]["match"]["values"] = ["blocked.example.org"]
        data["delivery_policies"][0]["dns"]["resolvers"] = [
            {"transport": "plain", "address": "127.0.0.1", "port": dns.getsockname()[1]}
        ]
        policy = resolve_delivery_policy(DeliveryPolicySettings.model_validate(data))
        with _running_xray(xray_binary, tmp_path, socket.SOCK_STREAM, policy=policy) as (ports, peers, access):
            with socket.create_connection(("127.0.0.1", ports["SOCKS"]), timeout=3) as client:
                address = (
                    b"\x01" + socket.inet_aton(host) if host == "127.0.0.1" else bytes([3, len(host)]) + host.encode()
                )
                _socks_request(client, 1, address, 6881)
                client.sendall(payload)
                ready, _, _ = select.select(peers, [], [], 1 if expected is None else 3)
                assert "querying DNS for" not in (tmp_path / "xray.log").read_text(), "routing resolved the hostname"
                assert not select.select([dns], [], [], 0)[0], "routing queried DNS before choosing an outbound"
                if expected is None:
                    assert not ready and "[SOCKS -> BLOCK]" in access.read_text()
                else:
                    assert ready == [peers[expected]], "the named policy chose the wrong outbound"
                    with ready[0].accept()[0] as remote:
                        remote.settimeout(3)
                        assert _read_exact(remote, len(payload)) == payload
        log = (tmp_path / "xray.log").read_text()
        assert "querying DNS for" not in log
