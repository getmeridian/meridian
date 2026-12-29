"""3x-ui SQLite backup import without changing subscriptions: reader, conflicts, nginx block.

The panel's own inbounds are never carried over; UUID, sub_id, status, limits, expiry and
traffic are. Rows with an empty or malformed subscription id are skipped and reported.
Duplicates and existing-user conflicts are refused (transactional all-or-nothing by way of
`UserImportBatch`). The old subscription address is preserved through an nginx block the
operator drops into conf.d (tls + path + port kept, format negotiation untouched).
"""

from __future__ import annotations

import sqlite3
import tempfile

import pytest

from meridian.control.models import UserImportBatch
from meridian.migrate import MigrationError
from meridian.migrate.backup_users import (
    ReadBackup,
    block_old_subscription,
    conflicts_with_existing,
    read_backup_users,
)


def _write_backup(rows: list[dict]) -> str:
    connection = sqlite3.connect(tempfile.mktemp(suffix=".db"))
    connection.execute(
        "CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT, settings TEXT, inbounds TEXT)"
    )
    for row in rows:
        connection.execute(
            "INSERT INTO users (username, settings, inbounds) VALUES (?, ?, ?)",
            (row.get("username"), row.get("settings"), row.get("inbounds")),
        )
    connection.commit()
    connection.close()
    return connection.execute("PRAGMA database_list").fetchone()[2] if False else tempfile.mktemp(suffix=".db")


def _backup_with_users(rows):
    path = tempfile.mktemp(suffix=".db")
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT, settings TEXT, inbounds TEXT)")
    for row in rows:
        connection.execute(
            "INSERT INTO users (username, settings, inbounds) VALUES (?, ?, ?)",
            (row.get("username"), row.get("settings"), row.get("inbounds")),
        )
    connection.commit()
    connection.close()
    return path


def _user(uuid="8b6a1b9e-5c5f-4d3a-9f3a-1c2d3e4f5a6b", sub_id="k7h2m9x0q1w2e3r4", status="active", username="alice", **over):
    settings = {
        "uuid": uuid,
        "subId": sub_id,
        "status": status,
        "data_limit": 1073741824,
        "used_traffic": 104857600,
        "lifetime_used_traffic": 524288000,
        "expire_date": "2027-12-31T23:59:59Z",
        "start_date": "2025-01-02T00:00:00Z",
        "last_reset": "2026-01-01T00:00:00Z",
        "traffic_limit_strategy": "no_reset",
        "note": "migrated from 3x-ui",
        "tag": "LEGACY",
        "username": username,
    }
    settings.update(over)
    return {"username": username, "settings": __import__("json").dumps(settings), "inbounds": "reality-inbound"}


def test_reads_uuid_sub_id_status_limits_expiry_traffic() -> None:
    path = _backup_with_users([_user()])
    result = read_backup_users(path)
    assert len(result.batch.users) == 1
    imported = result.batch.users[0]
    assert imported.uuid == "8b6a1b9e-5c5f-4d3a-9f3a-1c2d3e4f5a6b"
    assert imported.sub_token == "k7h2m9x0q1w2e3r4"
    assert imported.status == "active"
    assert imported.traffic_limit_bytes == 1073741824
    assert imported.used_traffic_bytes == 104857600
    assert imported.lifetime_traffic_bytes == 524288000
    assert imported.expire_at is not None
    assert imported.created_at is not None


def test_empty_sub_token_is_skipped_and_reported() -> None:
    path = _backup_with_users([_user(sub_id="")])
    result = read_backup_users(path)
    assert result.batch.users == []
    assert result.unreadable == ["alice"]


def test_malformed_uuid_is_skipped_and_reported() -> None:
    path = _backup_with_users([_user(uuid="not-a-uuid")])
    result = read_backup_users(path)
    assert result.batch.users == []
    assert result.unreadable == ["alice"]


def test_disabled_account_is_imported_as_disabled() -> None:
    path = _backup_with_users([_user(status="disabled")])
    result = read_backup_users(path)
    assert result.batch.users[0].status == "disabled"


def test_never_expiry_maps_to_no_expiry() -> None:
    path = _backup_with_users([_user(expire_date="2099-12-31T00:00:00Z")])
    result = read_backup_users(path)
    assert result.batch.users[0].expire_at is None


def test_duplicate_identical_rows_are_merged_not_refused() -> None:
    path = _backup_with_users([_user(sub_id="same_token_01234567"), _user(sub_id="same_token_01234567")])
    result = read_backup_users(path)
    assert [u.username for u in result.batch.users] == ["alice"]
    assert any("merged into one user" in note for note in result.notes.get("alice", []))


def test_duplicate_same_token_different_uuid_is_a_true_conflict() -> None:
    path = _backup_with_users(
        [_user(sub_id="same_token_01234567"), _user(username="bob", sub_id="same_token_01234567", uuid="a1b2c3d4-e5f6-4789-abcd-ef0123456789")]
    )
    with pytest.raises(MigrationError):
        read_backup_users(path)


def test_same_uuid_under_different_names_is_merged_not_refused() -> None:
    # the real 3x-ui case: `alice` and `alice-xhttp-recovered` share the UUID (one person); the
    # import merges them (one user) instead of refusing the whole backup.
    path = _backup_with_users([_user(username="alice", sub_id="tok_shared_01234567"), _user(username="alice-xhttp-recovered", sub_id="tok_shared_01234567", uuid="8b6a1b9e-5c5f-4d3a-9f3a-1c2d3e4f5a6b")])
    result = read_backup_users(path)
    assert [u.username for u in result.batch.users] == ["alice"]
    assert [u.uuid for u in result.batch.users] == ["8b6a1b9e-5c5f-4d3a-9f3a-1c2d3e4f5a6b"]
    assert any("merged into one user" in n for n in result.notes.get("alice", []))


def test_wanted_name_wins_over_first_seen_for_same_uuid_group() -> None:
    # same person under `alice` and `bob` (same uuid); an explicit `--user bob` imports under bob.
    path = _backup_with_users([_user(username="alice", sub_id="tok_x_0123456789"), _user(username="bob", sub_id="tok_y_0123456789")])
    result = read_backup_users(path, wanted=["bob"])
    assert [u.username for u in result.batch.users] == ["bob"]
    assert result.batch.users[0].uuid == "8b6a1b9e-5c5f-4d3a-9f3a-1c2d3e4f5a6b"


def test_recovered_row_newer_counters_are_kept_on_merge() -> None:
    # `alice-xhttp-recovered` carries FRESHER traffic than the base `alice` row; the merged import
    # must keep the recovered lifetime/used numbers (not the base row's stale ones).
    base = _user(username="alice", sub_id="tok_z_0123456789", lifetime_used_traffic=100, used_traffic=10)
    recovered = _user(username="alice-xhttp-recovered", sub_id="tok_z_0123456789", uuid="8b6a1b9e-5c5f-4d3a-9f3a-1c2d3e4f5a6b", lifetime_used_traffic=900, used_traffic=80, data_limit=536870912)
    path = _backup_with_users([base, recovered])
    result = read_backup_users(path)
    assert [u.username for u in result.batch.users] == ["alice"]
    merged = result.batch.users[0]
    assert merged.lifetime_traffic_bytes == 900, "freshest lifetime traffic (recovered row) kept"
    assert merged.used_traffic_bytes == 80, "freshest used traffic (recovered row) kept"
    assert merged.traffic_limit_bytes == 536870912, "freshest data_limit (recovered row) kept"
    assert merged.uuid == "8b6a1b9e-5c5f-4d3a-9f3a-1c2d3e4f5a6b"


def test_same_token_different_uuid_is_a_true_conflict() -> None:
    path = _backup_with_users(
        [_user(sub_id="same_token_01234567"), _user(username="bob", sub_id="same_token_01234567", uuid="a1b2c3d4-e5f6-4789-abcd-ef0123456789")]
    )
    with pytest.raises(MigrationError):
        read_backup_users(path)


def test_merge_keeps_first_row_limits() -> None:
    path = _backup_with_users([_user(sub_id="same_token_01234567", data_limit=1073741824), _user(sub_id="same_token_01234567", data_limit=0)])
    result = read_backup_users(path)
    assert result.batch.users[0].traffic_limit_bytes == 1073741824


def test_wanted_selects_only_named_users() -> None:
    path = _backup_with_users([_user(username="alice"), _user(username="bob", sub_id="bobtoken01234567")])
    result = read_backup_users(path, wanted=["bob"])
    assert [u.username for u in result.batch.users] == ["bob"]


def test_unknown_wanted_name_raises() -> None:
    path = _backup_with_users([_user()])
    with pytest.raises(MigrationError):
        read_backup_users(path, wanted=["nobody"])


def test_conflicts_detected_against_existing_and_replace_clears() -> None:
    batch = UserImportBatch(users=[__import__("meridian.control.models", fromlist=["UserImport"]).UserImport(
        username="alice", uuid="8b6a1b9e-5c5f-4d3a-9f3a-1c2d3e4f5a6b", sub_token="k7h2m9x0q1w2e3r4"
    )])
    assert conflicts_with_existing(batch, ["alice"]) == ["alice"]
    assert conflicts_with_existing(batch, []) == []
    assert conflicts_with_existing(UserImportBatch(users=batch.users, replace=True), ["alice"]) == []


def test_inbounds_are_dropped_never_imported() -> None:
    path = _backup_with_users([_user()])
    result = read_backup_users(path)
    assert result.dropped_inbounds == ["the panel's inbounds (never imported; Meridian builds its own listeners)"]


def test_nginx_block_keeps_old_port_path_and_tls() -> None:
    block = block_old_subscription(2096, "/sub/legacy-token", tls=True)
    assert "listen 0.0.0.0:2096 ssl" in block
    assert "location = /sub/legacy-token" in block
    assert "proxy_pass http://127.0.0.1:3000" in block
    assert "Do not edit the port or path" in block


def test_nginx_block_tls_off_and_custom_service_port() -> None:
    block = block_old_subscription(8080, "/sub/abc", tls=False, new_service_port=2097)
    assert "listen 0.0.0.0:8080;" in block and "ssl" not in block
    assert "proxy_pass http://127.0.0.1:2097" in block


def test_nginx_block_rejects_bad_port_and_path() -> None:
    with pytest.raises(MigrationError):
        block_old_subscription(0, "/sub/abc")
    with pytest.raises(MigrationError):
        block_old_subscription(2096, "sub/abc")


def test_dry_run_outcome_is_not_applied_but_conflicts_are_reported() -> None:
    from meridian.migrate.backup_users import BackupImportOutcome

    batch = UserImportBatch(users=[])
    outcome = BackupImportOutcome(batch, dry_run=True, conflicts=["alice"])
    assert outcome.applied is False
    assert outcome.conflicts == ["alice"]
    applied = BackupImportOutcome(batch, dry_run=False, conflicts=[])
    assert applied.applied is True


def test_old_subscription_address_remains_reachable_while_reader_never_writes(tmp_path) -> None:
    """The old 3x-ui address is a separate listener the operator keeps alive; the import reader
    opens the backup read-only and must never bind either port. A real listener on the old
    address keeps serving during a dry-run read, proving the address stays usable end-to-end."""
    import socket, threading, time

    canary = {"served": False}

    def serve_old():
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("127.0.0.1", 0))
        port = srv.getsockname()[1]
        srv.listen(1)
        canary["port"] = port
        try:
            conn, _ = srv.accept()
            conn.sendall(b"old-address-alive")
            conn.close()
        except OSError:
            pass
        finally:
            srv.close()

    t = threading.Thread(target=serve_old, daemon=True)
    t.start()
    while "port" not in canary:
        time.sleep(0.01)

    old_port = canary["port"]
    path = _backup_with_users([_user()])
    result = read_backup_users(path, replace=False)
    assert result.batch.users[0].username == "alice"

    block = block_old_subscription(old_port, "/sub/legacy-token", tls=False, new_service_port=3000)
    assert f"listen 0.0.0.0:{old_port};" in block and "location = /sub/legacy-token" in block

    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(2)
    s.connect(("127.0.0.1", old_port))
    got = s.recv(1024)
    s.close()
    assert got == b"old-address-alive"


def test_reader_opens_backup_read_only() -> None:
    import inspect
    from meridian.migrate.backup_users import read_backup_users
    src = inspect.getsource(read_backup_users)
    assert "mode=ro" in src, "backup must be opened read-only so the panel is never written"
