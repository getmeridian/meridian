"""Reviewed publication choices reach the real service without changing infrastructure."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from meridian.cluster import ClusterConfig, PanelConfig
from meridian.compiler import compile_topology
from meridian.compiler.models import ServiceSettingsPayload
from meridian.control.client import ControlClient
from meridian.control.models import ClientEndpoint, ServiceSettings, UserUpdate
from meridian.control.service import ControlService
from meridian.core.connection_choices import ConnectionChoices, ConnectionProfileChoices
from meridian.core.subscription_preview import SubscriptionPreviewRequest
from meridian.reconciler.meridian_drivers import MeridianDriverContext, ServiceSettingsDriver
from meridian.reconciler.resources import build_resource_actions, observation_converges
from meridian.setup.default_paths import default_exit_paths
from meridian.xray_client import parse_xray_subscription, proxy_outbounds
from tests.support.control_service import ADMIN_TOKEN, FLEET_ID, serve_control
from tests.support.topology import single_exit_intent

REALITY = "inbound:exit-a:reality"
XHTTP = "inbound:exit-a:xhttp"
OTHER = "inbound:other:xhttp"


@pytest.fixture
def service(tmp_path: Path):
    control = ControlService(tmp_path / "control.db", fleet_id=FLEET_ID, version="4.0.5")
    endpoints = [
        ClientEndpoint(
            remark="Reality · Chrome",
            protocol="reality",
            address="198.51.100.1",
            port=443,
            position=0,
            inbound_ref=REALITY,
            fingerprint="chrome",
            reality_sni="www.example.com",
            reality_public_key="test-key",
            reality_short_id="12345678",
        ),
        ClientEndpoint(
            remark="XHTTP · Chrome",
            protocol="xhttp",
            address="198.51.100.1",
            port=443,
            position=1,
            inbound_ref=XHTTP,
            fingerprint="chrome",
            path="test-path",
            tls_sni="vpn.example.org",
        ),
        ClientEndpoint(
            remark="XHTTP · Firefox",
            protocol="xhttp",
            address="198.51.100.1",
            port=443,
            position=2,
            inbound_ref=XHTTP,
            fingerprint="firefox",
            fingerprint_copy=True,
            path="test-path",
            tls_sni="vpn.example.org",
        ),
        ClientEndpoint(
            remark="Other · XHTTP · Chrome",
            protocol="xhttp",
            address="198.51.100.2",
            port=443,
            position=3,
            inbound_ref=OTHER,
            fingerprint="chrome",
            path="test-path",
            tls_sni="other.example.org",
        ),
    ]
    for index, endpoint in enumerate(endpoints):
        control.put_endpoint(f"e{index}", endpoint)
    yield control
    control.close()


def test_defaults_and_multi_profile_choices_are_deterministic() -> None:
    choices = ConnectionChoices(
        default=ConnectionProfileChoices(protocols=["xhttp", "reality"], fingerprint="chrome"),
        profiles={
            "foreign": ConnectionProfileChoices(protocols=["xhttp"], fingerprint="edge"),
            "extra": ConnectionProfileChoices(protocols=["wss", "xhttp"], fingerprint="edge"),
            "conflict": ConnectionProfileChoices(fingerprint="safari"),
        },
    )
    assert choices.resolve(["default"]).fingerprint == "chrome"
    resolved = choices.resolve(["default", "foreign", "extra"])
    assert resolved == choices.resolve(["extra", "foreign", "default"])
    assert resolved.protocols == {"xhttp"}
    assert resolved.fingerprint == "edge"
    assert choices.resolve(["foreign", "conflict"]).conflicting_fingerprints
    assert ConnectionChoices().resolve([]).fingerprint is None
    with pytest.raises(ValueError):
        ConnectionProfileChoices(protocols=["reality", "reality"])
    with pytest.raises(ValueError):
        ConnectionProfileChoices(fingerprint="opera")
    with pytest.raises(ValueError):
        ConnectionChoices(profiles={"default": ConnectionProfileChoices()})


def test_fleet_choice_only_changes_settings_resource_and_reaches_service(tmp_path: Path) -> None:
    paths = default_exit_paths("exit-a", address="198.51.100.10", domain="example.com")
    before = compile_topology(single_exit_intent(paths=paths))
    choices = ConnectionChoices(default=ConnectionProfileChoices(protocols=["xhttp"], fingerprint="edge"))
    intent = single_exit_intent(paths=paths, delivery={"connection_choices": choices})
    after = compile_topology(intent)
    old_resources = {r.logical_id: r.to_data() for r in before.resources if r.logical_id != "settings:service"}
    new_resources = {r.logical_id: r.to_data() for r in after.resources if r.logical_id != "settings:service"}
    assert old_resources == new_resources
    assert before.plan_hash != after.plan_hash
    settings = next(r.payload for r in after.resources if isinstance(r.payload, ServiceSettingsPayload))
    assert settings.connection_choices == choices
    action = next(a for a in build_resource_actions(after, 1) if a.resource.logical_id == "settings:service")
    context = MagicMock(spec=MeridianDriverContext)
    context.access_review_hash = None
    context.cluster = ClusterConfig(
        panel=PanelConfig(url="https://198.51.100.10/control", sub_path="connect"), topology_intent=intent
    )
    with serve_control(tmp_path) as url:
        context.client = lambda: ControlClient(url, ADMIN_TOKEN, report_mutations=False)
        driver = ServiceSettingsDriver(context)
        assert not observation_converges(action, driver.observe(action, None))
        driver.apply(action, None)
        assert observation_converges(action, driver.observe(action, None))
        with ControlClient(url, ADMIN_TOKEN, report_mutations=False) as client:
            assert client.settings().connection_choices == choices


def test_fleet_protocol_only_choices_preserve_existing_fingerprints(service: ControlService) -> None:
    user = service.put_user("alice")
    choices = ConnectionChoices(default=ConnectionProfileChoices(protocols=["xhttp"]))
    service.put_settings(ServiceSettings(profile_title="Test", connection_choices=choices))
    links = json.loads(service.subscription(user.sub_token, "info").body)["links"]
    assert len(links) == 3
    assert all("type=xhttp" in link for link in links)
    assert any("fp=firefox" in link for link in links)


def test_fleet_fingerprint_only_changes_primary_and_automatic(service: ControlService) -> None:
    user = service.put_user("alice")
    initial = service.get_endpoint("e1")
    service.put_settings(
        ServiceSettings(
            profile_title="Test",
            connection_choices=ConnectionChoices(default=ConnectionProfileChoices(fingerprint="edge")),
        )
    )
    links = json.loads(service.subscription(user.sub_token, "info").body)["links"]
    assert len(links) == 3 and all("fp=edge" in link for link in links)
    assert all("Chrome" not in link and "Firefox" not in link for link in links)
    config = parse_xray_subscription(service.subscription(user.sub_token, "json").body)
    outbounds = proxy_outbounds(config)
    assert len(outbounds) == 3
    for outbound in outbounds:
        stream = outbound["streamSettings"]
        security = stream["security"]
        assert stream[security + "Settings"]["fingerprint"] == "edge"
    assert service.get_endpoint("e1") == initial


def test_real_preview_page_access_and_authorization_match_choices(service: ControlService) -> None:
    choices = ConnectionChoices(
        profiles={
            "foreign": ConnectionProfileChoices(protocols=["xhttp"], fingerprint="edge"),
        }
    )
    service.put_settings(
        ServiceSettings(
            profile_title="Test",
            public_url="https://198.51.100.1/connect",
            access_profiles={"foreign": [REALITY, XHTTP], "other": [OTHER]},
            connection_choices=choices,
        )
    )
    ordinary = service.put_user("ordinary")
    before = service.subscription(ordinary.sub_token, "info")
    user = service.put_user("alice")
    service.update_user("alice", UserUpdate(profiles=["foreign"]))
    info = json.loads(service.subscription(user.sub_token, "info").body)
    assert len(info["links"]) == 1
    assert "fp=edge" in info["links"][0] and "type=xhttp" in info["links"][0]
    assert "198.51.100.2" not in info["links"][0]
    preview = service.preview_subscription(SubscriptionPreviewRequest(username="alice", suffix="info"))
    assert [entry.id for entry in preview.included] == ["e1"]
    assert preview.included[0].remark == "XHTTP · Edge"
    assert {entry.id: entry.reason for entry in preview.omitted} == {
        "e0": "connection_choice",
        "e2": "connection_choice",
        "e3": "access_profile",
    }
    access = service.access.person("alice")
    assert [entry.id for entry in access.connections] == ["e1"]
    assert access.connections[0].remark == "XHTTP · Edge"
    page = service.pages.render(user.sub_token, "config.json")
    assert page.status == 200 and "198.51.100.2" not in page.body
    config = parse_xray_subscription(service.subscription(user.sub_token, "json").body)
    assert len(proxy_outbounds(config)) == 1
    assert service.subscription(ordinary.sub_token, "info") == before
    # Another membership grants its paths, but does not restore excluded protocols.
    service.update_user("alice", UserUpdate(profiles=["other", "foreign"]))
    info = json.loads(service.subscription(user.sub_token, "info").body)
    assert len(info["links"]) == 2 and all("fp=edge" in link for link in info["links"])


def test_clearing_choices_restores_original_documents(service: ControlService) -> None:
    user = service.put_user("alice")
    suffixes = ("", "info", "json", "mihomo", "stash", "singbox")
    previous = {suffix: service.subscription(user.sub_token, suffix).body for suffix in suffixes}
    service.put_settings(
        ServiceSettings(
            profile_title="Meridian",
            connection_choices=ConnectionChoices(
                default=ConnectionProfileChoices(protocols=["xhttp"], fingerprint="edge")
            ),
        )
    )
    assert service.settings().connection_choices
    service.put_settings(ServiceSettings(profile_title="Meridian"))
    assert not service.settings().connection_choices
    assert {suffix: service.subscription(user.sub_token, suffix).body for suffix in suffixes} == previous
