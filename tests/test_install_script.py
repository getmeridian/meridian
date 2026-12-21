"""Verify install.sh default version bounds, CI beta stamping, and uv invocation."""

from __future__ import annotations

import hashlib
import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
INSTALL_SH = ROOT / "install.sh"
CI_WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"


def _ci_stamp_script() -> str:
    ci = yaml.safe_load(CI_WORKFLOW.read_text(encoding="utf-8"))
    steps = ci["jobs"]["website"]["steps"]
    return str(next(step["run"] for step in steps if step.get("name") == "Add the installer, version and checksum"))


def _make_executable(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _run_ci_stamp(tmp_path: Path, version: str) -> Path:
    work = tmp_path / f"stamp-{version}"
    dist = work / "website" / "dist"
    dist.mkdir(parents=True)
    shutil.copy2(INSTALL_SH, work / "install.sh")
    (work / "VERSION").write_text(f"{version}\n", encoding="utf-8")

    env = dict(os.environ)
    if shutil.which("sha256sum") is None:
        shim_dir = work / "shim-bin"
        shim_dir.mkdir()
        _make_executable(shim_dir / "sha256sum", '#!/usr/bin/env bash\nexec shasum -a 256 "$@"\n')
        env["PATH"] = f"{shim_dir}{os.pathsep}{env.get('PATH', '')}"

    subprocess.run(
        ["bash", "-eu", "-o", "pipefail", "-c", _ci_stamp_script()],
        cwd=work,
        env=env,
        check=True,
    )
    return dist


def _run_install_with_stub_uv(
    tmp_path: Path,
    script: Path,
    *,
    extra_env: dict[str, str] | None = None,
) -> tuple[subprocess.CompletedProcess[str], list[str]]:
    home = tmp_path / "home"
    (home / ".local" / "bin").mkdir(parents=True, exist_ok=True)
    bin_dir = tmp_path / "stub-bin"
    bin_dir.mkdir(exist_ok=True)
    uv_log = tmp_path / "uv-args.txt"

    _make_executable(
        bin_dir / "uv",
        f'#!/usr/bin/env bash\nprintf "%s\\n" "$@" > "{uv_log}"\nexit 0\n',
    )
    # Prevent install.sh from touching /usr/local/bin/meridian on a developer machine.
    _make_executable(bin_dir / "sudo", "#!/usr/bin/env bash\nexit 1\n")
    _make_executable(bin_dir / "meridian", '#!/usr/bin/env bash\necho "meridian 4.0.0"\n')

    env = {
        "HOME": str(home),
        "SHELL": "/bin/bash",
        "PATH": f"{bin_dir}{os.pathsep}/usr/bin:/bin",
        **(extra_env or {}),
    }
    result = subprocess.run(
        ["bash", str(script)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    args = uv_log.read_text(encoding="utf-8").splitlines() if uv_log.exists() else []
    return result, args


def test_install_script_syntax_and_default_range() -> None:
    subprocess.run(["bash", "-n", str(INSTALL_SH)], check=True)
    source = INSTALL_SH.read_text(encoding="utf-8")
    assert 'PYPI_PACKAGE="meridian-vpn>=4,<5"' in source
    assert 'MERIDIAN_DEFAULT_VERSION=""' in source


def test_ci_stamping_preserves_stable_checksum_parity_and_stamps_beta(tmp_path: Path) -> None:
    source_bytes = INSTALL_SH.read_bytes()
    source_sha = hashlib.sha256(source_bytes).hexdigest()

    stable_dist = _run_ci_stamp(tmp_path, "4.0.0")
    assert (stable_dist / "install.sh").read_bytes() == source_bytes
    assert (stable_dist / "version").read_text(encoding="utf-8").strip() == "4.0.0"
    assert (stable_dist / "SHA256SUMS").read_text(encoding="utf-8").split()[0] == source_sha

    beta_dist = _run_ci_stamp(tmp_path, "4.0.0b24")
    beta_text = (beta_dist / "install.sh").read_text(encoding="utf-8")
    assert 'MERIDIAN_DEFAULT_VERSION="4.0.0b24"' in beta_text
    assert 'MERIDIAN_DEFAULT_VERSION=""' not in beta_text
    assert (beta_dist / "version").read_text(encoding="utf-8").strip() == "4.0.0b24"
    beta_sha = hashlib.sha256((beta_dist / "install.sh").read_bytes()).hexdigest()
    assert (beta_dist / "SHA256SUMS").read_text(encoding="utf-8").split()[0] == beta_sha
    assert beta_sha != source_sha


def test_install_script_unpinned_installs_v4_range(tmp_path: Path) -> None:
    result, uv_args = _run_install_with_stub_uv(tmp_path, INSTALL_SH)
    assert result.returncode == 0, result.stderr
    assert uv_args == ["tool", "install", "meridian-vpn>=4,<5", "--upgrade"]


def test_install_script_respects_explicit_meridian_version(tmp_path: Path) -> None:
    result, uv_args = _run_install_with_stub_uv(
        tmp_path,
        INSTALL_SH,
        extra_env={"MERIDIAN_VERSION": "4.0.0"},
    )
    assert result.returncode == 0, result.stderr
    assert uv_args == ["tool", "install", "meridian-vpn==4.0.0", "--upgrade"]


def test_install_script_uses_stamped_beta_default_and_allows_override(tmp_path: Path) -> None:
    beta_dist = _run_ci_stamp(tmp_path, "4.0.0b24")
    stamped = beta_dist / "install.sh"

    default_run, default_args = _run_install_with_stub_uv(tmp_path / "beta-default", stamped)
    assert default_run.returncode == 0, default_run.stderr
    assert default_args == ["tool", "install", "meridian-vpn==4.0.0b24", "--upgrade"]

    override_run, override_args = _run_install_with_stub_uv(
        tmp_path / "beta-override",
        stamped,
        extra_env={"MERIDIAN_VERSION": "4.0.0"},
    )
    assert override_run.returncode == 0, override_run.stderr
    assert override_args == ["tool", "install", "meridian-vpn==4.0.0", "--upgrade"]


@pytest.mark.parametrize("bad_version", ["v4.0.0", "latest", "4.0.0;rm -rf /", ">=4,<5", "4.0"])
def test_install_script_rejects_invalid_version(tmp_path: Path, bad_version: str) -> None:
    result, uv_args = _run_install_with_stub_uv(
        tmp_path,
        INSTALL_SH,
        extra_env={"MERIDIAN_VERSION": bad_version},
    )
    assert result.returncode != 0
    assert "MERIDIAN_VERSION must look like 4.0.0" in result.stderr
    assert uv_args == []


@pytest.mark.parametrize("fallback", ["pipx", "pip3"])
def test_failed_uv_bootstrap_reports_output_and_respects_pip_refusal(tmp_path: Path, fallback: str) -> None:
    # Limit PATH so no real installer or sudo can run.
    commands = tmp_path / "bin"
    commands.mkdir()
    for name in ("sh", "awk", "mktemp", "rm", "basename", "cat"):
        (commands / name).symlink_to(shutil.which(name) or pytest.fail(name))
    checksum = "sha256sum" if shutil.which("sha256sum") else "shasum"
    (commands / checksum).symlink_to(shutil.which(checksum) or pytest.fail(checksum))
    _make_executable(commands / "curl", '#!/bin/sh\ncat "$HOME/bootstrap" > "$4"\n')
    bootstrap = b"echo bootstrap-output\necho bootstrap-error >&2\nexit 42\n"
    (tmp_path / "bootstrap").write_bytes(bootstrap)
    source = INSTALL_SH.read_text()
    pin = source.split('UV_INSTALLER_SHA256="')[1].split('"')[0]
    script = tmp_path / "install.sh"
    script.write_text(source.replace(pin, hashlib.sha256(bootstrap).hexdigest()))
    status = 0 if fallback == "pipx" else 1
    _make_executable(commands / fallback, f'#!/bin/sh\necho "$@" >> "$HOME/calls"\nexit {status}\n')
    result = subprocess.run(
        ["/bin/bash", str(script)],
        env={"HOME": str(tmp_path), "PATH": str(commands), "TMPDIR": str(tmp_path)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert "uv installer failed" in result.stderr
    assert "bootstrap-output" in result.stderr and "bootstrap-error" in result.stderr
    assert not list(tmp_path.glob("tmp.*"))
    assert result.returncode == status
    expected = (
        "install meridian-vpn>=4,<5 --force" if fallback == "pipx" else "install --user --upgrade meridian-vpn>=4,<5"
    )
    assert (tmp_path / "calls").read_text().splitlines() == [expected]


def test_guarded_bashrc_keeps_symlink_mode_and_noninteractive_path(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    target = tmp_path / "dotfiles bashrc"
    original = "case $- in *i*) ;; *) return ;; esac\necho interactive\n"
    target.write_text(original)
    target.chmod(0o640)
    profile = home / ".bashrc"
    profile.symlink_to(target)
    for _ in range(2):
        result, _ = _run_install_with_stub_uv(tmp_path, INSTALL_SH)
        assert result.returncode == 0, result.stderr
    assert profile.is_symlink()
    assert stat.S_IMODE(target.stat().st_mode) == 0o640
    assert target.read_text().endswith(original)
    assert target.read_text().count("# Meridian CLI") == 1
    path = subprocess.check_output(
        ["bash", "-c", 'source "$HOME/.bashrc"; echo "$PATH"'],
        env={"HOME": str(home), "PATH": "/usr/bin:/bin"},
        text=True,
    )
    assert path.strip() == f"{home}/.local/bin:/usr/bin:/bin"
