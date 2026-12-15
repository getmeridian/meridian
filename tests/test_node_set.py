"""Post-deploy exit editing (`meridian node set`), exit display names, and `node add` re-run rename (#167)."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
import typer
from pydantic import ValidationError
from typer.testing import CliRunner

from meridian.adapters.cluster import topology_from_local_cluster
from meridian.cli import app
from meridian.cluster import ClusterConfig
from meridian.commands._helpers import resolve_exit
from meridian.commands.node import run_add
from meridian.commands.node_set import run_node_set
from meridian.commands.server_set import _server_ref
from meridian.compiler.names import exit_places
from meridian.core.access_profiles import AccessProfileIntent
from meridian.core.setup import SetupDraft
from meridian.core.topology import EgressOverrideIntent, SetupIntent
from meridian.diagnostics.camouflage import OwnHostname
from meridian.reconciler.resources import ResourceExecutionResult
from meridian.servers import ServerEntry, ServerRegistry
from meridian.setup.editor import add_exit_to_intent, update_exit_in_intent
from meridian.setup.single_server import single_server_intent
from tests.test_topology_removal_commands import SERVERS, _intent

runner = CliRunner()


class _FakeRuntime:
    def __init__(self) -> None:
        self.reviewed: list[SetupIntent] = []
        self.applied: tuple[SetupIntent, str] | None = None

    def review(self, draft: SetupDraft, *, cluster: object) -> SimpleNamespace:
        intent = draft.to_intent()
        self.reviewed.append(intent)
        return SimpleNamespace(
            intent=intent,
            plan=SimpleNamespace(plan_hash="sha256:plan", resources=()),
            retiring=(),
            review_hash="sha256:review",
        )

    def apply_intent(
        self,
        intent: SetupIntent,
        *,
        expected_plan_hash: str | None = None,
    ) -> ResourceExecutionResult:
        self.applied = (intent, expected_plan_hash or "")
        return ResourceExecutionResult(plan_hash="sha256:plan", generation=2)


@pytest.fixture
def registry(servers_file: Path) -> ServerRegistry:
    saved = ServerRegistry(servers_file)
    for server_id, (host, name) in SERVERS.items():
        saved.add(ServerEntry(host=host, name=name, id=server_id))
    return saved


def _two_exit_intent() -> SetupIntent:
    base = single_server_intent(None, server_ref="srv-a", address="198.51.100.10", region="DE")
    return add_exit_to_intent(
        base,
        server_ref="srv-b",
        title="exit-2",
        reality_sni="www.google.com",
        tls_hostname="mydomain.tld",
        address="198.51.100.11",
        region="DE",
    )


def test_exit_name_omits_empty_default_and_survives_setup_draft_roundtrip() -> None:
    intent = _two_exit_intent()
    dumped = intent.model_dump(mode="json")
    assert all("name" not in item for item in dumped["exits"])

    renamed = update_exit_in_intent(intent, "exit-2", name="nodexyz")
    assert renamed.exits[1].name == "nodexyz"
    assert renamed.exits[1].display_name == "nodexyz"

    roundtripped = SetupDraft.from_intent(renamed).to_intent()
    assert roundtripped.exits[1].name == "nodexyz"
    assert roundtripped.exits[1].display_name == "nodexyz"

    cleared = update_exit_in_intent(renamed, "exit-2", name="")
    assert cleared.exits[1].name == ""
    assert cleared.exits[1].display_name == "exit-2"
    assert "name" not in cleared.exits[1].model_dump(mode="json")

    same_as_id = update_exit_in_intent(renamed, "exit-2", name="exit-2")
    assert same_as_id.exits[1].name == ""


def test_exit_name_uniqueness_rejects_collisions() -> None:
    intent = _two_exit_intent()
    # Collides with another exit's ID.
    with pytest.raises(ValueError, match="conflicts with topology ID"):
        update_exit_in_intent(intent, "exit-2", name="main")

    # Collides case-insensitively with another exit's display name.
    first = update_exit_in_intent(intent, "main", name="EdgeAlpha")
    with pytest.raises(ValueError, match="used by more than one exit"):
        update_exit_in_intent(first, "exit-2", name="edgealpha")

    # Direct model validation enforces the same rule.
    payload = first.model_dump(mode="json")
    payload["exits"][1]["name"] = "edgealpha"
    with pytest.raises(ValidationError):
        SetupIntent.model_validate(payload)


def test_display_name_surfaces_in_remarks_topology_and_resolution(servers_file: Path) -> None:
    saved = ServerRegistry(servers_file)
    saved.add(ServerEntry(host="198.51.100.10", name="ctl", id="srv-a"))
    saved.add(ServerEntry(host="198.51.100.11", name="198.51.100.11", id="srv-b"))
    intent = update_exit_in_intent(_two_exit_intent(), "exit-2", name="nodexyz")

    places = exit_places([(item.id, item.region, item.display_name) for item in intent.exits])
    assert places == {"main": "\U0001f1e9\U0001f1ea main", "exit-2": "\U0001f1e9\U0001f1ea nodexyz"}

    no_country = exit_places([("main", "", "main"), ("exit-2", "", "nodexyz")])
    assert no_country == {"main": "main", "exit-2": "nodexyz"}

    cluster = ClusterConfig(topology_intent=intent)
    cluster.panel.backend = "meridian"
    topology = topology_from_local_cluster(cluster)
    by_uuid = {node.uuid: node for node in topology.nodes}
    assert by_uuid["exit-2"].name == "nodexyz"
    assert by_uuid["main"].name == "main"

    assert resolve_exit(intent, "nodexyz").id == "exit-2"
    assert _server_ref(intent, saved, "nodexyz") == "srv-b"


def test_update_exit_in_intent_edits_domain_protocols_flags_and_preserves_tokens() -> None:
    intent = _two_exit_intent()
    exit_before = intent.exits[1]
    old_xhttp = next(p for p in exit_before.paths if p.protocol == "xhttp").path
    old_wss = next(p for p in exit_before.paths if p.protocol == "wss").path

    # Unchanged domain keeps transport path tokens while updating flags and fingerprint.
    tweaked = update_exit_in_intent(
        intent,
        "exit-2",
        address="198.51.100.11",
        region="FI",
        warp=True,
        geo_block=True,
        fingerprint="firefox",
    )
    e = tweaked.exits[1]
    assert (e.region, e.warp, e.geo_block) == ("FI", True, True)
    assert next(p for p in e.paths if p.protocol == "xhttp").path == old_xhttp
    assert next(p for p in e.paths if p.protocol == "wss").path == old_wss
    assert next(p for p in e.paths if p.protocol == "reality").fingerprint == "firefox"
    assert next(p for p in e.paths if p.protocol == "xhttp").fingerprint == "firefox"

    # Removing domain drops WSS and falls back to IPv4.
    no_domain = update_exit_in_intent(tweaked, "exit-2", address="198.51.100.11", domain="")
    e_ip = no_domain.exits[1]
    assert [p.protocol for p in e_ip.paths] == ["reality", "xhttp", "hysteria2"]
    assert next(p for p in e_ip.paths if p.protocol == "xhttp").tls_sni == "198.51.100.11"

    # Disabling Hysteria2 drops its path; adding a domain restores WSS.
    no_hy2 = update_exit_in_intent(
        no_domain, "exit-2", address="198.51.100.11", domain="edge.example.com", hysteria2=False
    )
    e_dom = no_hy2.exits[1]
    assert [p.protocol for p in e_dom.paths] == ["reality", "xhttp", "wss"]
    assert next(p for p in e_dom.paths if p.protocol == "wss").tls_sni == "edge.example.com"


def test_update_exit_rejects_removing_paths_referenced_by_access_profile() -> None:
    base = _two_exit_intent()
    with_profile = base.model_copy(
        update={
            "access_profiles": [
                AccessProfileIntent(id="cdn", grants=["inbound:exit-2:exit-2-wss"]),
            ]
        }
    )
    with pytest.raises(ValueError, match="Access profile grants still reference removed paths"):
        update_exit_in_intent(with_profile, "exit-2", address="198.51.100.11", domain="")


def test_node_set_cli_inspect_dry_run_and_apply_json(servers_file: Path) -> None:
    saved = ServerRegistry(servers_file)
    saved.add(ServerEntry(host="198.51.100.10", name="ctl", id="srv-a"))
    saved.add(ServerEntry(host="198.51.100.11", name="198.51.100.11", id="srv-b"))
    intent = _two_exit_intent()
    cluster = ClusterConfig(topology_intent=intent)
    runtime = _FakeRuntime()

    with (
        patch("meridian.commands.node_set.load_topology_cluster", return_value=cluster),
        patch("meridian.commands.node_set.profile_review_needed", return_value=False),
        patch("meridian.setup.runtime.SetupRuntime", return_value=runtime),
    ):
        inspect = runner.invoke(app, ["node", "set", "exit-2", "--json"])
        assert inspect.exit_code == 0, inspect.output
        inspect_env = json.loads(inspect.stdout)
        assert inspect_env["status"] == "ok"
        assert inspect_env["data"]["exit_id"] == "exit-2"
        assert inspect_env["data"]["settings"]["domain"] == "mydomain.tld"

        dry = runner.invoke(app, ["node", "set", "exit-2", "--name", "nodexyz", "--warp", "--dry-run", "--json"])
        assert dry.exit_code == 0, dry.output
        dry_env = json.loads(dry.stdout)
        assert dry_env["status"] == "ok"
        assert dry_env["data"]["dry_run"] is True
        assert dry_env["data"]["display_name"] == "nodexyz"
        assert dry_env["data"]["settings"]["warp"] is True
        assert runtime.applied is None

        needs_yes = runner.invoke(app, ["node", "set", "exit-2", "--name", "nodexyz", "--json"])
        assert needs_yes.exit_code == 2

        applied = runner.invoke(
            app, ["node", "set", "exit-2", "--name", "nodexyz", "--country", "FI", "--yes", "--json"]
        )
        assert applied.exit_code == 0, applied.output
        app_env = json.loads(applied.stdout)
        assert app_env["status"] == "changed"
        assert app_env["data"]["display_name"] == "nodexyz"
        assert app_env["data"]["settings"]["country"] == "FI"
        assert runtime.applied is not None
        applied_intent, review_hash = runtime.applied
        assert review_hash == "sha256:review"
        assert applied_intent.exits[1].name == "nodexyz"
        assert applied_intent.exits[1].region == "FI"

        unchanged = runner.invoke(app, ["node", "set", "exit-2", "--country", "DE", "--yes", "--json"])
        assert unchanged.exit_code == 0, unchanged.output
        unchanged_env = json.loads(unchanged.stdout)
        assert unchanged_env["status"] == "no_changes"


def test_node_set_syncs_server_title_when_it_tracked_ip_or_old_name(servers_file: Path) -> None:
    saved = ServerRegistry(servers_file)
    saved.add(ServerEntry(host="198.51.100.10", name="ctl", id="srv-a"))
    saved.add(ServerEntry(host="198.51.100.11", name="198.51.100.11", id="srv-b"))
    intent = _two_exit_intent()
    cluster = ClusterConfig(topology_intent=intent)
    runtime = _FakeRuntime()

    with (
        patch("meridian.commands.node_set.load_topology_cluster", return_value=cluster),
        patch("meridian.setup.runtime.SetupRuntime", return_value=runtime),
    ):
        run_node_set("exit-2", name="nodexyz", yes=True)

    reloaded = ServerRegistry(servers_file).find("198.51.100.11")
    assert reloaded is not None
    assert reloaded.name == "nodexyz"


def test_node_set_sni_preflight_and_warp_override_note(
    registry: ServerRegistry, capsys: pytest.CaptureFixture[str]
) -> None:
    intent = _intent()
    exits = [
        exit_.model_copy(
            update={
                "warp": True,
                "egress_overrides": [
                    EgressOverrideIntent(id="ai", match="domain", values=["openai.com"], action="warp")
                ],
            }
        )
        if exit_.id == "exit-b"
        else exit_
        for exit_ in intent.exits
    ]
    cluster = ClusterConfig(topology_intent=intent.model_copy(update={"exits": exits}))
    runtime = _FakeRuntime()
    probed: list[str] = []

    def connect(entry: ServerEntry) -> MagicMock:
        conn = MagicMock()
        conn.host = entry.host
        return conn

    def reach(conn: MagicMock, candidates: tuple[str, ...]) -> list[str]:
        probed.append(conn.host)
        return list(candidates)

    with (
        patch("meridian.commands.node_set.load_topology_cluster", return_value=cluster),
        patch("meridian.setup.runtime.SetupRuntime", return_value=runtime),
        patch("meridian.resolve.connection_for_entry", side_effect=connect),
        patch("meridian.diagnostics.preflight.reachable_reality_targets", side_effect=reach),
        patch(
            "meridian.diagnostics.camouflage.own_hostname",
            return_value=OwnHostname("here", ("198.51.100.11",)),
        ),
    ):
        # Refused camouflage fails before SSH.
        with pytest.raises(typer.Exit) as exc:
            run_node_set("exit-b", sni="www.apple.com", yes=True)
        assert exc.value.exit_code == 2
        assert probed == []

        # Valid SNI + --no-warp checks reachability and prints WARP override advisory note.
        run_node_set("exit-b", sni="dl.google.com", warp=False, yes=True)
        assert "198.51.100.12" in probed
        assert runtime.applied is not None
        updated_b = next(item for item in runtime.applied[0].exits if item.id == "exit-b")
        assert updated_b.warp is False
        assert updated_b.needs_warp is True
        assert next(p for p in updated_b.paths if p.protocol == "reality").reality_sni == "dl.google.com"
        err = capsys.readouterr().err
        assert "WARP stays enabled on this exit" in err


def test_node_add_rerun_renames_existing_exit_issue_167(servers_file: Path) -> None:
    saved = ServerRegistry(servers_file)
    saved.add(ServerEntry(host="198.51.100.10", name="ctl", id="srv-a"))
    saved.add(ServerEntry(host="198.51.100.11", name="198.51.100.11", id="srv-b"))
    intent = _two_exit_intent()
    cluster = ClusterConfig(topology_intent=intent)
    applied_intents: list[SetupIntent] = []

    def fake_apply(
        _cluster: object,
        _registry: object,
        updated: SetupIntent,
        **_kwargs: object,
    ) -> ResourceExecutionResult:
        applied_intents.append(updated)
        return ResourceExecutionResult(plan_hash="sha256:plan", generation=2)

    resolved = SimpleNamespace(
        ip="198.51.100.11",
        user="root",
        port=22,
        machine_id="",
        conn=MagicMock(),
    )

    with (
        patch("meridian.commands.node.load_topology_cluster", return_value=cluster),
        patch("meridian.commands.resolve.ensure_server_connection", return_value=resolved),
        patch("meridian.commands.node.apply_reviewed_intent", side_effect=fake_apply),
    ):
        run_add("198.51.100.11", domain="mydomain.tld", name="nodexyz", yes=True)

    assert len(applied_intents) == 1
    assert applied_intents[0].exits[1].id == "exit-2"
    assert applied_intents[0].exits[1].name == "nodexyz"
    assert applied_intents[0].exits[1].display_name == "nodexyz"

    # Re-running without --name keeps the existing exit untouched when saved server title differs from exit.id.
    finland_saved = ServerRegistry(servers_file)
    finland_saved.add(ServerEntry(host="198.51.100.12", name="finland", id="srv-c"))
    finland_intent = add_exit_to_intent(
        intent,
        server_ref="srv-c",
        title="finland",
        reality_sni="www.google.com",
        address="198.51.100.12",
    )
    applied_intents.clear()
    resolved_fi = SimpleNamespace(ip="198.51.100.12", user="root", port=22, machine_id="", conn=MagicMock())
    with (
        patch(
            "meridian.commands.node.load_topology_cluster", return_value=ClusterConfig(topology_intent=finland_intent)
        ),
        patch("meridian.commands.resolve.ensure_server_connection", return_value=resolved_fi),
        patch("meridian.commands.node.apply_reviewed_intent", side_effect=fake_apply),
    ):
        run_add("198.51.100.12", yes=True)

    assert len(applied_intents) == 1
    assert applied_intents[0].exits[2].id == "exit-finland"
    assert applied_intents[0].exits[2].name == ""


def test_node_add_rerun_renames_when_server_profile_already_has_name(servers_file: Path) -> None:
    # A pre-4.0.1 `node add --name nodexyz` saved the name into servers.json while leaving
    # the exit's display_name as `exit-2`. Re-running with `--name nodexyz` must still update it.
    saved = ServerRegistry(servers_file)
    saved.add(ServerEntry(host="198.51.100.10", name="ctl", id="srv-a"))
    saved.add(ServerEntry(host="198.51.100.11", name="nodexyz", id="srv-b"))
    intent = _two_exit_intent()
    cluster = ClusterConfig(topology_intent=intent)
    applied_intents: list[SetupIntent] = []

    def fake_apply(
        _cluster: object,
        _registry: object,
        updated: SetupIntent,
        **_kwargs: object,
    ) -> ResourceExecutionResult:
        applied_intents.append(updated)
        return ResourceExecutionResult(plan_hash="sha256:plan", generation=2)

    resolved = SimpleNamespace(
        ip="198.51.100.11",
        user="root",
        port=22,
        machine_id="",
        conn=MagicMock(),
    )

    with (
        patch("meridian.commands.node.load_topology_cluster", return_value=cluster),
        patch("meridian.commands.resolve.ensure_server_connection", return_value=resolved),
        patch("meridian.commands.node.apply_reviewed_intent", side_effect=fake_apply),
    ):
        run_add("198.51.100.11", domain="mydomain.tld", name="nodexyz", yes=True)

    assert len(applied_intents) == 1
    assert applied_intents[0].exits[1].id == "exit-2"
    assert applied_intents[0].exits[1].name == "nodexyz"
    assert applied_intents[0].exits[1].display_name == "nodexyz"


def test_fleet_view_surfaces_exit_display_name(tmp_path: Path) -> None:
    from meridian.control.models import NodeSpec, RevisionResult
    from meridian.control.service import ControlService
    from meridian.control.tokens import Caller
    from meridian.control.ui_views import fleet_view
    from meridian.service_fence import RevisionDraft
    from tests.support.control_service import FLEET_ID

    service = ControlService(tmp_path / "control.db", fleet_id=FLEET_ID, version="4.0.0")
    service.put_node_spec("exit-2", NodeSpec(resources=[]))
    renamed = update_exit_in_intent(_two_exit_intent(), "exit-2", name="nodexyz")
    draft = RevisionDraft.from_intent(renamed, plan_hash="a" * 64, review_hash="b" * 64)
    caller = Caller(token_id=None, scope="admin")
    rev = service.revisions.propose(draft.proposal(), caller=caller)
    service.revisions.approve(rev.number, caller=caller)
    service.revisions.record_result(rev.number, RevisionResult(status="applied"))

    fleet = fleet_view(service)
    server = next(item for item in fleet.servers if item.node_id == "exit-2")
    assert server.name == "nodexyz"
    assert server.role == "exit"


def test_block_bittorrent_roundtrips_intent_compiler_and_node_set_cli(servers_file: Path) -> None:
    from meridian.compiler import compile_topology
    from meridian.compiler.models import NodeWorkloadPayload

    saved = ServerRegistry(servers_file)
    saved.add(ServerEntry(host="198.51.100.10", name="ctl", id="srv-a"))
    saved.add(ServerEntry(host="198.51.100.11", name="edge", id="srv-b"))
    intent = _two_exit_intent()

    # False default is omitted from serialized intent so existing plan hashes stay stable.
    assert "block_bittorrent" not in intent.exits[1].model_dump(mode="json")

    enabled = update_exit_in_intent(intent, "exit-2", block_bittorrent=True)
    assert enabled.exits[1].block_bittorrent is True
    assert SetupDraft.from_intent(enabled).to_intent().exits[1].block_bittorrent is True

    plan = compile_topology(enabled)
    workloads = {
        resource.payload.workload_ref: resource.payload
        for resource in plan.resources
        if isinstance(resource.payload, NodeWorkloadPayload)
    }
    assert workloads["main"].profile.block_bittorrent is False
    assert workloads["exit-2"].profile.block_bittorrent is True

    disabled = update_exit_in_intent(enabled, "exit-2", block_bittorrent=False)
    assert disabled.exits[1].block_bittorrent is False
    assert "block_bittorrent" not in disabled.exits[1].model_dump(mode="json")

    cluster = ClusterConfig(topology_intent=intent)
    runtime = _FakeRuntime()
    with (
        patch("meridian.commands.node_set.load_topology_cluster", return_value=cluster),
        patch("meridian.commands.node_set.profile_review_needed", return_value=False),
        patch("meridian.setup.runtime.SetupRuntime", return_value=runtime),
    ):
        res = runner.invoke(app, ["node", "set", "exit-2", "--block-bittorrent", "--yes", "--json"])
        assert res.exit_code == 0, res.output
        env = json.loads(res.stdout)
        assert env["status"] == "changed"
        assert env["data"]["settings"]["block_bittorrent"] is True
        assert runtime.applied is not None
        assert runtime.applied[0].exits[1].block_bittorrent is True

        cluster_on = ClusterConfig(topology_intent=runtime.applied[0])
    with (
        patch("meridian.commands.node_set.load_topology_cluster", return_value=cluster_on),
        patch("meridian.commands.node_set.profile_review_needed", return_value=False),
        patch("meridian.setup.runtime.SetupRuntime", return_value=runtime),
    ):
        off = runner.invoke(app, ["node", "set", "exit-2", "--no-block-bittorrent", "--yes", "--json"])
        assert off.exit_code == 0, off.output
        off_env = json.loads(off.stdout)
        assert off_env["status"] == "changed"
        assert off_env["data"]["settings"]["block_bittorrent"] is False


def test_egress_address_validation_compiler_preflight_and_node_set_cli(
    servers_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from meridian.compiler import compile_topology
    from meridian.compiler.models import NodeWorkloadPayload, ServerBaselinePayload
    from meridian.ssh import CommandResult

    saved = ServerRegistry(servers_file)
    saved.add(ServerEntry(host="198.51.100.10", name="ctl", id="srv-a"))
    saved.add(ServerEntry(host="198.51.100.11", name="edge", id="srv-b"))
    intent = _two_exit_intent()

    # Empty default is omitted from serialized intent and baseline payloads.
    assert "egress_address" not in intent.exits[1].model_dump(mode="json")

    # Reject loopback, unspecified, link-local, and invalid strings.
    for bad in ("127.0.0.1", "0.0.0.0", "::1", "fe80::1", "not-an-ip"):
        with pytest.raises(ValueError):
            update_exit_in_intent(intent, "exit-2", egress_address=bad)

    # Canonicalizes IPv6 spelling and survives SetupDraft + compiler into both workload and baseline.
    updated = update_exit_in_intent(intent, "exit-2", egress_address="2001:0DB8:0:0::2")
    assert updated.exits[1].egress_address == "2001:db8::2"
    assert SetupDraft.from_intent(updated).to_intent().exits[1].egress_address == "2001:db8::2"

    plan = compile_topology(updated)
    workloads = {
        resource.payload.workload_ref: resource.payload
        for resource in plan.resources
        if isinstance(resource.payload, NodeWorkloadPayload)
    }
    baselines = {
        resource.payload.server_ref: resource.payload
        for resource in plan.resources
        if isinstance(resource.payload, ServerBaselinePayload)
    }
    assert workloads["exit-2"].profile.egress_address == "2001:db8::2"
    assert baselines["srv-b"].required_addresses == ["2001:db8::2"]
    assert baselines["srv-a"].required_addresses == []
    assert "required_addresses" not in baselines["srv-a"].model_dump(mode="json")

    # Mutually exclusive flags fail with user exit code 2.
    cluster = ClusterConfig(topology_intent=intent)
    runtime = _FakeRuntime()
    with (
        patch("meridian.commands.node_set.load_topology_cluster", return_value=cluster),
        patch("meridian.commands.node_set.profile_review_needed", return_value=False),
        patch("meridian.setup.runtime.SetupRuntime", return_value=runtime),
    ):
        both = runner.invoke(
            app, ["node", "set", "exit-2", "--egress-address", "198.51.100.20", "--no-egress-address", "--yes"]
        )
        assert both.exit_code == 2

        # Dry-run succeeds locally without SSH and prints WARP advisory when --warp is also enabled.
        dry = runner.invoke(
            app,
            ["node", "set", "exit-2", "--egress-address", "198.51.100.20", "--warp", "--dry-run"],
        )
        assert dry.exit_code == 0, dry.output
        assert "only applies to the direct outbound" in dry.output

    # Apply checks host interfaces over SSH: missing IP fails before apply; assigned IP succeeds.
    missing_conn = MagicMock()
    missing_conn.run.return_value = CommandResult(
        args="ip -o addr show",
        returncode=0,
        stdout="2: eth0    inet 198.51.100.11/24 scope global eth0\n",
        stderr="",
    )
    with (
        patch("meridian.commands.node_set.load_topology_cluster", return_value=cluster),
        patch("meridian.commands.node_set.profile_review_needed", return_value=False),
        patch("meridian.setup.runtime.SetupRuntime", return_value=runtime),
        patch("meridian.resolve.connection_for_entry", return_value=missing_conn),
    ):
        with pytest.raises(typer.Exit) as exc:
            run_node_set("exit-2", egress_address="198.51.100.20", yes=True)
        assert exc.value.exit_code == 2
        assert runtime.applied is None
        assert "not assigned to any interface" in capsys.readouterr().err

    present_conn = MagicMock()
    present_conn.run.return_value = CommandResult(
        args="ip -o addr show",
        returncode=0,
        stdout=(
            "2: eth0    inet 198.51.100.11/24 scope global eth0\n2: eth0    inet 198.51.100.20/32 scope global eth0\n"
        ),
        stderr="",
    )
    with (
        patch("meridian.commands.node_set.load_topology_cluster", return_value=cluster),
        patch("meridian.commands.node_set.profile_review_needed", return_value=False),
        patch("meridian.setup.runtime.SetupRuntime", return_value=runtime),
        patch("meridian.resolve.connection_for_entry", return_value=present_conn),
    ):
        res = runner.invoke(app, ["node", "set", "exit-2", "--egress-address", "198.51.100.20", "--yes", "--json"])
        assert res.exit_code == 0, res.output
        env = json.loads(res.stdout)
        assert env["status"] == "changed"
        assert env["data"]["settings"]["egress_address"] == "198.51.100.20"
        assert runtime.applied is not None
        assert runtime.applied[0].exits[1].egress_address == "198.51.100.20"
        cluster_with_egress = ClusterConfig(topology_intent=runtime.applied[0])

    # --no-egress-address clears it without needing interface inspection.
    with (
        patch("meridian.commands.node_set.load_topology_cluster", return_value=cluster_with_egress),
        patch("meridian.commands.node_set.profile_review_needed", return_value=False),
        patch("meridian.setup.runtime.SetupRuntime", return_value=runtime),
    ):
        cleared = runner.invoke(app, ["node", "set", "exit-2", "--no-egress-address", "--yes", "--json"])
        assert cleared.exit_code == 0, cleared.output
        cleared_env = json.loads(cleared.stdout)
        assert cleared_env["status"] == "changed"
        assert cleared_env["data"]["settings"]["egress_address"] == ""
