"""Tests for current cluster-backed relay behavior."""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
import typer

from meridian.cluster import ClusterConfig, PanelConfig
from meridian.commands._helpers import ReviewedApplyPersistenceError
from meridian.core.errors import LocalStateError
from meridian.core.fleet import FleetTopology, TopologyPanel, TopologyRelay
from meridian.core.topology import SetupIntent
from meridian.remnawave import RemnawaveError
from tests.support.topology import panel_mock, single_exit_intent


class TestRelayCLI:
    def test_v4_deploy_state_error_is_rendered_at_command_boundary(self) -> None:
        from meridian.commands.relay import run_deploy

        cluster = ClusterConfig(topology_intent=single_exit_intent())
        registry = MagicMock()
        registry.find.side_effect = [
            SimpleNamespace(id="srv-exit", host="198.51.100.10", name="exit-a"),
            SimpleNamespace(id="srv-relay", host="198.51.100.20", name="relay-a"),
        ]

        with (
            patch("meridian.commands.relay.load_topology_cluster", return_value=cluster),
            patch("meridian.servers.ServerRegistry", return_value=registry),
            patch(
                "meridian.commands.resolve.resolve_server",
                return_value=SimpleNamespace(ip="198.51.100.20", user="root", port=22, machine_id="", conn=MagicMock()),
            ),
            patch(
                "meridian.setup.runtime.SetupRuntime.apply_intent",
                side_effect=LocalStateError("review state changed"),
            ),
            pytest.raises(typer.Exit) as exc_info,
        ):
            run_deploy("198.51.100.20", "exit-a", relay_name="relay-a", yes=True)

        assert exc_info.value.exit_code == 2
        registry.add.assert_called_once()

    def _rerun(
        self,
        exit_arg: str,
        intent: SetupIntent,
        *,
        listen_port: int = 443,
        relay_name: str = "relay-a",
    ) -> tuple[MagicMock, MagicMock, BaseException | None]:
        from meridian.commands.relay import run_deploy

        servers = {
            "srv-exit": SimpleNamespace(id="srv-exit", host="198.51.100.10", name="exit-a"),
            "srv-exit-b": SimpleNamespace(id="srv-exit-b", host="198.51.100.11", name="exit-b"),
            "198.51.100.20": SimpleNamespace(id="srv-relay", host="198.51.100.20", name="relay-a"),
        }
        registry = MagicMock()
        registry.find.side_effect = servers.get
        apply = MagicMock(return_value=SimpleNamespace(all_succeeded=True, changed=True))
        error: BaseException | None = None
        with (
            patch("meridian.commands.relay.load_topology_cluster", return_value=ClusterConfig(topology_intent=intent)),
            patch("meridian.servers.ServerRegistry", return_value=registry),
            patch(
                "meridian.commands.resolve.resolve_server",
                return_value=SimpleNamespace(ip="198.51.100.20", user="root", port=22, machine_id="", conn=MagicMock()),
            ),
            patch("meridian.setup.runtime.SetupRuntime.apply_intent", apply),
        ):
            try:
                run_deploy("198.51.100.20", exit_arg, relay_name=relay_name, listen_port=listen_port, yes=True)
            except typer.Exit as exc:
                error = exc
        return apply, registry, error

    def _with_relay(self) -> SetupIntent:
        from meridian.setup.editor import add_relay_to_intent

        return add_relay_to_intent(
            single_exit_intent(), server_ref="srv-relay", title="relay-a", exit_ref="exit-a", listen_port=443
        )

    def _two_exit_intent_with_relay(self) -> SetupIntent:
        intent = self._with_relay()
        payload = intent.model_dump(mode="json")
        second = {**payload["exits"][0], "id": "exit-b", "server_ref": "srv-exit-b"}
        second["paths"] = [{**second["paths"][0], "id": "reality-b"}]
        payload["exits"].append(second)
        return SetupIntent.model_validate(payload)

    def test_rerunning_relay_add_resumes_the_declared_relay(self) -> None:
        intent = self._with_relay()

        apply, _registry, error = self._rerun("exit-a", intent)

        assert error is None
        assert apply.call_args.args[0] == intent

    def test_relay_add_refuses_port_collision_and_suggests_free_port(self, capsys: pytest.CaptureFixture[str]) -> None:
        intent = self._two_exit_intent_with_relay()

        apply, _registry, error = self._rerun("exit-b", intent, listen_port=443)

        assert isinstance(error, typer.Exit) and error.exit_code == 2
        apply.assert_not_called()
        stderr = capsys.readouterr().err
        assert "--port 8443" in stderr
        assert "relay remove relay-a" in stderr

    def test_relay_add_shares_one_server_across_multiple_exits_on_distinct_ports(self) -> None:
        from meridian.compiler import compile_topology
        from meridian.compiler.models import ClientEndpointPayload, FirewallRulePayload, RealmHopPayload

        intent = self._two_exit_intent_with_relay()

        apply, registry, error = self._rerun("exit-b", intent, listen_port=8443, relay_name="relay-b")

        assert error is None
        updated = apply.call_args.args[0]
        assert isinstance(updated, SetupIntent)
        assert [(r.id, r.exit_ref, r.listen_port, r.hop_server_refs) for r in updated.transparent_relays] == [
            ("relay-a", "exit-a", 443, ["srv-relay"]),
            ("relay-b", "exit-b", 8443, ["srv-relay"]),
        ]
        # Preserves the saved relay server's friendly name instead of overwriting it with the second chain's --name.
        saved_entry = registry.add.call_args.args[0]
        assert saved_entry.name == "relay-a"

        # Compiling produces independent Realm hops, firewalls, and advertised endpoints on the shared host.
        plan = compile_topology(updated)
        hops = [r.payload for r in plan.resources if isinstance(r.payload, RealmHopPayload)]
        assert sorted((h.chain_ref, h.server_ref, h.listen_port) for h in hops) == [
            ("relay-a", "srv-relay", 443),
            ("relay-b", "srv-relay", 8443),
        ]
        relay_fw_ports = sorted(
            r.payload.port
            for r in plan.resources
            if isinstance(r.payload, FirewallRulePayload) and r.payload.server_ref == "srv-relay"
        )
        assert relay_fw_ports == [443, 8443]
        relay_endpoints = [
            r.payload
            for r in plan.resources
            if isinstance(r.payload, ClientEndpointPayload)
            and r.payload.address_server_ref == "srv-relay"
            and not r.payload.fingerprint_copy
        ]
        assert sorted((e.owner_ref, e.workload_ref, e.public_port) for e in relay_endpoints) == [
            ("relay-a", "exit-a", 443),
            ("relay-b", "exit-b", 8443),
        ]

        # Re-running the second chain add resumes idempotently.
        rerun_apply, _rerun_registry, rerun_error = self._rerun(
            "exit-b", updated, listen_port=8443, relay_name="relay-b"
        )
        assert rerun_error is None
        assert rerun_apply.call_args.args[0] == updated

    def test_relay_add_preserves_server_name_and_generates_distinct_chain_id_without_name(self) -> None:
        intent = self._two_exit_intent_with_relay()

        apply, registry, error = self._rerun("exit-b", intent, listen_port=8443, relay_name="")

        assert error is None
        updated = apply.call_args.args[0]
        assert [r.id for r in updated.transparent_relays] == ["relay-a", "relay-a-exit-b"]
        assert registry.add.call_args.args[0].name == "relay-a"

    def test_relay_add_refuses_duplicate_exit_on_another_port(self, capsys: pytest.CaptureFixture[str]) -> None:
        intent = self._two_exit_intent_with_relay()

        apply, _registry, error = self._rerun("exit-a", intent, listen_port=8443)

        assert isinstance(error, typer.Exit) and error.exit_code == 2
        apply.assert_not_called()
        stderr = capsys.readouterr().err
        assert "already relays to exit-a on port 443" in stderr
        assert "relay remove relay-a" in stderr

    def test_v4_deploy_persistence_error_warns_remote_state_may_have_changed(
        self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        from meridian.commands.relay import run_deploy

        cluster = ClusterConfig(topology_intent=single_exit_intent())
        registry = MagicMock()
        registry.find.side_effect = [
            SimpleNamespace(id="srv-exit", host="198.51.100.10", name="exit-a"),
            SimpleNamespace(id="srv-relay", host="198.51.100.20", name="relay-a"),
        ]

        with (
            patch("meridian.commands.relay.load_topology_cluster", return_value=cluster),
            patch("meridian.servers.ServerRegistry", return_value=registry),
            patch(
                "meridian.commands.resolve.resolve_server",
                return_value=SimpleNamespace(ip="198.51.100.20", user="root", port=22, machine_id="", conn=MagicMock()),
            ),
            patch(
                "meridian.setup.runtime.SetupRuntime.apply_intent",
                side_effect=ReviewedApplyPersistenceError("read-only filesystem"),
            ),
            pytest.raises(typer.Exit) as exc_info,
        ):
            run_deploy("198.51.100.20", "exit-a", relay_name="relay-a", yes=True)

        assert exc_info.value.exit_code == 3
        output = capsys.readouterr().err
        assert "remote state may have changed" in output
        assert "meridian plan" in output
        assert "meridian apply" in output

    def test_relay_help(self) -> None:
        from typer.testing import CliRunner

        from meridian.cli import app

        result = CliRunner().invoke(app, ["relay", "--help"])

        assert result.exit_code == 0
        assert "add" in result.output
        assert "list" in result.output
        assert "remove" in result.output

    def test_relay_add_help(self) -> None:
        from typer.testing import CliRunner

        from meridian.cli import app

        result = CliRunner().invoke(app, ["relay", "add", "--help"])

        assert result.exit_code == 0
        assert "SERVER" in result.output
        assert "Exit server" in result.output


class TestNginxStreamRelay:
    def test_stream_config_includes_relay_maps(self) -> None:
        from meridian.provision.nginx_render import render_nginx_stream_config

        config = render_nginx_stream_config(
            reality_sni="www.microsoft.com",
            reality_backend_port=10443,
            nginx_internal_port=8443,
            server_ip="198.51.100.10",
        )

        assert "include /etc/nginx/stream.d/relay-maps/*.conf;" in config


class TestRelayProvisioningBranches:
    def test_install_realm_rejects_checksum_mismatch(self) -> None:
        from meridian.provision.relay import InstallRealm, RelayContext

        conn = MagicMock()

        def run(command: str, **_kwargs: object) -> MagicMock:
            result = MagicMock(returncode=0, stdout="", stderr="")
            if "realm --version" in command:
                result.returncode = 1
            elif "uname -m" in command:
                result.stdout = "x86_64\n"
            elif "sha256sum" in command:
                result.stdout = f"{'0' * 64}\n"
            return result

        conn.run.side_effect = run
        result = InstallRealm().run(
            conn,
            RelayContext(relay_ip="203.0.113.10", exit_ip="198.51.100.10"),
        )

        assert result.status == "failed"
        assert "checksum mismatch" in result.detail


class TestRelayListJsonEnvelope:
    def test_empty_list_json_outputs_typed_envelope(
        self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        from meridian.commands.relay import run_list
        from meridian.console import set_json_mode

        set_json_mode(True)
        try:
            cluster = ClusterConfig(
                panel=PanelConfig(url="https://198.51.100.10/panel", api_token="token"),
                topology_intent=single_exit_intent(),
            )
            topology = FleetTopology(
                panel=TopologyPanel(
                    url=cluster.panel.url,
                    display_url=cluster.panel.display_url,
                    server_ip="198.51.100.10",
                    ssh_user="root",
                    ssh_port=22,
                    deployed_with="",
                )
            )
            with (
                patch("meridian.commands._helpers.ClusterConfig.load", return_value=cluster),
                patch("meridian.commands.relay.topology_from_local_cluster", return_value=topology),
            ):
                run_list()
        finally:
            set_json_mode(False)

        payload = json.loads(capsys.readouterr().out)
        assert payload["command"] == "relay.list"
        assert payload["summary"]["counts"] == {"relays": 0}
        assert payload["data"] == {"relays": []}

    def test_list_json_outputs_envelope(
        self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        from meridian.commands.relay import run_list
        from meridian.console import set_json_mode

        cluster = ClusterConfig(
            panel=PanelConfig(
                url="https://198.51.100.10/panel",
                api_token="tok",
                server_ip="198.51.100.10",
                secret_path="/secret",
            ),
            topology_intent=single_exit_intent(),
        )
        topology = FleetTopology(
            panel=TopologyPanel(
                url=cluster.panel.url,
                display_url=cluster.panel.display_url,
                server_ip="198.51.100.10",
                ssh_user="root",
                ssh_port=22,
                deployed_with="",
            ),
            relays=[
                TopologyRelay(
                    ip="203.0.113.10",
                    name="relay-a",
                    port=443,
                    ssh_user="root",
                    ssh_port=22,
                    exit_node_ip="198.51.100.10",
                    sni="example.com",
                )
            ],
        )
        panel = panel_mock()
        panel.list_hosts.side_effect = RemnawaveError("Panel unreachable")

        set_json_mode(True)
        try:
            with (
                patch("meridian.commands._helpers.ClusterConfig.load", return_value=cluster),
                patch("meridian.control_access.ServiceFleetPanel", return_value=panel),
                patch("meridian.commands.relay.topology_from_local_cluster", return_value=topology),
                pytest.raises(typer.Exit) as exc_info,
            ):
                run_list()
        finally:
            set_json_mode(False)

        payload = json.loads(capsys.readouterr().out)
        assert payload["schema"] == "meridian.output/v1"
        assert exc_info.value.exit_code == 3
        assert payload["exit_code"] == 3
        assert payload["warnings"][0]["code"] == "MERIDIAN_RELAY_HOST_STATUS_UNAVAILABLE"
        assert payload["command"] == "relay.list"
        assert payload["status"] == "ok"
        assert payload["summary"]["counts"]["relays"] == 1
        assert payload["data"]["relays"][0]["ip"] == "203.0.113.10"
        assert payload["data"]["relays"][0]["name"] == "relay-a"
        assert payload["data"]["relays"][0]["sni"] == "example.com"

    def test_list_uses_v4_topology_projection(
        self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        from meridian.cluster import PanelConfig
        from meridian.commands.relay import run_list
        from meridian.console import set_json_mode
        from meridian.core.fleet import FleetTopology, TopologyNode, TopologyPanel, TopologyRelay

        cluster = ClusterConfig(
            panel=PanelConfig(
                url="https://198.51.100.10/panel",
                api_token="tok",
            ),
            topology_intent=single_exit_intent(),
        )
        topology = FleetTopology(
            panel=TopologyPanel(
                url=cluster.panel.url,
                display_url=cluster.panel.display_url,
                server_ip="198.51.100.10",
                ssh_user="root",
                ssh_port=22,
                deployed_with="",
            ),
            nodes=[
                TopologyNode(
                    ip="198.51.100.20",
                    name="exit-v4",
                    uuid="node-v4",
                    is_panel_host=False,
                    ssh_user="root",
                    ssh_port=22,
                    domain="",
                    sni="www.example.com",
                    xhttp_path="",
                    ws_path="",
                )
            ],
            relays=[
                TopologyRelay(
                    ip="198.51.100.30",
                    name="relay-v4",
                    port=8443,
                    ssh_user="root",
                    ssh_port=22,
                    exit_node_ip="198.51.100.20",
                    sni="www.example.com",
                )
            ],
        )
        panel = MagicMock()
        panel.list_hosts.return_value = []

        set_json_mode(True)
        try:
            with (
                patch("meridian.commands._helpers.ClusterConfig.load", return_value=cluster),
                patch("meridian.control_access.ServiceFleetPanel", return_value=panel),
                patch("meridian.commands.relay.topology_from_local_cluster", return_value=topology),
            ):
                run_list(exit_arg="exit-v4")
        finally:
            set_json_mode(False)

        payload = json.loads(capsys.readouterr().out)
        assert payload["summary"]["counts"]["relays"] == 1
        assert payload["data"]["relays"][0]["ip"] == "198.51.100.30"
        assert payload["data"]["relays"][0]["exit_node_ip"] == "198.51.100.20"

    def test_list_keeps_shared_relay_server_status_separate_by_port(
        self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        from meridian.commands.relay import run_list
        from meridian.console import set_json_mode
        from meridian.core.fleet import RelayHostRef
        from meridian.remnawave import Host

        cluster = ClusterConfig(
            panel=PanelConfig(url="https://198.51.100.10/panel", api_token="tok"),
            topology_intent=single_exit_intent(),
        )
        topology = FleetTopology(
            panel=TopologyPanel(
                url=cluster.panel.url,
                display_url=cluster.panel.display_url,
                server_ip="198.51.100.10",
                ssh_user="root",
                ssh_port=22,
                deployed_with="",
            ),
            relays=[
                TopologyRelay(
                    ip="198.51.100.30",
                    name="chain-a",
                    port=8443,
                    ssh_user="root",
                    ssh_port=22,
                    exit_node_ip="198.51.100.20",
                    sni="www.example.com",
                    host_refs=[RelayHostRef(protocol="reality", uuid="host-a")],
                ),
                TopologyRelay(
                    ip="198.51.100.30",
                    name="chain-b",
                    port=9443,
                    ssh_user="root",
                    ssh_port=22,
                    exit_node_ip="198.51.100.21",
                    sni="www.example.com",
                    host_refs=[RelayHostRef(protocol="reality", uuid="host-b")],
                ),
            ],
        )
        panel = panel_mock()
        panel.list_hosts.return_value = [Host(uuid="host-a"), Host(uuid="host-b", is_disabled=True)]

        set_json_mode(True)
        try:
            with (
                patch("meridian.commands._helpers.ClusterConfig.load", return_value=cluster),
                patch("meridian.control_access.ServiceFleetPanel", return_value=panel),
                patch("meridian.commands.relay.topology_from_local_cluster", return_value=topology),
            ):
                run_list()
        finally:
            set_json_mode(False)

        payload = json.loads(capsys.readouterr().out)
        assert [relay["enabled"] for relay in payload["data"]["relays"]] == [True, False]
