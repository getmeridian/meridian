"""Genuine 3x-ui SQLite schema and real Meridian CLI/API import regression tests."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import pytest
from typer.testing import CliRunner

from meridian.cli import app
from meridian.cluster import ClusterConfig, PanelConfig
from meridian.control.client import ControlClient
from meridian.control.models import UserImport, UserImportBatch
from meridian.migrate import MigrationError
from meridian.migrate.backup_users import legacy_locations, read_backup_users
from tests.support.control_service import ADMIN_TOKEN, serve_control
from tests.support.topology import single_exit_intent

UUID_A = "8b6a1b9e-5c5f-4d3a-9f3a-1c2d3e4f5a6b"
UUID_B = "9d8c7b6a-5f4e-4d3c-8b2a-1f0e9d8c7b6a"
TOKEN_A = "legacy_example_a1"
TOKEN_B = "legacy_example_b2"
TOKEN_C = "legacy_example_c3"
EXPIRY = int(datetime(2030, 1, 1, tzinfo=UTC).timestamp() * 1000)


def client_row(name="alice", uuid=UUID_A, token=TOKEN_A, **over):
    return {"email": name, "id": uuid, "subId": token, "enable": True, "totalGB": 1000, "expiryTime": EXPIRY, **over}


def backup(path: Path, rows: list[tuple[dict, dict]]) -> Path:
    with sqlite3.connect(path) as db:
        db.executescript("""
            CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT, password TEXT);
            INSERT INTO users VALUES (1, 'panel-admin', 'not-an-importable-client');
            CREATE TABLE inbounds (id INTEGER PRIMARY KEY, protocol TEXT, settings TEXT, enable INTEGER);
            CREATE TABLE client_traffics (inbound_id INTEGER, email TEXT, enable INTEGER,
                up INTEGER, down INTEGER, total INTEGER, expiry_time INTEGER, all_time INTEGER, reset INTEGER);
        """)
        for i, (row, stats) in enumerate(rows, 1):
            db.execute("INSERT INTO inbounds VALUES (?, 'vless', ?, 1)", (i, json.dumps({"clients": [row]})))
            db.execute(
                "INSERT INTO client_traffics VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    i,
                    row["email"],
                    stats.get("enable", 1),
                    stats.get("up", 10),
                    stats.get("down", 20),
                    stats.get("total", row["totalGB"]),
                    stats.get("expiry_time", row["expiryTime"]),
                    stats.get("all_time", 40),
                    stats.get("reset", 0),
                ),
            )
    return path


def test_actual_schema_and_read_only(tmp_path):
    source = backup(tmp_path / "x-ui.db", [(client_row(), {})])
    before = source.read_bytes()
    result = read_backup_users(str(source))
    assert source.read_bytes() == before
    (user,) = result.batch.users
    assert (user.username, user.uuid, user.sub_token, user.status) == ("alice", UUID_A, TOKEN_A, "active")
    assert (user.used_traffic_bytes, user.lifetime_traffic_bytes, user.traffic_limit_bytes) == (30, 40, 1000)
    assert user.expire_at == "2030-01-01T00:00:00Z"


def test_duplicates_preserve_both_tokens_and_strictest_status(tmp_path):
    source = backup(
        tmp_path / "x-ui.db",
        [
            (client_row(), {}),
            (client_row("alice-recovered", token=TOKEN_B), {"enable": 0, "up": 50, "down": 60, "all_time": 150}),
        ],
    )
    result = read_backup_users(str(source))
    (user,) = result.batch.users
    assert (user.username, user.status, user.used_traffic_bytes, user.lifetime_traffic_bytes) == (
        "alice",
        "disabled",
        110,
        150,
    )
    assert result.aliases == {TOKEN_A: TOKEN_A, TOKEN_B: TOKEN_A}
    selected = read_backup_users(str(source), wanted=["alice-recovered"])
    assert selected.batch.users[0].username == "alice-recovered"
    assert selected.aliases == {TOKEN_A: TOKEN_B, TOKEN_B: TOKEN_B}


@pytest.mark.parametrize("row", [client_row("bob", UUID_B), client_row("alice", UUID_B, TOKEN_B)])
def test_conflicting_names_or_tokens_refuse_whole_batch(tmp_path, row):
    source = backup(tmp_path / "x-ui.db", [(client_row(), {}), (row, {})])
    with pytest.raises(MigrationError):
        read_backup_users(str(source))


def test_invalid_token_is_reported_and_negative_expiry_is_refused(tmp_path):
    source = backup(tmp_path / "x-ui.db", [(client_row(token="bad"), {}), (client_row("bob", UUID_B, TOKEN_B), {})])
    result = read_backup_users(str(source))
    assert result.unreadable == ["alice"]
    assert [u.username for u in result.batch.users] == ["bob"]
    source = backup(tmp_path / "negative.db", [(client_row(expiryTime=-3600000), {})])
    with pytest.raises(MigrationError, match="deferred expiry"):
        read_backup_users(str(source))


def test_normalized_client_table_schema(tmp_path):
    source = backup(tmp_path / "new-x-ui.db", [(client_row(), {})])
    with sqlite3.connect(source) as db:
        db.execute("UPDATE inbounds SET settings = '{}' WHERE id = 1")
        db.executescript("""CREATE TABLE clients (id INTEGER PRIMARY KEY, email TEXT, uuid TEXT,
            sub_id TEXT, enable INTEGER, expiry_time INTEGER, total_gb INTEGER);
            CREATE TABLE client_inbounds (client_id INTEGER, inbound_id INTEGER);
            INSERT INTO client_inbounds VALUES (1, 1);""")
        db.execute("INSERT INTO clients VALUES (1, 'alice', ?, ?, 1, ?, 1000)", (UUID_A, TOKEN_A, EXPIRY))
    (user,) = read_backup_users(str(source)).batch.users
    assert (user.username, user.uuid, user.sub_token, user.used_traffic_bytes) == ("alice", UUID_A, TOKEN_A, 30)


def test_legacy_location_includes_rewrite_and_no_token_logging():
    rendered = legacy_locations(2096, "/legacy/", {TOKEN_A: TOKEN_A, TOKEN_B: TOKEN_A})
    assert f"location = /legacy/{TOKEN_B}" in rendered
    assert rendered.count(f"proxy_pass http://127.0.0.1:3000/sub/{TOKEN_A};") == 2
    assert "access_log off;" in rendered and "error_log /dev/null crit;" in rendered
    assert "server {" not in rendered and "listen " not in rendered
    with pytest.raises(MigrationError):
        legacy_locations(2096, "/bad; path/", {TOKEN_A: TOKEN_A})


def test_cli_dry_run_apply_and_existing_conflict(tmp_path, tmp_home):
    source = backup(tmp_path / "x-ui.db", [(client_row(), {}), (client_row("alice-recovered", token=TOKEN_B), {})])
    output = tmp_path / "legacy.conf"
    with serve_control(tmp_path) as url, ControlClient(url, ADMIN_TOKEN, report_mutations=False) as admin:
        cluster = ClusterConfig(
            panel=PanelConfig(url=url, api_token=ADMIN_TOKEN, server_ip="198.51.100.1"),
            topology_intent=single_exit_intent(),
        )
        with patch("meridian.commands._helpers.ClusterConfig.load", return_value=cluster):
            runner = CliRunner()
            args = [
                "import-3xui",
                str(source),
                "--old-port",
                "2096",
                "--old-path",
                "/legacy/",
                "--nginx-file",
                str(output),
            ]
            review = runner.invoke(app, args)
            assert review.exit_code == 0, review.output
            assert not output.exists() and admin.get_user("alice") is None
            applied = runner.invoke(app, args + ["--apply"])
            assert applied.exit_code == 0, applied.output
            assert "1 created" in applied.output and TOKEN_A not in applied.output and TOKEN_B not in applied.output
            user = admin.get_user("alice")
            assert user is not None and (user.uuid, user.sub_token) == (UUID_A, TOKEN_A)
            assert f"location = /legacy/{TOKEN_B}" in output.read_text()
            assert output.stat().st_mode & 0o777 == 0o600
            other = backup(tmp_path / "conflict.db", [(client_row("alice", UUID_B, TOKEN_C), {})])
            denied = runner.invoke(app, ["import-3xui", str(other), "--apply"])
            assert denied.exit_code != 0 and admin.get_user("alice").uuid == UUID_A
            # Existing matching credentials are idempotent and not overwritten by default.
            unchanged = runner.invoke(app, args[:-1] + [str(tmp_path / "again.conf"), "--apply"])
            assert unchanged.exit_code == 0 and "1 unchanged" in unchanged.output


def test_existing_token_alias_collision_refuses_before_import(tmp_path, tmp_home):
    source = backup(tmp_path / "x-ui.db", [(client_row(), {}), (client_row("alice-alias", token=TOKEN_B), {})])
    with serve_control(tmp_path) as url, ControlClient(url, ADMIN_TOKEN, report_mutations=False) as admin:
        admin.import_users(UserImportBatch(users=[UserImport(username="bob", uuid=UUID_B, sub_token=TOKEN_B)]))
        cluster = ClusterConfig(
            panel=PanelConfig(url=url, api_token=ADMIN_TOKEN, server_ip="198.51.100.1"),
            topology_intent=single_exit_intent(),
        )
        with patch("meridian.commands._helpers.ClusterConfig.load", return_value=cluster):
            result = CliRunner().invoke(
                app,
                [
                    "import-3xui",
                    str(source),
                    "--old-port",
                    "2096",
                    "--old-path",
                    "/legacy/",
                    "--nginx-file",
                    str(tmp_path / "legacy.conf"),
                    "--apply",
                ],
            )
            assert result.exit_code != 0 and admin.get_user("alice") is None


def test_real_nginx_tls_alias_to_meridian(tmp_path, monkeypatch):
    """Optional integration: both old tokens resolve through nginx to the same live subscription."""
    import os
    import shutil
    import socket
    import subprocess
    import time
    from urllib.parse import urlparse

    import httpx

    nginx = os.environ.get("MERIDIAN_TEST_NGINX") or shutil.which("nginx")
    openssl = shutil.which("openssl")
    if not nginx or not openssl:
        pytest.skip("nginx and openssl are required for live legacy URL routing")
    monkeypatch.setenv("NO_PROXY", "*")
    source = backup(tmp_path / "x-ui.db", [(client_row(), {}), (client_row("alias", token=TOKEN_B), {})])
    with serve_control(tmp_path) as url, ControlClient(url, ADMIN_TOKEN, report_mutations=False) as admin:
        reviewed = read_backup_users(str(source))
        admin.import_users(reviewed.batch)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        cert, key = tmp_path / "cert.pem", tmp_path / "key.pem"
        subprocess.run(
            [
                openssl,
                "req",
                "-x509",
                "-newkey",
                "rsa:2048",
                "-nodes",
                "-days",
                "1",
                "-subj",
                "/CN=localhost",
                "-keyout",
                str(key),
                "-out",
                str(cert),
            ],
            check=True,
            capture_output=True,
        )
        include = tmp_path / "legacy.conf"
        include.write_text(legacy_locations(port, "/legacy/", reviewed.aliases, service_port=urlparse(url).port))
        config = tmp_path / "nginx.conf"
        config.write_text(f"""
            pid {tmp_path}/nginx.pid;
            error_log {tmp_path}/nginx.log;
            events {{ worker_connections 128; }}
            http {{
                access_log off;
                client_body_temp_path {tmp_path}/clientbody;
                proxy_temp_path {tmp_path}/proxy;
                fastcgi_temp_path {tmp_path}/fastcgi;
                uwsgi_temp_path {tmp_path}/uwsgi;
                scgi_temp_path {tmp_path}/scgi;
                server {{
                    listen 127.0.0.1:{port} ssl;
                    ssl_certificate {cert};
                    ssl_certificate_key {key};
                    include {include};
                    location / {{ return 200 "legacy fallback"; }}
                }}
            }}
        """)
        command = [nginx, "-p", str(tmp_path), "-c", str(config)]
        subprocess.run(command + ["-t"], check=True, capture_output=True)
        process = subprocess.Popen(command + ["-g", "daemon off;"], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        try:
            with httpx.Client(verify=False, trust_env=False, timeout=1.0) as http:
                origin = f"https://127.0.0.1:{port}"
                for _ in range(50):
                    try:
                        if http.get(origin + "/legacy/unmapped").status_code == 200:
                            break
                    except httpx.TransportError:
                        time.sleep(0.1)
                direct = http.get(url + f"/sub/{TOKEN_A}", headers={"User-Agent": "v2rayNG/1.10.0"})
                first = http.get(origin + f"/legacy/{TOKEN_A}", headers={"User-Agent": "v2rayNG/1.10.0"})
                second = http.get(origin + f"/legacy/{TOKEN_B}", headers={"User-Agent": "v2rayNG/1.10.0"})
                assert direct.status_code == first.status_code == second.status_code == 200
                assert direct.content == first.content == second.content
                assert first.headers["content-type"] == second.headers["content-type"] == direct.headers["content-type"]
                assert http.get(origin + "/legacy/unmapped").text == "legacy fallback"
        finally:
            process.terminate()
            process.communicate(timeout=10)
