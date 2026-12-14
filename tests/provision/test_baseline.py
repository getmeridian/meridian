"""Tests for the shared server-baseline recipe."""

from __future__ import annotations

import pytest

from meridian.provision import (
    build_server_baseline_checks,
    build_server_baseline_steps,
    build_setup_steps,
)
from meridian.provision.steps import ProvisionContext
from tests.support.control_service import bootstrap_context


@pytest.mark.parametrize(
    ("harden", "expected_names"),
    [
        (
            False,
            [
                "Check disk space",
                "Install system packages",
                "Enable automatic security updates",
                "Set timezone to UTC",
                "Enable BBR congestion control",
            ],
        ),
        (
            True,
            [
                "Check disk space",
                "Install system packages",
                "Enable automatic security updates",
                "Set timezone to UTC",
                "Harden SSH configuration",
                "Configure fail2ban",
                "Enable BBR congestion control",
                "Configure firewall",
            ],
        ),
    ],
)
def test_server_baseline_preserves_order(harden: bool, expected_names: list[str]) -> None:
    ctx = ProvisionContext(ip="198.51.100.1", harden=harden)

    steps = build_server_baseline_steps(ctx, install_docker=False)

    assert [step.name for step in steps] == expected_names


def test_server_baseline_appends_docker_only_when_requested() -> None:
    ctx = ProvisionContext(ip="198.51.100.1")

    without_docker = build_server_baseline_steps(ctx, install_docker=False)
    with_docker = build_server_baseline_steps(ctx, install_docker=True)

    assert [step.name for step in with_docker[:-1]] == [step.name for step in without_docker]
    docker = with_docker[-1]
    assert docker.name == "Install Docker"


def test_declarative_baseline_leaves_public_ports_to_compiled_firewall_resources() -> None:
    ctx = ProvisionContext(ip="198.51.100.1", harden=True)

    checks = build_server_baseline_checks(ctx, install_docker=False)

    assert "https_firewall" not in {check.name for check in checks}
    assert "hysteria_firewall" not in {check.name for check in checks}


@pytest.mark.parametrize("harden", [False, True])
def test_setup_recipe_runs_the_whole_baseline_without_docker_first(harden: bool) -> None:
    ctx = bootstrap_context(harden=harden)
    baseline = build_server_baseline_steps(ctx, install_docker=False)

    names = [step.name for step in build_setup_steps(ctx)]

    assert names[: len(baseline)] == [step.name for step in baseline]


def test_docker_check_reports_missing_docker_as_drift_in_a_real_shell(tmp_path) -> None:
    # A relay's baseline has no Docker; when the server gains an exit role the
    # check must say "not installed" (exit 1), not "inspection tool missing" (127).
    import subprocess

    from meridian.reconciler.server_evidence import baseline_check_command

    check = next(
        check
        for check in build_server_baseline_checks(
            ProvisionContext(ip="198.51.100.1", harden=False), install_docker=True
        )
        if check.name == "docker"
    )
    result = subprocess.run(
        ["/bin/bash", "-c", baseline_check_command(check.name, check.command)],
        env={"PATH": str(tmp_path)},
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 1
    assert "not found" not in result.stderr


def test_firewall_check_reports_missing_ufw_as_drift_in_a_real_shell(tmp_path) -> None:
    # Stock Debian ships without ufw; the baseline installs it, so absence is drift.
    import subprocess

    from meridian.reconciler.server_evidence import baseline_check_command

    check = next(
        check
        for check in build_server_baseline_checks(
            ProvisionContext(ip="198.51.100.1", harden=True), install_docker=False
        )
        if check.name == "firewall"
    )
    result = subprocess.run(
        ["/bin/bash", "-c", baseline_check_command(check.name, check.command)],
        env={"PATH": str(tmp_path)},
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 1
    assert "not found" not in result.stderr


def test_server_baseline_checks_egress_addresses_in_steps_and_real_shell(tmp_path) -> None:
    import stat
    import subprocess
    from unittest.mock import MagicMock

    from meridian.provision.common import CheckEgressAddresses, parse_host_interface_addresses
    from meridian.reconciler.server_evidence import baseline_check_command
    from meridian.ssh import CommandResult

    ctx = ProvisionContext(ip="198.51.100.1", harden=False)
    steps = build_server_baseline_steps(ctx, install_docker=False, required_addresses=["198.51.100.20"])
    assert [step.name for step in steps[:2]] == ["Check disk space", "Check egress addresses"]

    ip_output = (
        "1: lo    inet 127.0.0.1/8 scope host lo\\       valid_lft forever preferred_lft forever\n"
        "2: eth0    inet 198.51.100.10/24 brd 198.51.100.255 scope global eth0\\       valid_lft forever\n"
        "2: eth0    inet 198.51.100.20/32 scope global eth0\\       valid_lft forever\n"
        "2: eth0    inet6 2001:0db8::2/64 scope global\\       valid_lft forever\n"
    )
    assert parse_host_interface_addresses(ip_output) == {"127.0.0.1", "198.51.100.10", "198.51.100.20", "2001:db8::2"}

    conn = MagicMock()
    conn.run.return_value = CommandResult(args="ip -o addr show", returncode=0, stdout=ip_output, stderr="")
    assert CheckEgressAddresses(["198.51.100.20", "2001:db8::2"]).run(conn, ctx).status == "ok"
    missing = CheckEgressAddresses(["198.51.100.99"]).run(conn, ctx)
    assert missing.status == "failed"
    assert "198.51.100.99" in missing.detail

    # Real-shell read-only baseline check: present -> 0, absent -> 1 (drift), missing `ip` -> 127 (unavailable).
    import shlex

    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    fake_ip = fake_bin / "ip"
    fake_ip.write_text(f"#!/bin/sh\nprintf '%s' {shlex.quote(ip_output)}\n", encoding="utf-8")
    fake_ip.chmod(fake_ip.stat().st_mode | stat.S_IXUSR)

    checks = {
        check.name: check
        for check in build_server_baseline_checks(
            ctx,
            install_docker=False,
            required_addresses=["198.51.100.20", "198.51.100.99"],
        )
    }
    env_with_ip = {"PATH": f"{fake_bin}:/usr/bin:/bin"}
    ok_res = subprocess.run(
        [
            "/bin/bash",
            "-c",
            baseline_check_command("egress_address:198.51.100.20", checks["egress_address:198.51.100.20"].command),
        ],
        env=env_with_ip,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ok_res.returncode == 0

    drift_res = subprocess.run(
        [
            "/bin/bash",
            "-c",
            baseline_check_command("egress_address:198.51.100.99", checks["egress_address:198.51.100.99"].command),
        ],
        env=env_with_ip,
        capture_output=True,
        text=True,
        check=False,
    )
    assert drift_res.returncode == 1

    no_ip_res = subprocess.run(
        [
            "/bin/bash",
            "-c",
            baseline_check_command("egress_address:198.51.100.20", checks["egress_address:198.51.100.20"].command),
        ],
        env={"PATH": str(tmp_path)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert no_ip_res.returncode == 127
