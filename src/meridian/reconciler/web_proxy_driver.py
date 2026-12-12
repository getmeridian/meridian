"""SSH driver for the optional Telegram WEB proxy runtime binary (`/usr/local/bin/netweb`).

The driver installs and pins the static musl `telemt` binary and its state directory.
Per-person TOML configuration and `netweb.service` lifecycle are managed live by `ctld`
and `netagent` so adding, disabling, expiring, or rotating a person propagates without SSH.
"""

from __future__ import annotations

import shlex
from typing import TYPE_CHECKING

from meridian.binary_pins import TELEMT_SHA256_PIN_PREFIX
from meridian.cluster import ManagedResourceBinding
from meridian.compiler.models import WebProxyRuntimePayload
from meridian.config import TELEMT_SHA256, TELEMT_VERSION, WEB_PROXY_BINARY_PATH
from meridian.host_runtime import WEB_PROXY_CONFIG, WEB_PROXY_STATE_DIR, WEB_PROXY_UNIT
from meridian.provision.web_proxy import InstallWebProxy, WebProxyContext, parse_telemt_version
from meridian.reconciler.resources import (
    ResourceAction,
    ResourceApplyReceipt,
    ResourceObservation,
    ResourceReconcileError,
    payload_of,
)
from meridian.reconciler.server_evidence import build_observation, require_available_evidence
from meridian.reconciler.server_support import (
    raise_if_step_timeout,
    runtime_pin,
    runtime_pin_group,
)

if TYPE_CHECKING:
    from meridian.reconciler.server_drivers import ServerDriverContext


class WebProxyRuntimeDriver:
    """Install, verify, and retire the pinned `netweb` binary and its state directory."""

    def __init__(self, context: ServerDriverContext) -> None:
        self.context = context

    def observe(
        self,
        action: ResourceAction,
        binding: ManagedResourceBinding | None,
    ) -> ResourceObservation:
        logical_id = action.resource.logical_id
        payload = payload_of(action, WebProxyRuntimePayload)
        conn = self.context.connection(payload.server_ref)
        binary = shlex.quote(WEB_PROXY_BINARY_PATH)
        state_dir = shlex.quote(WEB_PROXY_STATE_DIR)

        version = conn.run(f"{binary} --version 2>/dev/null", timeout=15)
        state = conn.run(f"test -d {state_dir}", timeout=15)
        expected_version = runtime_pin(self.context.plan, "telemt_version", TELEMT_VERSION)
        require_available_evidence(logical_id, version, "WEB proxy runtime version", missing_managed_binary=True)
        require_available_evidence(logical_id, state, "WEB proxy state directory")

        version_output = version.stdout if version.returncode == 0 else None
        state_exists = state.returncode == 0
        version_ok = version_output is not None and parse_telemt_version(version_output) == expected_version
        exists = version_output is not None and state_exists
        matches = exists and version_ok

        satisfied: set[str] = set()
        if exists:
            satisfied.add("exists")
        mismatches = [
            reason
            for reason in (
                "" if version_ok else f"WEB proxy runtime is not the pinned {expected_version}",
                "" if state_exists else f"{WEB_PROXY_STATE_DIR} is missing",
            )
            if reason
        ]
        return build_observation(
            action,
            remote_id=WEB_PROXY_BINARY_PATH,
            exists=exists,
            matches=matches,
            projection={
                "version": (version_output or "").strip(),
                "state_dir": state_exists,
            },
            satisfied=satisfied,
            mismatches=mismatches,
        )

    def apply(
        self,
        action: ResourceAction,
        binding: ManagedResourceBinding | None,
    ) -> ResourceApplyReceipt:
        payload = payload_of(action, WebProxyRuntimePayload)
        conn = self.context.connection(payload.server_ref)
        web_context = WebProxyContext(
            telemt_version=runtime_pin(self.context.plan, "telemt_version", TELEMT_VERSION),
            telemt_sha256=runtime_pin_group(self.context.plan, TELEMT_SHA256_PIN_PREFIX) or dict(TELEMT_SHA256),
        )
        installed = InstallWebProxy().run(conn, web_context)
        if installed.status == "failed":
            raise_if_step_timeout(action, installed)
            raise ResourceReconcileError(f"Could not install the WEB proxy runtime: {installed.detail}")
        return ResourceApplyReceipt(remote_id=WEB_PROXY_BINARY_PATH)

    def retire(self, binding: ManagedResourceBinding) -> None:
        conn = self.context.connection(binding.server_ref)
        unit = shlex.quote(WEB_PROXY_UNIT)
        unit_file = shlex.quote(f"/etc/systemd/system/{WEB_PROXY_UNIT}")
        binary = shlex.quote(WEB_PROXY_BINARY_PATH)
        config = shlex.quote(WEB_PROXY_CONFIG)
        state_dir = shlex.quote(WEB_PROXY_STATE_DIR)
        result = conn.run(
            f"systemctl disable --now {unit} >/dev/null 2>&1 || true;"
            f" rm -f {unit_file} {config} {binary};"
            f" rm -rf {state_dir};"
            f" systemctl daemon-reload >/dev/null 2>&1 || true;"
            f" systemctl reset-failed {unit} >/dev/null 2>&1 || true;"
            f" ! test -e {binary}",
            timeout=60,
        )
        require_available_evidence(
            binding.logical_id,
            result,
            f"the WEB proxy runtime's removal on {binding.server_ref}",
        )
        if result.returncode != 0:
            raise ResourceReconcileError(f"Could not retire WEB proxy runtime on {binding.server_ref}.")
