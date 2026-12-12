"""`meridian route add|list|remove` are exit intent edits plus a reviewed apply."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest
import typer

from meridian.cluster import ClusterConfig
from meridian.commands.route import run_add, run_list, run_remove
from meridian.console import set_json_mode
from meridian.core.topology import (
    EgressOverrideIntent,
    SetupIntent,
)
from meridian.reconciler.resources import ResourceExecutionResult
from meridian.servers import ServerEntry, ServerRegistry
from tests.support.topology import single_exit_intent


class _Runtime:
    def __init__(self, result: ResourceExecutionResult) -> None:
        self.result = result
        self.applied: list[SetupIntent] = []

    def apply_intent(self, intent: SetupIntent, *, expected_plan_hash: str | None = None) -> ResourceExecutionResult:
        self.applied.append(intent)
        return self.result


@pytest.fixture
def registry(servers_file: Path) -> ServerRegistry:
    saved = ServerRegistry(servers_file)
    saved.add(ServerEntry(host="198.51.100.11", name="exit-host", id="srv-exit"))
    return saved


@pytest.fixture(autouse=True)
def _json_off():
    yield
    set_json_mode(False)


def _intent(overrides: list[EgressOverrideIntent] | None = None) -> SetupIntent:
    return single_exit_intent(control="srv-exit", exit_fields={"egress_overrides": overrides or []})


def _run(call, intent: SetupIntent, runtime: _Runtime | None = None, **patches) -> int:
    cluster = ClusterConfig(topology_intent=intent)
    runtime = runtime or _Runtime(ResourceExecutionResult(plan_hash="sha256:plan", generation=2))
    with (
        patch("meridian.commands.route.load_topology_cluster", return_value=cluster),
        patch("meridian.setup.runtime.SetupRuntime", return_value=runtime),
        patch("meridian.commands.route.confirm", return_value=patches.get("confirmed", True)),
    ):
        try:
            call()
        except typer.Exit as exc:
            return int(exc.exit_code)
    return 0


_AI = EgressOverrideIntent(id="ai", match="domain", values=["example.com"], action="warp")


def test_add_by_saved_server_name_applies_the_edited_exit(registry: ServerRegistry) -> None:
    runtime = _Runtime(ResourceExecutionResult(plan_hash="sha256:plan", generation=2))

    assert _run(lambda: run_add("exit-host", ["Example.com"], "warp", "ai"), _intent(), runtime) == 0

    (applied,) = runtime.applied
    assert applied.exits[0].egress_overrides == [_AI]


def test_add_json_envelope_carries_the_new_override(
    registry: ServerRegistry, capsys: pytest.CaptureFixture[str]
) -> None:
    set_json_mode(True)

    assert _run(lambda: run_add("exit-a", ["geosite:netflix"], "direct", yes=True), _intent()) == 0

    envelope = json.loads(capsys.readouterr().out)
    assert envelope["command"] == "route.add"
    assert envelope["data"] == {
        "exit": "exit-a",
        "override": {"id": "direct", "match": "geosite", "values": ["netflix"], "action": "direct"},
    }


def test_declined_add_changes_nothing(registry: ServerRegistry) -> None:
    runtime = _Runtime(ResourceExecutionResult(plan_hash="sha256:plan", generation=2))

    assert _run(lambda: run_add("exit-a", ["example.com"], "warp"), _intent(), runtime, confirmed=False) == 1
    assert runtime.applied == []


def test_json_add_requires_yes(registry: ServerRegistry) -> None:
    set_json_mode(True)
    runtime = _Runtime(ResourceExecutionResult(plan_hash="sha256:plan", generation=2))

    assert _run(lambda: run_add("exit-a", ["example.com"], "warp"), _intent(), runtime) == 2
    assert runtime.applied == []
    assert _run(lambda: run_add("exit-a", ["example.com"], "warp", yes=True), _intent(), runtime) == 0


def test_unknown_via_and_unknown_exit_fail_before_apply(registry: ServerRegistry) -> None:
    runtime = _Runtime(ResourceExecutionResult(plan_hash="sha256:plan", generation=2))

    assert _run(lambda: run_add("exit-a", ["example.com"], "tor"), _intent(), runtime) == 2
    assert _run(lambda: run_add("exit-z", ["example.com"], "warp"), _intent(), runtime) == 2
    assert runtime.applied == []


def test_failed_apply_is_a_system_failure(registry: ServerRegistry) -> None:
    failed = _Runtime(
        ResourceExecutionResult(plan_hash="sha256:plan", generation=2, retirement_errors=["profile: panel down"])
    )

    assert _run(lambda: run_add("exit-a", ["example.com"], "block"), _intent(), failed) == 3


def test_list_json_reports_every_exit_in_order(registry: ServerRegistry, capsys: pytest.CaptureFixture[str]) -> None:
    set_json_mode(True)

    assert _run(lambda: run_list(), _intent([_AI])) == 0

    data = json.loads(capsys.readouterr().out)["data"]
    assert data == {
        "exits": [
            {
                "exit": "exit-a",
                "warp": False,
                "overrides": [{"id": "ai", "match": "domain", "values": ["example.com"], "action": "warp"}],
            }
        ]
    }


def test_remove_applies_without_the_override(registry: ServerRegistry) -> None:
    runtime = _Runtime(ResourceExecutionResult(plan_hash="sha256:plan", generation=2))

    assert _run(lambda: run_remove("198.51.100.11", "ai"), _intent([_AI]), runtime) == 0

    assert runtime.applied[0].exits[0].egress_overrides == []


def test_declined_removal_changes_nothing(registry: ServerRegistry) -> None:
    runtime = _Runtime(ResourceExecutionResult(plan_hash="sha256:plan", generation=2))

    assert _run(lambda: run_remove("exit-a", "ai"), _intent([_AI]), runtime, confirmed=False) == 1
    assert runtime.applied == []


def test_json_removal_requires_yes(registry: ServerRegistry) -> None:
    set_json_mode(True)
    runtime = _Runtime(ResourceExecutionResult(plan_hash="sha256:plan", generation=2))

    assert _run(lambda: run_remove("exit-a", "ai"), _intent([_AI]), runtime) == 2
    assert _run(lambda: run_remove("exit-a", "ai", yes=True), _intent([_AI]), runtime) == 0


def test_ai_preset_is_one_warp_route_named_ai(registry: ServerRegistry) -> None:
    runtime = _Runtime(ResourceExecutionResult(plan_hash="sha256:plan", generation=2))

    assert _run(lambda: run_add("exit-a", [], "", preset="AI"), _intent(), runtime) == 0

    (override,) = runtime.applied[0].exits[0].egress_overrides
    assert (override.id, override.match, override.action) == ("ai", "geosite", "warp")
    assert {"category-ai-!cn", "openai", "anthropic"} <= set(override.values)


def test_ai_preset_keeps_an_explicit_via_and_name(registry: ServerRegistry) -> None:
    runtime = _Runtime(ResourceExecutionResult(plan_hash="sha256:plan", generation=2))

    assert _run(lambda: run_add("exit-a", [], "direct", "llm", preset="ai"), _intent(), runtime) == 0

    (override,) = runtime.applied[0].exits[0].egress_overrides
    assert (override.id, override.action) == ("llm", "direct")


@pytest.mark.parametrize(
    ("values", "via", "preset"),
    [
        (["example.com"], "warp", "ai"),
        ([], "warp", "games"),
        ([], "warp", ""),
        (["example.com"], "", ""),
    ],
    ids=["preset-plus-values", "unknown-preset", "no-values", "no-via"],
)
def test_bad_preset_or_missing_input_fails_before_apply(
    registry: ServerRegistry, values: list[str], via: str, preset: str
) -> None:
    runtime = _Runtime(ResourceExecutionResult(plan_hash="sha256:plan", generation=2))

    assert _run(lambda: run_add("exit-a", values, via, preset=preset), _intent(), runtime) == 2
    assert runtime.applied == []
