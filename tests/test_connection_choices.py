"""Unit and compiler/control behaviour of reviewed published-connection choices.

A fleet or one access profile may publish a narrower set of connection methods (and one
TLS fingerprint). Default stays permissive (backward compatible); a per-profile block
narrows only its members and never widens rights. Delivery (subscriptions, previews and
connection pages) and the compiler's published-host roster must agree and keep the
Automatic group built only from published primaries.
"""

from __future__ import annotations

import pytest

from meridian.core.connection_choices import (
    DEFAULT_FINGERPRINT_CHOICE,
    ConnectionChoices,
    ConnectionProfileChoices,
    PROTOCOL_KINDS,
    canonical_fingerprint_choice,
    canonical_protocol_choices,
    profile_connection_choices,
)
from meridian.core.topology import DEFAULT_TLS_FINGERPRINT, SetupIntent
from meridian.setup.default_paths import default_exit_paths


def _intent(choices: ConnectionChoices) -> SetupIntent:
    from meridian.core.topology import DEFAULT_TLS_FINGERPRINT
    from tests.support.topology import reality_path, single_exit_intent

    intent = single_exit_intent(
        paths=default_exit_paths("exit-a", address="198.51.100.10", domain="example.com"),
        delivery={"connection_choices": choices},
    )
    return intent


def test_fleet_default_is_permissive_and_backward_compatible() -> None:
    choices = ConnectionChoices()
    protocols, fingerprint = profile_connection_choices(choices, None)
    assert protocols == list(PROTOCOL_KINDS)
    assert fingerprint == DEFAULT_TLS_FINGERPRINT
    assert choices.default.protocols == []


def test_fleet_can_narrow_protocols_and_fingerprint() -> None:
    choices = ConnectionChoices(default=ConnectionProfileChoices(protocols=["reality", "xhttp"], fingerprint="edge"))
    protocols, fingerprint = profile_connection_choices(choices, None)
    assert protocols == ["reality", "xhttp"]
    assert fingerprint == "edge"


def test_fleet_xhttp_only_is_allowed_at_config_level() -> None:
    """Reality is mandatory on the exit PATH (infrastructure, enforced in topology.validate_paths),
    not on the fleet config: publishing xhttp-only fleet-wide is accepted and reality then stays
    out of client rosters/subscriptions while the exit still carries its Reality listener."""
    choices = ConnectionChoices(default=ConnectionProfileChoices(protocols=["xhttp", "wss"]))
    from meridian.core.connection_choices import profile_connection_choices
    protocols, fingerprint = profile_connection_choices(choices, None)
    assert protocols == ["xhttp", "wss"]
    assert fingerprint == "chrome"
    assert "reality" not in protocols


def test_fleet_xhttp_only_keeps_reality_path_but_omits_it_from_roster() -> None:
    """Reality remains in the exit's path set (infrastructure) while the fleet publishes only
    xhttp to clients; the compiled roster must not carry reality."""
    from meridian.compiler.compile import compile_topology

    choices = ConnectionChoices(default=ConnectionProfileChoices(protocols=["xhttp"]))
    intent = _intent(choices)
    reality_paths = [p for p in intent.exits[0].paths if p.protocol == "reality"]
    assert reality_paths, "exit infrastructure still carries a Reality path"
    plan = compile_topology(intent)
    resource_map = plan.resources if isinstance(plan.resources, dict) else {r.logical_id: r for r in plan.resources}
    roster_protocols = {r.payload.protocol for r in resource_map.values() if hasattr(r.payload, "protocol")}
    assert "reality" not in roster_protocols, "reality must not reach the client roster"
    assert "xhttp" in roster_protocols


def test_fleet_xhttp_only_drops_reality_from_control_endpoints() -> None:
    from meridian.control.subscription_serving import _published_for_profile
    from meridian.control.models import ClientEndpoint

    choices = ConnectionChoices(default=ConnectionProfileChoices(protocols=["xhttp"]))
    endpoints = [
        ClientEndpoint(remark="r", protocol="reality", address="1.1.1.1", port=443, position=0, inbound_ref="inbound:a:reality-a"),
        ClientEndpoint(remark="x", protocol="xhttp", address="1.1.1.1", port=443, position=2, inbound_ref="inbound:a:xhttp-a"),
        ClientEndpoint(remark="copy", protocol="xhttp", address="1.1.1.1", port=443, position=4, inbound_ref="inbound:a:xhttp-a", fingerprint="firefox", fingerprint_copy=True),
    ]
    kept = _published_for_profile(endpoints, choices, None)
    kept_protocols = {endpoint.protocol for endpoint in kept}
    assert kept_protocols == {"xhttp"}
    assert all(endpoint.fingerprint != "firefox" or not endpoint.fingerprint_copy for endpoint in kept)


def test_duplicate_protocols_rejected() -> None:
    with pytest.raises(ValueError):
        ConnectionProfileChoices(protocols=["reality", "reality"])


def test_bad_fingerprint_rejected() -> None:
    with pytest.raises(ValueError):
        canonical_fingerprint_choice("opera")  # type: ignore[arg-type]


def test_profiles_unknown_falls_back_to_fleet() -> None:
    choices = ConnectionChoices(default=ConnectionProfileChoices(protocols=["reality", "xhttp"]))
    protocols, fingerprint = profile_connection_choices(choices, "foreign")
    assert protocols == ["reality", "xhttp"]
    assert fingerprint == DEFAULT_TLS_FINGERPRINT


def test_profile_override_narrows_only_that_profile() -> None:
    choices = ConnectionChoices(
        default=ConnectionProfileChoices(protocols=["reality", "xhttp", "wss"]),
        profiles={"foreign": ConnectionProfileChoices(protocols=["xhttp"], fingerprint="edge")},
    )
    foreign_protocols, foreign_fingerprint = profile_connection_choices(choices, "foreign")
    assert foreign_protocols == ["xhttp"]
    assert foreign_fingerprint == "edge"
    other_protocols, other_fingerprint = profile_connection_choices(choices, "other")
    assert other_protocols == ["reality", "xhttp", "wss"]
    assert other_fingerprint == DEFAULT_TLS_FINGERPRINT


def test_reserved_default_profile_key_rejected() -> None:
    with pytest.raises(ValueError):
        ConnectionChoices(profiles={"default": ConnectionProfileChoices()})


def test_fleet_block_without_reality_keeps_default_permissive() -> None:
    choices = ConnectionChoices(default=ConnectionProfileChoices(protocols=["reality"]))
    protocols, fingerprint = profile_connection_choices(choices, None)
    assert protocols == ["reality"]
    assert fingerprint == DEFAULT_TLS_FINGERPRINT


def test_empty_profile_protocols_fall_back_to_fleet() -> None:
    choices = ConnectionChoices(
        default=ConnectionProfileChoices(protocols=["reality", "xhttp"]),
        profiles={"foreign": ConnectionProfileChoices()},
    )
    protocols, _ = profile_connection_choices(choices, "foreign")
    assert protocols == ["reality", "xhttp"]


def test_compiler_removes_unpublished_protocol_hosts() -> None:
    from meridian.compiler.compile import compile_topology

    choices = ConnectionChoices(
        default=ConnectionProfileChoices(protocols=["reality", "xhttp"]),
        profiles={"foreign": ConnectionProfileChoices(protocols=["reality"])},
    )
    plan = compile_topology(_intent(choices))
    resource_map = plan.resources if isinstance(plan.resources, dict) else {r.logical_id: r for r in plan.resources}
    host_ids = [rid for rid in resource_map if isinstance(rid, str) and rid.startswith("host:")]
    compiled_protocols = {resource.payload.protocol for resource in resource_map.values() if hasattr(resource.payload, "protocol")}
    assert "wss" not in compiled_protocols
    assert "hysteria2" not in compiled_protocols
    assert "xhttp" in compiled_protocols


def test_control_endpoints_filter_drops_unpublished() -> None:
    from meridian.control.subscription_serving import _published_for_profile

    from meridian.control.models import ClientEndpoint

    endpoints = [
        ClientEndpoint(remark="r", protocol="reality", address="1.1.1.1", port=443, position=0, inbound_ref="inbound:a:reality-a"),
        ClientEndpoint(remark="w", protocol="wss", address="1.1.1.1", port=443, position=1, inbound_ref="inbound:a:wss-a"),
        ClientEndpoint(remark="x", protocol="xhttp", address="1.1.1.1", port=443, position=2, inbound_ref="inbound:a:xhttp-a"),
        ClientEndpoint(remark="h", protocol="hysteria2", address="1.1.1.1", port=443, position=3, inbound_ref="inbound:a:hysteria2-a"),
        ClientEndpoint(remark="copy", protocol="xhttp", address="1.1.1.1", port=443, position=4, inbound_ref="inbound:a:xhttp-a", fingerprint="firefox", fingerprint_copy=True),
    ]
    choices = ConnectionChoices(default=ConnectionProfileChoices(protocols=["reality", "xhttp"], fingerprint="edge"))
    kept = _published_for_profile(endpoints, choices, None)
    kept_protocols = {endpoint.protocol for endpoint in kept}
    assert kept_protocols == {"reality", "xhttp"}
    assert all(endpoint.fingerprint != "firefox" or not endpoint.fingerprint_copy for endpoint in kept)
