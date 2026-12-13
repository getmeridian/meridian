"""`meridian deploy` drives the same reviewed topology runtime as `meridian setup`."""

from __future__ import annotations

import json
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from rich.console import Console
from typer.testing import CliRunner

import meridian.cli as cli
from meridian.cli import app
from meridian.cluster import ClusterConfig, PanelConfig
from meridian.commands.deploy import _print_success
from meridian.console import set_json_mode, set_quiet_mode
from meridian.core.deploy import DeployRequest
from meridian.handoff import HandoffLinks
from meridian.servers import ServerEntry, ServerRegistry
from meridian.setup.single_server import single_server_intent
from tests.support.text import unstyle

runner = CliRunner()


def _invoke(args: list[str]):
    try:
        return runner.invoke(app, args)
    finally:
        set_json_mode(False)
        set_quiet_mode(False)


def test_dry_run_compiles_a_single_server_topology_without_touching_state(tmp_home: Path, monkeypatch) -> None:
    monkeypatch.setattr(cli, "DISABLE_UPDATE_CHECK", True)

    result = _invoke(["deploy", "198.51.100.10", "--domain", "vpn.example.com", "--dry-run", "--json"])

    assert result.exit_code == 0, result.output
    data = json.loads(result.stdout)["data"]
    assert data["mode"] == "first_deploy"
    assert data["ports"]["reality_port"] > 0 and data["ports"]["xhttp_port"] > 0
    assert data["xhttp_path"] and data["ws_path"]
    assert not (tmp_home / "cluster.yml").exists()
    assert not (tmp_home / "servers.json").exists()


def _save_deployed_fleet(tmp_home: Path) -> tuple[ClusterConfig, ServerEntry]:
    registry = ServerRegistry(tmp_home / "servers.json")
    registry.add(ServerEntry(host="198.51.100.10", user="root", name="main"))
    entry = registry.find("198.51.100.10")
    assert entry is not None
    cluster = ClusterConfig(
        panel=PanelConfig(
            url="https://198.51.100.10/panel",
            api_token="test-token",
            server_ip=entry.host,
            secret_path="existing-secret-path",
            sub_path="existing-info-page",
        ),
        topology_intent=single_server_intent(None, server_ref=entry.id, domain="proxy.example.com"),
    )
    cluster.save()
    return cluster, entry


def test_dry_run_of_a_redeploy_reuses_saved_panel_and_transport_paths(tmp_home: Path, monkeypatch) -> None:
    monkeypatch.setattr(cli, "DISABLE_UPDATE_CHECK", True)
    cluster, _ = _save_deployed_fleet(tmp_home)
    assert cluster.topology_intent is not None
    saved_paths = {path.protocol: path.path for path in cluster.topology_intent.exits[0].paths}

    result = _invoke(["deploy", "198.51.100.10", "--domain", "proxy.example.com", "--dry-run", "--json"])

    assert result.exit_code == 0, result.output
    data = json.loads(result.stdout)["data"]
    assert data["mode"] == "redeploy"
    assert data["info_page_path"] == "existing-info-page"
    assert data["xhttp_path"] == saved_paths["xhttp"]
    assert data["ws_path"] == saved_paths["wss"]


def test_dry_run_refuses_a_server_that_is_not_an_exit_of_the_saved_fleet(tmp_home: Path, monkeypatch) -> None:
    monkeypatch.setattr(cli, "DISABLE_UPDATE_CHECK", True)
    _save_deployed_fleet(tmp_home)

    result = _invoke(["deploy", "198.51.100.20", "--dry-run", "--json"])

    assert result.exit_code == 2, result.output
    assert "meridian node add" in json.loads(result.stdout)["errors"][0]["hint"]


def test_dry_run_refuses_a_cluster_without_topology_with_rebuild_guidance(tmp_home: Path, monkeypatch) -> None:
    monkeypatch.setattr(cli, "DISABLE_UPDATE_CHECK", True)
    ClusterConfig(panel=PanelConfig(url="https://198.51.100.10/panel", api_token="test-token")).save()

    result = _invoke(["deploy", "198.51.100.10", "--dry-run", "--json"])

    assert result.exit_code == 2, result.output
    error = json.loads(result.stdout)["errors"][0]
    assert "development build" in error["message"]
    assert "cluster.yml" in error["hint"]


def test_cancel_file_stops_a_machine_deploy_before_it_connects(tmp_home: Path, monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(cli, "DISABLE_UPDATE_CHECK", True)
    marker = tmp_path / "cancel"
    marker.touch()

    with patch("meridian.commands.deploy.resolve_server") as resolve_server:
        result = _invoke(["deploy", "198.51.100.10", "--yes", "--json", "--cancel-file", str(marker)])

    assert result.exit_code == 5, result.output
    envelope = json.loads(result.stdout)
    assert envelope["status"] == "cancelled"
    assert envelope["data"]["phase"] == "preflight"
    resolve_server.assert_not_called()


@pytest.mark.parametrize("typed", ["alice", "Alice", "Display"])
def test_deploy_hands_off_and_tests_the_resolved_person_not_the_typed_alias(tmp_home: Path, monkeypatch, typed) -> None:
    monkeypatch.setattr(cli, "DISABLE_UPDATE_CHECK", True)
    conn = MagicMock(port=22, identity_file="")
    resolved = SimpleNamespace(ip="198.51.100.10", user="root", port=22, machine_id="", conn=conn)
    runtime = MagicMock()
    runtime.apply.return_value = SimpleNamespace(all_succeeded=True, failed=[], plan_hash="h" * 64)
    runtime.resolve_people.return_value = ["alice"]
    runtime.handoff.return_value = [
        HandoffLinks(
            "alice",
            subscription_url="https://198.51.100.10/pages/sub/s1",
            page_url="https://198.51.100.10/pages/sub/s1",
        )
    ]

    with (
        patch("meridian.commands.deploy.resolve_server", return_value=resolved),
        patch("meridian.commands.deploy.ensure_server_connection", return_value=resolved),
        patch("meridian.commands.deploy.check_ports") as check_ports,
        patch("meridian.commands.deploy._camouflage_candidates", return_value=["www.google.com"]),
        patch("meridian.commands.deploy._verify_traffic", return_value=("ok", "exit IP 198.51.100.10")) as traffic,
        patch("meridian.setup.runtime.SetupRuntime", return_value=runtime),
    ):
        result = _invoke(["deploy", "198.51.100.10", "--client-name", typed, "--no-geo-block", "--yes", "--json"])

    assert result.exit_code == 0, result.output
    check_ports.assert_called_once()
    draft = runtime.apply.call_args.args[0]
    intent = draft.to_intent()
    assert [person.display_name for person in draft.access.people] == [typed]
    assert "users" not in intent.access.to_data()
    assert intent.exits[0].geo_block is False and intent.harden is True
    runtime.verify.assert_called_once()
    runtime.handoff.assert_called_once_with(["alice"])
    assert traffic.call_args.args == ("198.51.100.10", "alice")
    data = json.loads(result.stdout)["data"]
    assert data["mode"] == "first_deploy"
    assert data["sni"] == "www.google.com"
    # Machine output redacts capability URLs by policy; humans get them on stderr.
    assert data["connection_page_url"].startswith("https://198.51.100.10/")


def _fake_runtime() -> MagicMock:
    runtime = MagicMock()
    runtime.apply.return_value = SimpleNamespace(all_succeeded=True, failed=[], plan_hash="h" * 64)
    runtime.resolve_people.return_value = ["default"]
    runtime.handoff.return_value = [HandoffLinks("default", subscription_url="https://198.51.100.10/p/sub/s")]
    return runtime


def _deploy_with(runtime: MagicMock, traffic, targets=("www.google.com", "dl.google.com"), args=()):
    resolved = SimpleNamespace(
        ip="198.51.100.10", user="root", port=22, machine_id="", conn=MagicMock(port=22, identity_file="")
    )
    with (
        patch("meridian.commands.deploy.resolve_server", return_value=resolved),
        patch("meridian.commands.deploy.ensure_server_connection", return_value=resolved),
        patch("meridian.commands.deploy.check_ports"),
        patch("meridian.commands.deploy._camouflage_candidates", return_value=list(targets)),
        patch("meridian.commands.deploy._verify_traffic", side_effect=traffic),
        patch("meridian.setup.runtime.SetupRuntime", return_value=runtime) as runtime_cls,
    ):
        result = _invoke(["deploy", "198.51.100.10", "--yes", *args])
    runtime.constructed_with = runtime_cls.call_args.kwargs if runtime_cls.call_args else {}
    return result


def test_dead_camouflage_target_falls_back_to_the_next_candidate(tmp_home: Path, monkeypatch) -> None:
    monkeypatch.setattr(cli, "DISABLE_UPDATE_CHECK", True)
    runtime = _fake_runtime()

    result = _deploy_with(runtime, [("failed", "connection reset"), ("ok", "exit IP 198.51.100.10")])

    assert result.exit_code == 0, result.output
    snis = [call.args[0].to_intent().exits[0].paths[0].reality_sni for call in runtime.apply.call_args_list]
    assert snis == ["www.google.com", "dl.google.com"]


def test_explicit_sni_is_never_swapped_and_dead_traffic_fails(tmp_home: Path, monkeypatch) -> None:
    monkeypatch.setattr(cli, "DISABLE_UPDATE_CHECK", True)
    runtime = _fake_runtime()

    result = _deploy_with(runtime, [("failed", "connection reset")], args=("--sni", "www.example.com"))

    assert result.exit_code == 3
    assert "no traffic passes" in unstyle(result.output)
    assert runtime.apply.call_count == 1
    runtime.handoff.assert_not_called()


def test_egress_mismatch_and_inconclusive_evidence_do_not_fail_a_deploy(tmp_home: Path, monkeypatch) -> None:
    monkeypatch.setattr(cli, "DISABLE_UPDATE_CHECK", True)

    for outcome in (("egress_mismatch", "exit IP 203.0.113.1 does not match"), ("inconclusive", "no observer")):
        result = _deploy_with(_fake_runtime(), [outcome])
        assert result.exit_code == 0, result.output


def test_probe_keeps_candidate_order_and_drops_unreachable_targets() -> None:
    from meridian.diagnostics.preflight import reachable_reality_targets
    from tests.support.mock_connection import MockConnection

    conn = MockConnection()
    conn.when("https://www.google.com/", rc=28)  # timeout
    conn.when("https://dl.google.com/", stdout="2")
    conn.when("https://www.cloudflare.com/", stdout="1.1")  # no HTTP/2

    assert reachable_reality_targets(conn) == ["dl.google.com"]


def test_sites_next_to_the_server_are_tried_before_well_known_targets(monkeypatch) -> None:
    from meridian.commands import deploy

    monkeypatch.setattr(
        "meridian.diagnostics.camouflage.neighbor_camouflage_targets", lambda _conn, _ip: ["shop.neighbor.test"]
    )
    monkeypatch.setattr(
        "meridian.diagnostics.preflight.reachable_reality_targets",
        lambda _conn: ["shop.neighbor.test", "dl.google.com"],
    )

    assert deploy._camouflage_candidates(MagicMock(), "198.51.100.10") == ["shop.neighbor.test", "dl.google.com"]


def test_traffic_check_waits_for_node_warm_up_before_declaring_failure(monkeypatch) -> None:
    from meridian.commands import deploy

    outcomes = iter([("failed", "broken pipe"), ("failed", "broken pipe"), ("ok", "exit IP 198.51.100.10")])
    monkeypatch.setattr(deploy, "_traffic_once", lambda *_args: next(outcomes))
    monkeypatch.setattr(deploy.time, "sleep", lambda _seconds: None)

    assert deploy._verify_traffic("198.51.100.10", "default") == ("ok", "exit IP 198.51.100.10")


def test_cancel_file_present_before_start_reports_cancelled_without_ssh(tmp_home: Path, monkeypatch) -> None:
    monkeypatch.setattr(cli, "DISABLE_UPDATE_CHECK", True)
    cancel_file = tmp_home / "cancel"
    cancel_file.touch()

    with patch("meridian.commands.deploy.resolve_server") as resolve_server:
        result = _invoke(["deploy", "198.51.100.10", "--yes", "--json", "--cancel-file", str(cancel_file)])

    assert result.exit_code == 5, result.output
    envelope = json.loads(result.stdout)
    assert envelope["status"] == "cancelled"
    assert envelope["data"]["phase"] == "preflight"
    assert envelope["data"]["remote_changed"] is False
    assert envelope["errors"][0]["category"] == "cancelled"
    resolve_server.assert_not_called()


def test_cancel_during_apply_stops_before_verification_and_handoff(tmp_home: Path, monkeypatch) -> None:
    from meridian.core.cancellation import OperationCancellation, OperationCancelledError

    monkeypatch.setattr(cli, "DISABLE_UPDATE_CHECK", True)
    runtime = _fake_runtime()
    runtime.apply.side_effect = OperationCancelledError(
        OperationCancellation(
            phase="apply", message="Apply stopped after 4 of 12 resource actions.", remote_changed=True
        )
    )

    result = _deploy_with(runtime, [("ok", "unused")], args=("--json", "--cancel-file", str(tmp_home / "cancel")))

    assert result.exit_code == 5, result.output
    envelope = json.loads(result.stdout)
    assert envelope["status"] == "cancelled"
    assert envelope["summary"]["changed"] is True
    assert envelope["data"]["message"] == "Apply stopped after 4 of 12 resource actions."
    runtime.verify.assert_not_called()
    runtime.handoff.assert_not_called()
    assert runtime.constructed_with["cancellation"].path == tmp_home / "cancel"


def test_interactive_prompt_takes_the_same_target_syntax_as_the_argument(monkeypatch) -> None:
    from meridian.commands import deploy

    answers = iter(["myvps", "ubuntu@198.51.100.10:2222"])
    monkeypatch.setattr(deploy, "prompt", lambda _label: next(answers))

    value = deploy._prompt_server_target()

    assert value == "ubuntu@198.51.100.10:2222"
    assert deploy._split_target(value, "", 0) == ("198.51.100.10", "", "ubuntu", 2222)


@pytest.mark.parametrize(("yes", "offer"), [(False, True), (True, False)], ids=["interactive", "yes"])
def test_deploy_offers_key_setup_only_without_yes_and_saves_the_key(
    tmp_home: Path, monkeypatch, yes: bool, offer: bool
) -> None:
    monkeypatch.setattr(cli, "DISABLE_UPDATE_CHECK", True)
    key_path = str(tmp_home / "ssh" / "meridian_ed25519")
    resolved = SimpleNamespace(
        ip="198.51.100.10", user="root", port=22, machine_id="", conn=MagicMock(port=22, identity_file=key_path)
    )
    with (
        patch("meridian.commands.deploy.resolve_server", return_value=resolved),
        patch("meridian.commands.deploy.ensure_server_connection", return_value=resolved) as connect,
        patch("meridian.commands.deploy.check_ports"),
        patch("meridian.commands.deploy._camouflage_candidates", return_value=["www.google.com"]),
        patch("meridian.commands.deploy._verify_traffic", return_value=("ok", "exit IP 198.51.100.10")),
        patch("meridian.setup.runtime.SetupRuntime", return_value=_fake_runtime()),
    ):
        result = _invoke(["deploy", "198.51.100.10", *(["--yes"] if yes else [])])

    assert result.exit_code == 0, result.output
    assert connect.call_args.kwargs == {"offer_key_setup": offer}
    entry = ServerRegistry(tmp_home / "servers.json").find("198.51.100.10")
    assert entry is not None and entry.key_path == key_path


@pytest.mark.parametrize(
    ("extra", "advice"),
    [
        ({}, "Proxied (orange)"),
        ({"self_steal": True}, "Keep it DNS only"),
        ({"self_steal": True, "sni": "www.example.org"}, "Proxied (orange)"),
    ],
    ids=["domain", "self-steal-on-domain", "self-steal-elsewhere"],
)
def test_cloudflare_advice_never_proxies_a_self_steal_domain(extra: dict[str, object], advice: str) -> None:
    request = DeployRequest(ip="198.51.100.10", domain="vpn.example.com", **extra)
    out = Console(file=StringIO(), width=200)
    with patch("meridian.commands.deploy.err_console", out):
        _print_success("198.51.100.10", request, HandoffLinks("alice"))
    text = out.file.getvalue()
    assert advice in text
    assert ("Proxied (orange)" in text) != ("Keep it DNS only" in text)


def test_deploy_prints_panel_access_and_setup_link_on_a_tty(tmp_home: Path, monkeypatch) -> None:
    from meridian.commands import panel as panel_command
    from tests.support.control_service import ADMIN_TOKEN, serve_control

    monkeypatch.setattr(cli, "DISABLE_UPDATE_CHECK", True)
    with serve_control(tmp_home, public_path="/s3cret") as url:
        runtime = _fake_runtime()

        def save_applied(draft):
            ClusterConfig(
                panel=PanelConfig(url=url, api_token=ADMIN_TOKEN, server_ip="198.51.100.10"),
                topology_intent=draft.to_intent(),
            ).save()
            return SimpleNamespace(all_succeeded=True, failed=[], plan_hash="h" * 64)

        runtime.apply.side_effect = save_applied
        with (
            patch("meridian.commands.deploy.has_tty", return_value=True),
            patch("meridian.commands.deploy.offer_recovery_key"),
            patch.object(panel_command, "print_panel_access", wraps=panel_command.print_panel_access) as panel_spy,
        ):
            result = _deploy_with(runtime, [("ok", "exit IP 198.51.100.10")])

        output = unstyle(result.output)
        assert result.exit_code == 0, output
        panel_spy.assert_called_once()
        assert panel_spy.call_args.kwargs == {"setup_link": False}
        assert "Meridian web panel" in output
        assert f"{url}/#setup=" in output

        with (
            patch("meridian.commands.deploy.has_tty", return_value=True),
            patch("meridian.commands.deploy.offer_recovery_key"),
            patch.object(panel_command, "print_panel_access", wraps=panel_command.print_panel_access) as json_spy,
        ):
            json_result = _deploy_with(runtime, [("ok", "exit IP 198.51.100.10")], args=("--json",))

        assert json_result.exit_code == 0, json_result.output
        json_spy.assert_not_called()
