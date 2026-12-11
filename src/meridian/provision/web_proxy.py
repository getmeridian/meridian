"""Telegram WEB proxy runtime provisioner (`telemt` static musl binary installed as `/usr/local/bin/netweb`)."""

from __future__ import annotations

import re
import shlex
from collections.abc import Mapping
from dataclasses import dataclass, field

from meridian.config import TELEMT_GITHUB_URL, TELEMT_SHA256, TELEMT_VERSION, WEB_PROXY_BINARY_PATH
from meridian.host_runtime import WEB_PROXY_STATE_DIR
from meridian.provision.steps import StepResult
from meridian.ssh import ServerConnection

_TELEMT_VERSION_RE = re.compile(
    r"^\s*telemt\s+(\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?)(?=\s|$)",
    re.IGNORECASE,
)


@dataclass
class WebProxyContext:
    """Pinned version and checksums for installing the WEB proxy binary over SSH."""

    telemt_version: str = TELEMT_VERSION
    telemt_sha256: Mapping[str, str] = field(default_factory=lambda: dict(TELEMT_SHA256))


def parse_telemt_version(output: str) -> str:
    """Extract Telemt's semver from ``netweb --version`` output."""
    match = _TELEMT_VERSION_RE.match(output)
    return match.group(1) if match is not None else ""


class InstallWebProxy:
    """Download Telemt from GitHub releases, verify SHA-256, and install as ``WEB_PROXY_BINARY_PATH``."""

    name = "Install WEB proxy runtime"

    def run(self, conn: ServerConnection, ctx: WebProxyContext) -> StepResult:
        binary = shlex.quote(WEB_PROXY_BINARY_PATH)
        state_dir = shlex.quote(WEB_PROXY_STATE_DIR)

        check = conn.run(f"{binary} --version 2>/dev/null", timeout=15)
        if check.returncode == 0 and parse_telemt_version(check.stdout) == ctx.telemt_version:
            mkdir = conn.run(f"install -d -m 700 {state_dir}", timeout=15)
            if mkdir.returncode != 0:
                return StepResult(name=self.name, status="failed", detail="cannot create state directory")
            return StepResult(name=self.name, status="ok", detail=f"v{ctx.telemt_version} already installed")

        arch_result = conn.run("uname -m", timeout=15)
        if arch_result.returncode != 0:
            return StepResult(name=self.name, status="failed", detail="cannot detect architecture")

        arch = arch_result.stdout.strip()
        if arch == "x86_64":
            target = "x86_64-linux-musl"
        elif arch in ("aarch64", "arm64"):
            target = "aarch64-linux-musl"
        else:
            return StepResult(name=self.name, status="failed", detail=f"unsupported arch: {arch}")

        expected_hash = ctx.telemt_sha256.get(target, "")
        if not expected_hash:
            return StepResult(
                name=self.name,
                status="failed",
                detail=f"no checksum pinned for v{ctx.telemt_version} on {target}",
            )

        url = f"{TELEMT_GITHUB_URL}/{ctx.telemt_version}/telemt-{target}.tar.gz"
        q_url = shlex.quote(url)
        download = conn.run(f"curl -fsSL {q_url} -o /tmp/netweb.tar.gz", timeout=120)
        if download.returncode != 0:
            return StepResult(
                name=self.name,
                status="failed",
                detail=f"download failed: {download.stderr.strip()[:200]}",
            )

        digest = conn.run("sha256sum /tmp/netweb.tar.gz | cut -d' ' -f1", timeout=15)
        actual_hash = digest.stdout.strip()
        if actual_hash != expected_hash:
            conn.run("rm -f /tmp/netweb.tar.gz", timeout=15)
            return StepResult(
                name=self.name,
                status="failed",
                detail=f"checksum mismatch: expected {expected_hash[:16]}..., got {actual_hash[:16]}...",
            )

        extract = conn.run('d=$(mktemp -d) && tar xzf /tmp/netweb.tar.gz -C "$d" && echo "$d"', timeout=30)
        stage = extract.stdout.strip().splitlines()[-1] if extract.stdout.strip() else ""
        if extract.returncode != 0 or not stage.startswith("/"):
            conn.run("rm -f /tmp/netweb.tar.gz", timeout=15)
            return StepResult(
                name=self.name,
                status="failed",
                detail=f"extract failed: {extract.stderr.strip()[:200]}",
            )

        q_stage = shlex.quote(stage)
        staged = conn.run(f"{q_stage}/telemt --version", timeout=15)
        if staged.returncode != 0 or parse_telemt_version(staged.stdout) != ctx.telemt_version:
            conn.run(f"rm -rf {q_stage} /tmp/netweb.tar.gz", timeout=15)
            return StepResult(
                name=self.name,
                status="failed",
                detail=f"staged binary failed version check: {staged.stderr.strip()[:200]}",
            )

        install_cmd = (
            f"install -d -m 700 {state_dir}"
            f" && install -m 755 {q_stage}/telemt {binary}.new"
            f" && mv -f {binary}.new {binary}"
            f" && rm -rf {q_stage} /tmp/netweb.tar.gz"
        )
        installed = conn.run(install_cmd, timeout=30)
        if installed.returncode != 0:
            conn.run(f"rm -rf {q_stage} /tmp/netweb.tar.gz {binary}.new", timeout=15)
            return StepResult(
                name=self.name,
                status="failed",
                detail=f"install failed: {installed.stderr.strip()[:200]}",
            )

        return StepResult(name=self.name, status="ok", detail=f"v{ctx.telemt_version} installed")
