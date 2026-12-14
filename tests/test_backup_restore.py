"""`meridian restore`: a snapshot becomes the control service on a new server, checkpointed and resumable."""

from __future__ import annotations

import hashlib
import socket
import threading
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from meridian import __version__, config
from meridian.backup import BackupError
from meridian.backup import restore as restore_steps
from meridian.backup.keys import load_device_key
from meridian.backup.pull import pull_snapshot
from meridian.backup.restore import ControlRestorer, RestoreSource, hand_fence_to_service, upload_database
from meridian.cluster import ClusterConfig, PanelConfig
from meridian.control.client import ControlClient
from meridian.control.enrollment import token_sha256
from meridian.control.server import ControlServer
from meridian.control.service import ControlService
from meridian.control.snapshot import decrypt_snapshot
from meridian.core.people_seeds import PeopleAdoption
from meridian.core.topology import SetupIntent
from meridian.reconciler.fence import FleetFenceError, LocalFenceView
from meridian.servers import ServerEntry, ServerRegistry
from meridian.service_fence import ControlServiceFence
from meridian.setup.control_service import service_base_url as panel_base_url
from meridian.setup.single_server import single_server_intent
from meridian.state_fence import SERVICE_HOLDER
from tests.support.control_service import ADMIN_TOKEN, FLEET_ID, serve_control
from tests.support.fence_host import FenceHost
from tests.support.mock_connection import MockConnection

OLD, NEW = "198.51.100.12", "198.51.100.13"
SECRET_PATH, SUB_PATH = "a1b2c3d4e5f6a7b8c9d0e1f2", "connect7f3a9b2c"


@dataclass
class NewServer:
    """The new control server: uploads land in a directory, the 'bootstrap' serves them on loopback."""

    root: Path
    uploads: int = 0
    fence_marks: list[Any] = field(default_factory=list)
    applies: list[SetupIntent] = field(default_factory=list)
    fail_apply: bool = False
    server: ControlServer | None = None

    def upload(self, conn: Any, path: Path, sha256: str, *, fleet_id: str) -> None:
        self.uploads += 1
        (self.root / "control.db").write_bytes(path.read_bytes())

    def install(self, plan: Any, cluster: ClusterConfig, entry: ServerEntry, conn: Any) -> None:
        assert cluster.panel.server_ip == entry.host == NEW
        service = ControlService(self.root / "control.db", fleet_id=FLEET_ID, version=__version__)
        self.server = ControlServer(("127.0.0.1", 0), service, token_sha256(cluster.panel.api_token))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        cluster.panel.url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def apply(self, cluster: ClusterConfig, intent: SetupIntent, before_retirement: Callable[[], None] | None) -> None:
        if self.fail_apply:
            self.fail_apply = False
            raise BackupError("apply failed")
        if before_retirement:
            before_retirement()
        self.applies.append(intent)

    def close(self) -> None:
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()


@pytest.fixture
def new_server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[NewServer]:
    root = tmp_path / "new-server"
    root.mkdir()
    server = NewServer(root)
    monkeypatch.setattr(restore_steps, "upload_database", server.upload)
    monkeypatch.setattr(restore_steps, "hand_fence_to_service", lambda conn, cluster: server.fence_marks.append(conn))
    monkeypatch.setattr(restore_steps, "install_service", server.install)
    monkeypatch.setattr(restore_steps, "ssh_answers", lambda entry: False)
    yield server
    server.close()


def _intent(control_domain: str = "") -> SetupIntent:
    intent = single_server_intent(None, server_ref="srv-a", address=OLD)
    return intent.model_copy(
        update={
            "access": intent.access.model_copy(update={"users": ["alice", "bob"]}),
            "control": intent.control.model_copy(update={"public_hostname": control_domain}),
        }
    )


@pytest.fixture
def fleet(tmp_home: Path, tmp_path: Path) -> Iterator[tuple[ClusterConfig, Path]]:
    """A service fleet with a pulled snapshot, whose control server then went dark."""
    with serve_control(tmp_path / "old-server") as url:
        with ControlClient(url, ADMIN_TOKEN) as client:
            client.put_user("alice")
            client.put_user("bob")
            client.put_user("carol")  # added in the web panel: the service knows her, cluster.yml does not
        cluster = ClusterConfig(
            panel=PanelConfig(
                url=url, api_token=ADMIN_TOKEN, server_ip=OLD, secret_path=SECRET_PATH, sub_path=SUB_PATH
            ),
            topology_intent=_intent(),
            fleet_id=FLEET_ID,
            active_generation=2,
        )
        cluster.save()
        registry = ServerRegistry(config.SERVER_PROFILES_FILE)
        registry.add(ServerEntry(host=OLD, name="old", id="srv-a", auth_state="validated"))
        registry.add(ServerEntry(host=NEW, name="new", id="srv-b", auth_state="validated"))
        pulled = pull_snapshot(ClusterConfig.load())
    cluster = ClusterConfig.load()
    cluster.panel.url = panel_base_url(OLD, "", SECRET_PATH).rstrip("/")
    cluster.save()
    yield cluster, pulled.path


def _source(path: Path) -> RestoreSource:
    key = load_device_key()
    assert key is not None
    return RestoreSource(path, decrypt_snapshot(path.read_bytes(), [key.secret]))


def _restorer(cluster: ClusterConfig) -> tuple[ControlRestorer, ServerEntry]:
    registry = ServerRegistry(config.SERVER_PROFILES_FILE)
    target = registry.find("srv-b")
    assert target is not None
    return ControlRestorer(cluster, registry, connection_builder=lambda entry: MockConnection()), target


def test_a_restore_rebuilds_the_service_at_the_next_epoch(
    fleet: tuple[ClusterConfig, Path], new_server: NewServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(restore_steps, "service_answers", lambda url, token: False)
    cluster, snapshot = fleet
    restorer, target = _restorer(cluster)

    review = restorer.review(target, _source(snapshot))
    outcome = restorer.run(review, new_server.apply)

    assert outcome.fleet_epoch == 2 and outcome.links_change
    assert review.moved_exits == tuple(exit_.id for exit_ in _intent().exits)
    saved = ClusterConfig.load()
    assert saved.control_restore is not None and saved.control_restore.step == "done"
    assert saved.topology_intent is not None and saved.topology_intent.control.server_ref == "srv-b"
    assert {exit_.server_ref for exit_ in saved.topology_intent.exits} == {"srv-b"}
    assert saved.panel.server_ip == NEW and saved.panel.api_token != ADMIN_TOKEN
    assert not (config.FLEET_HOME / "restore" / "control.db").exists()
    with ControlClient(saved.panel.url, saved.panel.api_token) as client:
        assert client.health().fleet_epoch == 2
        assert [user.username for user in client.list_users()] == ["alice", "bob", "carol"]
    with pytest.raises(Exception, match="refused the saved admin token"):
        ControlClient(saved.panel.url, ADMIN_TOKEN).health()
    assert [links.username for links in outcome.links] == ["alice", "bob", "carol"]
    assert all(links.subscription_url and OLD not in links.subscription_url for links in outcome.links)
    assert len(new_server.applies) == 1


def test_restore_finishes_people_through_the_restorers_checkpoint_writer(fleet, new_server, monkeypatch):
    from meridian.people_adoption import finish_people_adoption

    monkeypatch.setattr(restore_steps, "service_answers", lambda url, token: False)
    cluster, snapshot = fleet
    restorer, target = _restorer(cluster)
    saved = []

    def persist(state):
        saved.append(state.people_adoption)
        state.save()

    restorer._persist = persist

    def finish(state, *, persist):
        assert persist is restorer._persist
        state.people_adoption = PeopleAdoption(state="committed", users=["alice"])
        finish_people_adoption(state, persist=persist)

    monkeypatch.setattr("meridian.people_adoption.finish_people_adoption", finish)
    restorer.run(restorer.review(target, _source(snapshot)), new_server.apply)
    assert saved and cluster.people_adoption is None


def test_the_review_says_a_bare_ip_fleets_links_change_and_a_domain_fleets_do_not(
    fleet: tuple[ClusterConfig, Path], new_server: NewServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(restore_steps, "service_answers", lambda url, token: False)
    cluster, snapshot = fleet
    restorer, target = _restorer(cluster)
    assert restorer.review(target, _source(snapshot)).links_change

    cluster.topology_intent = _intent(control_domain="control.example.com")
    review = restorer.review(target, _source(snapshot))

    assert not review.links_change
    assert review.dns_names == ("control.example.com",)


def test_a_failed_apply_resumes_without_loading_the_state_again(
    fleet: tuple[ClusterConfig, Path], new_server: NewServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(restore_steps, "service_answers", lambda url, token: False)
    monkeypatch.setattr(restore_steps, "ssh_answers", lambda entry: True)
    retired: list[str] = []
    monkeypatch.setattr(
        restore_steps, "detach_control_ingress", lambda conn, fleet_id, digest: retired.append(f"{fleet_id}:{digest}")
    )
    monkeypatch.setattr(restore_steps, "retire_bootstrap_certificate", lambda conn, name: retired.append(name))
    cluster, snapshot = fleet
    restorer, target = _restorer(cluster)
    review = restorer.review(target, _source(snapshot))
    new_server.fail_apply = True

    with pytest.raises(BackupError, match="apply failed"):
        restorer.run(review, new_server.apply)
    assert ClusterConfig.load().control_restore.step == "installed"  # type: ignore[union-attr]
    assert retired == []

    resumed, target = _restorer(ClusterConfig.load())
    review = resumed.review(target, RestoreSource(snapshot, None))
    outcome = resumed.run(review, new_server.apply)

    assert review.resume_from == "installed"
    assert new_server.uploads == 1 and len(new_server.applies) == 1
    assert outcome.fleet_epoch == 2
    assert retired == [f"{FLEET_ID}:{token_sha256(ClusterConfig.load().panel.api_token)}", OLD]


def test_a_finished_restore_lets_the_next_one_start_fresh(
    fleet: tuple[ClusterConfig, Path], new_server: NewServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(restore_steps, "service_answers", lambda url, token: False)
    cluster, snapshot = fleet
    restorer, target = _restorer(cluster)
    restorer.run(restorer.review(target, _source(snapshot)), new_server.apply)

    assert restorer.in_progress is None


def test_an_old_service_that_still_answers_is_refused_without_force(
    fleet: tuple[ClusterConfig, Path], new_server: NewServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(restore_steps, "service_answers", lambda url, token: True)
    cluster, snapshot = fleet
    restorer, target = _restorer(cluster)

    with pytest.raises(BackupError, match="still answers"):
        restorer.review(target, _source(snapshot))
    assert restorer.review(target, _source(snapshot), force=True).target.id == "srv-b"


def test_a_snapshot_of_another_fleet_is_refused(
    fleet: tuple[ClusterConfig, Path], new_server: NewServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(restore_steps, "service_answers", lambda url, token: False)
    cluster, snapshot = fleet
    cluster.fleet_id = "0f1e2d3c-4b5a-4968-8776-655443322111"
    restorer, target = _restorer(cluster)

    with pytest.raises(BackupError, match="another fleet"):
        restorer.review(target, _source(snapshot))


def test_an_unfinished_restore_refuses_another_target(
    fleet: tuple[ClusterConfig, Path], new_server: NewServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(restore_steps, "service_answers", lambda url, token: False)
    cluster, snapshot = fleet
    restorer, target = _restorer(cluster)
    new_server.fail_apply = True
    with pytest.raises(BackupError):
        restorer.run(restorer.review(target, _source(snapshot)), new_server.apply)
    other = ServerEntry(host="198.51.100.14", id="srv-c")

    with pytest.raises(BackupError, match="unfinished"):
        restorer.review(other, RestoreSource(snapshot, None))


def test_the_old_servers_resources_are_forgotten_when_it_does_not_answer(
    fleet: tuple[ClusterConfig, Path], new_server: NewServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(restore_steps, "service_answers", lambda url, token: False)
    forgotten: list[str] = []
    monkeypatch.setattr(
        restore_steps, "forget_server", lambda cluster, retiring, server_ref: forgotten.append(server_ref) or []
    )
    cluster, snapshot = fleet
    restorer, target = _restorer(cluster)

    review = restorer.review(target, _source(snapshot))
    restorer.run(review, new_server.apply)

    assert not review.old_reachable and forgotten == ["srv-a"]


# -- loading the database onto the new server ---------------------------------------------------


def test_the_upload_stops_the_service_and_checks_what_arrived(tmp_path: Path) -> None:
    database = tmp_path / "control.db"
    database.write_bytes(b"SQLite format 3\x00 restored")
    digest = hashlib.sha256(database.read_bytes()).hexdigest()
    conn = MockConnection()
    conn.when("sha256sum", stdout=f"{digest}  /var/lib/ctld/control.db\n")

    upload_database(conn, database, digest, fleet_id=FLEET_ID)  # type: ignore[arg-type]

    stop = next(index for index, call in enumerate(conn.calls) if "systemctl stop ctld" in call)
    assert "control.db-wal" in conn.calls[stop]
    path, _data, options = conn.writes[0]
    assert path == "/var/lib/ctld/control.db" and options["mode"] == "600" and options["owner"] == "ctld:ctld"


def test_the_upload_refuses_a_server_running_another_fleet(tmp_path: Path) -> None:
    database = tmp_path / "control.db"
    database.write_bytes(b"x")
    conn = MockConnection()
    conn.when("/etc/ctld/config.json", stdout='{"fleet_id": "0f1e2d3c-4b5a-4968-8776-655443322111"}')

    with pytest.raises(BackupError, match="another fleet"):
        upload_database(conn, database, "0" * 64, fleet_id=FLEET_ID)  # type: ignore[arg-type]
    assert conn.writes == []


@pytest.mark.parametrize(
    ("result", "message"),
    [
        ({"rc": 255, "stderr": "Connection reset"}, "Could not read which fleet"),
        ({"stdout": "{not json"}, "unreadable"),
    ],
    ids=["unread", "malformed"],
)
def test_the_upload_refuses_a_server_whose_fleet_it_cannot_tell(
    tmp_path: Path, result: dict[str, Any], message: str
) -> None:
    database = tmp_path / "control.db"
    database.write_bytes(b"x")
    conn = MockConnection()
    conn.when("/etc/ctld/config.json", **result)

    with pytest.raises(BackupError, match=message):
        upload_database(conn, database, "0" * 64, fleet_id=FLEET_ID)  # type: ignore[arg-type]
    assert conn.writes == [] and not any("systemctl stop" in call for call in conn.calls)


def test_a_damaged_upload_is_refused(tmp_path: Path) -> None:
    database = tmp_path / "control.db"
    database.write_bytes(b"x")
    digest = hashlib.sha256(b"x").hexdigest()
    conn = MockConnection()
    conn.when("sha256sum", stdout=f"{'0' * 64}  /var/lib/ctld/control.db\n")

    with pytest.raises(BackupError, match="intact"):
        upload_database(conn, database, digest, fleet_id=FLEET_ID)  # type: ignore[arg-type]


def test_a_restored_server_keeps_its_fence_in_the_service_even_while_it_is_down() -> None:
    """A missing fence.json reads as a fleet whose service never came up, and apply would take the lease over SSH."""
    host = FenceHost()
    cluster = ClusterConfig(fleet_id=FLEET_ID, active_generation=9, active_plan_hash="e" * 64)

    hand_fence_to_service(host, cluster)  # type: ignore[arg-type]
    hand_fence_to_service(host, cluster)  # type: ignore[arg-type]

    assert host.swaps == 1
    assert host.record()["lease_holder"] == SERVICE_HOLDER and host.record()["generation"] == 9
    with socket.socket() as probe:  # a port nothing listens on: the restored service is down
        probe.bind(("127.0.0.1", 0))
        cluster.panel.url = f"http://127.0.0.1:{probe.getsockname()[1]}"
    cluster.panel.api_token = ADMIN_TOKEN
    stale = LocalFenceView(fleet_id=FLEET_ID, active_generation=8, active_plan_hash="a" * 64, fresh=False)
    fence = ControlServiceFence(host, cluster, holder="laptop:1")  # type: ignore[arg-type]
    with pytest.raises(FleetFenceError, match="does not answer"):
        fence.acquire(stale)


# -- the command's local fleet state ------------------------------------------------------------


def test_an_empty_context_takes_the_snapshots_own_fleet_files(fleet: tuple[ClusterConfig, Path]) -> None:
    from meridian.commands.restore import _fleet_state

    cluster, snapshot = fleet
    source = _source(snapshot)
    config.CLUSTER_CONFIG.unlink()
    config.SERVER_PROFILES_FILE.unlink()

    restored = _fleet_state(ClusterConfig(), source.snapshot)

    assert restored.fleet_id == FLEET_ID and restored.topology_intent == cluster.topology_intent
    assert restored.panel.api_token == ""
    assert ServerRegistry(config.SERVER_PROFILES_FILE).find("srv-a") is not None


def test_fleet_files_of_another_fleet_are_refused_before_anything_is_written(
    fleet: tuple[ClusterConfig, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    from meridian.cluster_persistence import dump_cluster
    from meridian.commands import restore as restore_command
    from meridian.control.models import DeployerStateDeposit

    _cluster, snapshot = fleet
    source = _source(snapshot)
    config.CLUSTER_CONFIG.unlink()
    config.SERVER_PROFILES_FILE.unlink()
    foreign = DeployerStateDeposit(
        cluster_yml=dump_cluster(ClusterConfig(fleet_id="0" * 8 + "-0000-4000-8000-" + "0" * 12)),
        servers_json="[]",
        generation=1,
    )
    monkeypatch.setattr(restore_command, "read_deployer_state", lambda _database: foreign)

    with pytest.raises(BackupError, match="another fleet"):
        restore_command._fleet_state(ClusterConfig(), source.snapshot)

    assert not config.CLUSTER_CONFIG.exists() and not config.SERVER_PROFILES_FILE.exists()


def test_a_copy_behind_the_snapshots_is_sent_to_a_new_context(fleet: tuple[ClusterConfig, Path]) -> None:
    import typer

    from meridian.commands.restore import _fleet_state

    cluster, snapshot = fleet
    cluster.active_generation = 1

    with pytest.raises(typer.Exit):
        _fleet_state(cluster, _source(snapshot).snapshot)


def test_restore_opens_the_control_services_ports_before_its_bootstrap() -> None:
    from meridian.compiler import compile_topology

    plan = compile_topology(single_server_intent(None, server_ref="srv-new", address="198.51.100.30"))
    conn = MockConnection()

    restore_steps.open_control_ports(plan, ServerEntry(host="198.51.100.30", id="srv-new"), conn)

    opened = " ".join(call for call in conn.calls if "ufw" in call)
    assert "allow 80/tcp" in opened and "allow 443/tcp" in opened
    # A fresh Debian server has no ufw yet: it is installed before the first rule.
    install = next(index for index, call in enumerate(conn.calls) if "apt-get install" in call and "ufw" in call)
    first_rule = next(index for index, call in enumerate(conn.calls) if call.startswith("ufw allow"))
    assert install < first_rule


def test_a_failed_save_after_the_upload_keeps_the_staged_database_for_the_rerun(
    fleet: tuple[ClusterConfig, Path], new_server: NewServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(restore_steps, "service_answers", lambda url, token: False)
    cluster, snapshot = fleet
    registry = ServerRegistry(config.SERVER_PROFILES_FILE)
    target = registry.find("srv-b")
    assert target is not None

    def persist(state: ClusterConfig) -> None:
        if state.control_restore is not None and state.control_restore.step == "loaded":
            raise OSError("disk full")
        state.save()

    restorer = ControlRestorer(cluster, registry, persist=persist, connection_builder=lambda entry: MockConnection())
    with pytest.raises(OSError, match="disk full"):
        restorer.run(restorer.review(target, _source(snapshot)), new_server.apply)

    resumed, target = _restorer(ClusterConfig.load())
    outcome = resumed.run(resumed.review(target, RestoreSource(snapshot, None)), new_server.apply)

    assert new_server.uploads == 2 and outcome.fleet_epoch == 2


def test_a_target_another_context_holds_is_refused_at_review(
    fleet: tuple[ClusterConfig, Path], new_server: NewServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    from meridian.core.errors import LocalStateError

    monkeypatch.setattr(restore_steps, "service_answers", lambda url, token: False)

    def claimed(hosts: Any, **_: Any) -> None:
        if NEW in set(hosts):
            raise LocalStateError(f"{NEW} already belongs to the fleet in context 'other'", category="user")

    monkeypatch.setattr(restore_steps, "refuse_servers_claimed_elsewhere", claimed)
    cluster, snapshot = fleet
    restorer, target = _restorer(cluster)

    with pytest.raises(LocalStateError, match="context 'other'"):
        restorer.review(target, _source(snapshot))
    assert new_server.uploads == 0 and ClusterConfig.load().control_restore is None


def test_an_older_snapshot_restores_above_the_newest_epoch_this_machine_has_seen(
    fleet: tuple[ClusterConfig, Path], new_server: NewServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Agents keep the highest epoch they accepted; a restore below it would never be trusted."""
    from meridian.cluster import ControlRestore

    monkeypatch.setattr(restore_steps, "service_answers", lambda url, token: False)
    cluster, snapshot = fleet  # taken at epoch 1
    cluster.control_restore = ControlRestore(step="done", fleet_epoch=3, to_server_ref="srv-a")
    restorer, target = _restorer(cluster)

    review = restorer.review(target, _source(snapshot))
    outcome = restorer.run(review, new_server.apply)

    assert review.next_epoch == 4 and outcome.fleet_epoch == 4
    with ControlClient(cluster.panel.url, cluster.panel.api_token) as client:
        assert client.health().fleet_epoch == 4


def test_an_empty_context_drops_an_unfinished_restore_an_older_snapshot_carried(
    fleet: tuple[ClusterConfig, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    from meridian.cluster import ControlRestore
    from meridian.cluster_persistence import dump_cluster
    from meridian.commands import restore as restore_command
    from meridian.control.models import DeployerState

    cluster, snapshot = fleet
    source = _source(snapshot)
    carried = cluster.clone()
    carried.panel.api_token = ""
    carried.control_restore = ControlRestore(step="loaded", to_server_ref="srv-gone", fleet_epoch=2)
    deposit = DeployerState(
        cluster_yml=dump_cluster(carried), servers_json="[]", generation=2, deposited_at="2026-10-29T12:00:00Z"
    )
    monkeypatch.setattr(restore_command, "read_deployer_state", lambda database: deposit)
    config.CLUSTER_CONFIG.unlink()
    config.SERVER_PROFILES_FILE.unlink()

    restored = restore_command._fleet_state(ClusterConfig(), source.snapshot)

    assert restored.control_restore is None


def test_picking_an_older_snapshot_warns_what_comes_back(
    fleet: tuple[ClusterConfig, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    """Revoked tokens and devices live in the database; an older one brings them back."""
    from meridian.backup.pull import save_snapshot
    from meridian.commands.restore import _open_snapshot
    from meridian.control.snapshot import encrypt_snapshot

    _cluster, older = fleet
    opened = _source(older).snapshot
    assert opened is not None
    header = opened.header.model_copy(
        update={"revision": opened.header.revision + 1, "created_at": "2099-01-01T00:00:00Z"}
    )
    newer = save_snapshot(encrypt_snapshot(header, opened.files), header)

    _open_snapshot("", recovery_key=False)
    assert "newer than this snapshot" not in capsys.readouterr().err

    _open_snapshot(str(older), recovery_key=False)
    assert f"{newer.name} is newer than this snapshot" in capsys.readouterr().err.replace("\n", " ")


def test_a_domain_fleets_restore_lists_no_links_because_none_change(
    fleet: tuple[ClusterConfig, Path], new_server: NewServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(restore_steps, "service_answers", lambda url, token: False)
    cluster, snapshot = fleet
    cluster.topology_intent = _intent(control_domain="control.example.com")
    restorer, target = _restorer(cluster)

    outcome = restorer.run(restorer.review(target, _source(snapshot)), new_server.apply)

    assert not outcome.links_change and outcome.links == []


@pytest.mark.parametrize("terminal", [True, False], ids=["prompts", "no-terminal-refuses"])
def test_a_machine_without_a_device_key_is_asked_for_the_recovery_key(
    fleet: tuple[ClusterConfig, Path],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    terminal: bool,
) -> None:
    """A new laptop holds a copied snapshot and the paper key, never the lost machine's device key."""
    import typer

    from meridian.backup.keys import device_key_path
    from meridian.commands import restore as restore_command

    _cluster, snapshot = fleet
    key = load_device_key()
    assert key is not None  # any key the snapshot is sealed to stands in for the recovery key
    device_key_path().unlink()
    monkeypatch.setattr(restore_command.sys.stdin, "isatty", lambda: terminal)
    monkeypatch.setattr(restore_command.getpass, "getpass", lambda prompt: key.secret)

    if not terminal:
        with pytest.raises(typer.Exit):
            restore_command._open_snapshot(str(snapshot), recovery_key=False)
        assert "--recovery-key" in capsys.readouterr().err
        return
    opened = restore_command._open_snapshot(str(snapshot), recovery_key=False)

    assert opened.snapshot is not None and opened.snapshot.header.fleet_id == FLEET_ID
    assert "recovery key opens the snapshot" in " ".join(capsys.readouterr().err.split())


def test_a_restore_hands_back_a_setup_link_because_owners_never_ride_a_snapshot(
    fleet: tuple[ClusterConfig, Path],
    new_server: NewServer,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from meridian.commands import restore as restore_command

    monkeypatch.setattr(restore_steps, "service_answers", lambda url, token: False)
    cluster, snapshot = fleet
    restorer, target = _restorer(cluster)
    restorer.run(restorer.review(target, _source(snapshot)), new_server.apply)
    capsys.readouterr()

    restore_command._hand_back(cluster, ask=False)

    assert "#setup=" in capsys.readouterr().err


def test_unread_links_after_a_finished_restore_warn_instead_of_failing(
    fleet: tuple[ClusterConfig, Path], new_server: NewServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unreachable(cluster: ClusterConfig) -> list[Any]:
        raise BackupError("the service timed out")

    monkeypatch.setattr(restore_steps, "service_answers", lambda url, token: False)
    monkeypatch.setattr(restore_steps, "restored_handoffs", unreachable)
    cluster, snapshot = fleet
    restorer, target = _restorer(cluster)

    outcome = restorer.run(restorer.review(target, _source(snapshot)), new_server.apply)

    assert outcome.links_change and outcome.links == [] and "timed out" in outcome.links_error
    assert ClusterConfig.load().control_restore.step == "done"  # type: ignore[union-attr]


def test_an_unreachable_panel_after_a_restore_warns_and_still_offers_revocation(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from meridian.commands import restore as restore_command
    from meridian.control.client import ControlServiceError

    offered: list[bool] = []

    def unreachable(cluster: ClusterConfig, *, setup_link: bool) -> None:
        raise ControlServiceError("connection refused")

    monkeypatch.setattr(restore_command, "print_panel_access", unreachable)
    monkeypatch.setattr(restore_command, "offer_device_revocation", lambda cluster, *, ask: offered.append(ask))
    tokens_offered: list[bool] = []
    monkeypatch.setattr(restore_command, "offer_token_revocation", lambda cluster, *, ask: tokens_offered.append(ask))

    restore_command._hand_back(ClusterConfig(), ask=True)

    assert "meridian panel" in " ".join(capsys.readouterr().err.split())
    assert offered == [True] and tokens_offered == [True]


def test_staged_database_is_chmod_0600_even_under_permissive_umask(
    fleet: tuple[ClusterConfig, Path], tmp_path: Path
) -> None:
    import os
    import stat

    from meridian.control.restore import stage_restored_database

    _cluster, snapshot = fleet
    opened = _source(snapshot).snapshot
    assert opened is not None
    staged = tmp_path / "restore" / "control.db"
    previous_umask = os.umask(0o000)
    try:
        stage_restored_database(opened.database, staged, fleet_id=FLEET_ID, version="4.0.0")
    finally:
        os.umask(previous_umask)
    assert stat.S_IMODE(staged.stat().st_mode) == 0o600


def test_restore_review_always_warns_that_older_snapshots_re_enable_revoked_access(
    fleet: tuple[ClusterConfig, Path],
    new_server: NewServer,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from meridian.commands.restore import _render

    monkeypatch.setattr(restore_steps, "service_answers", lambda url, token: False)
    cluster, snapshot = fleet
    restorer, target = _restorer(cluster)
    review = restorer.review(target, _source(snapshot))

    _render(review, ServerRegistry(config.SERVER_PROFILES_FILE))

    err = " ".join(capsys.readouterr().err.split())
    assert "older snapshot" in err and "people" in err and "backup devices" in err and "API tokens" in err


@pytest.mark.parametrize(
    ("ask", "answers", "revoked"),
    [
        (False, {}, []),
        (True, {"ci-bot": True, "dashboard": False}, ["ci-bot"]),
    ],
    ids=["non-interactive", "interactive"],
)
def test_restore_lists_active_api_tokens_and_offers_revocation_on_tty(
    fleet: tuple[ClusterConfig, Path],
    new_server: NewServer,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    ask: bool,
    answers: dict[str, bool],
    revoked: list[str],
) -> None:
    from meridian.commands import backup as backup_commands

    monkeypatch.setattr(restore_steps, "service_answers", lambda url, token: False)
    cluster, snapshot = fleet
    restorer, target = _restorer(cluster)
    restorer.run(restorer.review(target, _source(snapshot)), new_server.apply)
    saved = ClusterConfig.load()
    with ControlClient(saved.panel.url, saved.panel.api_token) as client:
        bot = client.create_token("ci-bot", "read")
        dash = client.create_token("dashboard", "people")
        dead = client.create_token("already-revoked", "read")
        client.revoke_token(dead.id)
    capsys.readouterr()
    monkeypatch.setattr(
        backup_commands, "confirm", lambda question, default: next(v for k, v in answers.items() if k in question)
    )

    backup_commands.offer_token_revocation(saved, ask=ask)

    err = capsys.readouterr().err
    assert bot.id in err and "ci-bot" in err
    assert dash.id in err and "dashboard" in err
    assert "already-revoked" not in err
    assert ("meridian token revoke ID" in err) is not ask
    with ControlClient(saved.panel.url, saved.panel.api_token) as client:
        assert [t.name for t in client.list_tokens() if t.revoked_at and t.name != "already-revoked"] == revoked
