"""Regression tests for stale prior-revision failures in NodeWorkloadDriver.apply."""

from __future__ import annotations

from pathlib import Path
from types import TracebackType

import pytest

from meridian.cluster import ClusterConfig
from meridian.compiler import compile_topology
from meridian.control.models import NodeSpec, NodeStatus
from meridian.control.service import ControlService
from meridian.core.agent_protocol import (
    NodeHealth,
    NodeStateRef,
    NodeVersions,
    ObservedStateReport,
    ResourceError,
    ResourceObservation,
)
from meridian.core.agent_types import canonical_sha256
from meridian.reconciler.meridian_drivers import MeridianDriverContext, NodeWorkloadDriver
from meridian.reconciler.resources import ResourceReconcileError, build_resource_actions
from meridian.reconciler.workloads import LocalRealityKeyFactory, WorkloadStateManager
from meridian.setup.single_server import single_server_intent
from tests.provision.conftest import MockConnection


class _FakeControlClient:
    def __init__(self, initial: NodeStatus, polls: list[NodeStatus]) -> None:
        self._initial = initial
        self._polls = list(polls)

    def __enter__(self) -> _FakeControlClient:
        return self

    def __exit__(self, *args: type[BaseException] | BaseException | TracebackType | None) -> None:
        return None

    def put_node(self, node_id: str, spec: NodeSpec) -> NodeStatus:
        return self._initial

    def node(self, node_id: str) -> NodeStatus | None:
        return self._polls.pop(0) if len(self._polls) > 1 else self._polls[0]


def _make_driver(initial: NodeStatus, polls: list[NodeStatus]) -> tuple[NodeWorkloadDriver, object]:
    intent = single_server_intent(None, server_ref="srv-a", address="198.51.100.10")
    plan = compile_topology(intent)
    actions = build_resource_actions(plan, generation=1)
    action = next(item for item in actions if item.resource.logical_id == "workload:main")
    conn = MockConnection().when("uname -m", stdout="aarch64\n")
    cluster = ClusterConfig()
    client = _FakeControlClient(initial, polls)
    ctx = MeridianDriverContext(
        plan=plan,
        cluster=cluster,
        client=lambda: client,  # type: ignore[arg-type,return-value]
        workloads=WorkloadStateManager(cluster, key_factory=LocalRealityKeyFactory(), persist=lambda _: None),
        connection_for=lambda _ref: conn,
        server_addresses={"srv-a": "198.51.100.10"},
        agent_binary=lambda _arch: (_ for _ in ()).throw(AssertionError("unexpected agent_binary")),
        persist=lambda _: None,
        sleep=lambda _: None,
    )
    return NodeWorkloadDriver(ctx), action


def test_node_status_tracks_reported_target_across_spec_replacement(tmp_path: Path) -> None:
    """Replacing a node's spec (e.g., x86_64 -> aarch64 during restore) makes an earlier failure report stale."""
    service = ControlService(tmp_path / "control.db", fleet_id="0f8fad5b-d9cb-469f-a165-70867728950e", version="4.0.0")
    try:
        spec_v1 = NodeSpec(resources=[])
        first = service.put_node_spec("main", spec_v1)
        assert first.revision == 1
        assert first.sha256 is not None

        failed_report = ObservedStateReport(
            fleet_id="0f8fad5b-d9cb-469f-a165-70867728950e",
            node_id="main",
            applied=None,
            target=NodeStateRef(fleet_epoch=first.fleet_epoch, revision=first.revision, sha256=first.sha256),
            resources=[
                ResourceObservation(
                    id="core-config",
                    kind="xray_config",
                    status="failed",
                    applied_sha256=None,
                    changed_at="2026-12-13T03:00:00Z",
                    error=ResourceError(
                        code="validation_failed",
                        message="cannot run xray: Exec format error",
                        retryable=False,
                    ),
                )
            ],
            health=NodeHealth(
                status="degraded",
                uptime_seconds=60,
                load1_milli=10,
                memory_available_bytes=512_000_000,
                disk_free_bytes=10_000_000_000,
                checks=[],
            ),
            versions=NodeVersions(
                agent="0.2.20",
                xray=None,
                realm=None,
                nginx=None,
                os_id="ubuntu",
                os_version="24.04",
                kernel="6.8.0",
            ),
            observed_at="2026-12-13T03:00:00Z",
        )
        service.report("main", failed_report, failed_report.model_dump(mode="json"))

        during_v1 = service.node_status("main")
        assert during_v1.failed == ["core-config"]
        assert during_v1.reported is not None
        assert during_v1.reported.revision == 1
        assert during_v1.reported_current is True

        spec_v2 = NodeSpec.model_validate(
            {
                "resources": [
                    {
                        "id": "marker",
                        "kind": "file",
                        "depends_on": [],
                        "path": "/etc/netagent/marker.txt",
                        "mode": "0644",
                        "owner": "root",
                        "group": "root",
                        "size": 1,
                        "sha256": "6b86b273ff34fce19d6b804eff5a3f5747ada4eaa22f1d49c01e52ddb7875b4b",
                        "content_b64": "MQ==",
                        "sensitive": False,
                    }
                ]
            }
        )
        after_v2 = service.put_node_spec("main", spec_v2)
        assert after_v2.revision == 2
        assert after_v2.failed == ["core-config"]
        assert after_v2.reported_current is False
    finally:
        service.close()


def test_workload_driver_waits_past_stale_prior_revision_failure_then_converges() -> None:
    """NodeWorkloadDriver.apply waits for the agent to evaluate the new revision instead of aborting on old failure."""
    stale_ref = NodeStateRef(fleet_epoch=2, revision=2, sha256="a" * 64)
    new_sha = canonical_sha256({"rev": 3})
    new_ref = NodeStateRef(fleet_epoch=2, revision=3, sha256=new_sha)
    stale_status = NodeStatus(
        node_id="main",
        fleet_epoch=2,
        revision=3,
        sha256=new_sha,
        spec_sha256=new_sha,
        applied=None,
        reported=stale_ref,
        last_seen_at="2026-12-13T03:00:00Z",
        agent_version="0.2.20",
        failed=["core-config"],
        errors=["core-config: cannot run xray: Exec format error (os error 8)"],
    )
    converged_status = stale_status.model_copy(
        update={"applied": new_ref, "reported": new_ref, "failed": [], "errors": []}
    )

    driver, action = _make_driver(stale_status, [stale_status, converged_status])
    receipt = driver.apply(action, None)  # type: ignore[arg-type]
    assert receipt.remote_id == "main"


def test_workload_driver_still_fails_fast_when_current_revision_fails() -> None:
    """A failure reported for the current revision still fails immediately without waiting for timeout."""
    new_sha = canonical_sha256({"rev": 3})
    current_ref = NodeStateRef(fleet_epoch=2, revision=3, sha256=new_sha)
    failed_current = NodeStatus(
        node_id="main",
        fleet_epoch=2,
        revision=3,
        sha256=new_sha,
        spec_sha256=new_sha,
        applied=None,
        reported=current_ref,
        last_seen_at="2026-12-13T03:00:00Z",
        agent_version="0.2.20",
        failed=["core-config"],
        errors=["core-config: invalid config"],
    )

    driver, action = _make_driver(failed_current, [failed_current])
    with pytest.raises(ResourceReconcileError, match="core-config: invalid config"):
        driver.apply(action, None)  # type: ignore[arg-type]
