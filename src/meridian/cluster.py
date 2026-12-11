"""Fleet configuration data model.

Uses a single cluster-wide manifest instead of per-server credential files.
People live in the control service's SQLite database; this file stores topology,
service access and resumable deployment checkpoints.

YAML persistence (load/save/serialize) lives in ``cluster_persistence.py``.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Self
from urllib.parse import quote, urlsplit

from meridian.binary_pins import BinaryPin
from meridian.core.inputs import is_ip, validate_optional_transport_path_value
from meridian.core.people_seeds import PeopleAdoption
from meridian.core.topology import SetupIntent

logger = logging.getLogger("meridian.cluster")


def _load_warning(message: str, *, details: list[str] | None = None) -> None:
    """Record cluster load warnings without importing CLI renderers."""
    if details:
        logger.warning("%s %s", message, " ".join(details))
    else:
        logger.warning("%s", message)


# 5: people are service-owned; legacy declarations become resumable adoption seeds (#95).
CURRENT_CLUSTER_VERSION = 5


class ClusterConfigExternallyModifiedError(RuntimeError):
    """cluster.yml was modified on disk between load() and save().

    Raised so callers don't silently clobber the user's (or another
    process's) writes. Most callers should surface the error and ask
    the user to retry after reloading.
    """


@dataclass
class PanelConfig:
    """Control-service access, including legacy panel credentials retained until migration."""

    url: str = ""  # Panel HTTPS endpoint (e.g., https://panel.example.com)
    api_token: str = field(default="", repr=False)  # Remnawave JWT API token (long-lived)
    admin_user: str = ""  # Panel admin username (for recovery login)
    admin_pass: str = field(default="", repr=False)  # Panel admin password (for recovery login)
    server_ip: str = ""  # IP where panel is deployed
    ssh_user: str = "root"
    ssh_port: int = 22
    secret_path: str = ""  # nginx reverse proxy path to panel
    sub_path: str = ""  # subscription endpoint path
    deployed_with: str = ""  # Meridian CLI version
    _extra: dict[str, Any] = field(default_factory=dict, repr=False)

    def public_base_url(self) -> str:
        """Scheme, host, and connection-page path that public links start with; empty when unknown."""
        if not self.url or not self.sub_path:
            return ""
        parsed = urlsplit(self.url)
        return f"{parsed.scheme}://{parsed.netloc}/{self.sub_path}"

    def subscription_url(self, short_uuid: str) -> str:
        """Public subscription URL for a user; empty when it cannot be built.

        Lives under the connection-page path (``sub_path``) so links shared
        with end users never reveal the admin panel's secret path.
        """
        if not self.url or not self.sub_path or not short_uuid:
            return ""
        parsed = urlsplit(self.url)
        return f"{parsed.scheme}://{parsed.netloc}/{self.sub_path}/sub/{quote(short_uuid, safe='')}"

    @property
    def display_url(self) -> str:
        """Panel URL with trailing slash for browser compatibility."""
        if not self.url:
            return ""
        return self.url.rstrip("/") + "/"


@dataclass
class BrandingConfig:
    """Server branding for connection pages."""

    server_name: str = ""  # display name (e.g., "Alice's VPN")
    icon: str = ""  # emoji or data URI
    color: str = ""  # palette name (ocean, sunset, forest, lavender, rose, slate)
    _extra: dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class SubscriptionPageConfig:
    """Remnawave subscription page deployment config."""

    enabled: bool = True
    path: str = ""  # nginx proxy path (random hex, generated on first deploy)
    deployed: bool = False  # whether the container has been deployed
    _extra: dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class TelegramConfig:
    """Optional Telegram bot notifications — passed through to Remnawave backend.

    All fields are optional. When ``bot_token`` is set, notifications are
    enabled in the panel's .env on next deploy/redeploy. Chat IDs use the
    ``chat_id`` or ``chat_id:thread_id`` format per Remnawave docs.
    """

    bot_token: str = field(default="", repr=False)
    notify_users: str = ""  # chat_id or chat_id:thread_id
    notify_nodes: str = ""
    notify_crm: str = ""
    notify_service: str = ""
    notify_tblocker: str = ""
    _extra: dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class RealityKeyBinding:
    """Atomic Reality key material retained for one workload server."""

    public_key: str = ""
    private_key: str = field(default="", repr=False)
    short_id: str = ""
    _extra: dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class WorkloadBinding:
    """Generation-scoped remote bindings for one effective Xray workload."""

    id: str = ""
    kind: Literal["exit", "routing_gateway"] = "exit"
    generation: int = 0
    active: bool = True
    server_refs: list[str] = field(default_factory=list)
    config_profile_uuid: str = ""
    config_profile_name: str = ""
    node_uuids: dict[str, str] = field(default_factory=dict)
    inbound_uuids: dict[str, str] = field(default_factory=dict)
    host_uuids: dict[str, str] = field(default_factory=dict)
    reality_keys: dict[str, RealityKeyBinding] = field(default_factory=dict, repr=False)
    desired_hash: str = ""
    adopted: bool = False
    _extra: dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class ManagedResourceBinding:
    """Observed remote identity for one compiled logical resource generation."""

    logical_id: str = ""
    resource_kind: str = ""
    generation: int = 0
    remote_id: str = ""
    desired_hash: str = ""
    observed_hash: str = ""
    active: bool = False
    adopted: bool = False
    server_ref: str = ""  # host owning server-side artifacts, needed to retire them
    cut_off_on_retire: bool = False
    _extra: dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class ResourceAllocation:
    """Stable compiler allocation persisted across observation and apply."""

    logical_id: str = ""
    server_ref: str = ""
    transport: Literal["tcp", "udp", "none"] = "none"
    port: int = 0
    path: str = ""
    tag: str = ""
    _extra: dict[str, Any] = field(default_factory=dict, repr=False)


# `meridian migrate` checkpoints, in order: each names the last step that finished.
MigrationStep = Literal["started", "backed_up", "imported", "cut_over", "applied", "done"]
MIGRATION_STEPS: tuple[MigrationStep, ...] = ("started", "backed_up", "imported", "cut_over", "applied", "done")


@dataclass
class ControlMigration:
    """Progress of moving a Remnawave fleet onto Meridian's own control service (`meridian migrate`).

    A re-run continues after `step`; `done` makes it a no-op. The service token lives
    here only until the cut-over moves it into `panel.api_token`.
    """

    step: MigrationStep = "started"
    started_at: str = ""
    finished_at: str = ""
    backup_dir: str = ""  # on the deployer, under the Meridian home
    server_backup_dir: str = ""  # on the control server; teardown never deletes it
    service_token: str = field(default="", repr=False)
    imported_users: list[str] = field(default_factory=list)
    _extra: dict[str, Any] = field(default_factory=dict, repr=False)

    def reached(self, step: MigrationStep) -> bool:
        """Whether `step` has finished."""
        return step_reached(MIGRATION_STEPS, self.step, step)


# `meridian restore` checkpoints, in order: each names the last step that finished.
RestoreStep = Literal["started", "staged", "loaded", "installed", "applied", "done"]
RESTORE_STEPS: tuple[RestoreStep, ...] = ("started", "staged", "loaded", "installed", "applied", "done")


@dataclass
class ControlRestore:
    """Progress of rebuilding the control service on another server from a snapshot (`meridian restore`).

    A re-run continues after `step`; once `done`, the next restore starts a new record.
    `staged_database` (plaintext, 0600 on the deployer) exists only between `staged` and `loaded`.
    """

    step: RestoreStep = "started"
    started_at: str = ""
    finished_at: str = ""
    snapshot: str = ""  # the snapshot file restored from
    from_server_ref: str = ""
    from_address: str = ""
    to_server_ref: str = ""
    fleet_epoch: int = 0  # the epoch the restored service starts at
    staged_database: str = ""
    staged_sha256: str = ""
    profile_declarations_hash: str = ""  # reviewed profile declarations, retained after the staged database goes
    links_change: bool = False  # bare-IP control: every subscription URL names the new address
    _extra: dict[str, Any] = field(default_factory=dict, repr=False)

    def reached(self, step: RestoreStep) -> bool:
        return step_reached(RESTORE_STEPS, self.step, step)


def step_reached(steps: tuple[str, ...], current: str, step: str) -> bool:
    """Whether checkpoint `step` has finished when `current` is the last one that did."""
    return steps.index(current) >= steps.index(step)


ActionCheckpointStatus = Literal["pending", "running", "unknown", "succeeded", "failed", "skipped", "cancelled"]


@dataclass
class ActionCheckpoint:
    """Compact durable checkpoint for one immutable resource action."""

    idempotency_key: str = ""
    resource_id: str = ""
    expected_hash: str = ""
    generation: int = 0
    status: ActionCheckpointStatus = "pending"
    attempts: int = 0
    observed_hash: str = ""
    remote_id: str = ""
    last_error: str = ""
    updated_at: str = ""
    _extra: dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class ClusterConfig:
    """Fleet-wide configuration — the sole local state for Meridian 4.0.

    Stored as cluster.yml in Meridian's home directory. One file replaces per-server proxy.yml.
    Live person state belongs to the control service; adoption seeds are temporary.
    """

    version: int = CURRENT_CLUSTER_VERSION
    panel: PanelConfig = field(default_factory=PanelConfig)
    branding: BrandingConfig = field(default_factory=BrandingConfig)
    # Subscription page container path and deployment evidence (set by provisioning).
    subscription_page: SubscriptionPageConfig | None = None
    # Telegram notifications (None = not configured, disable in panel)
    telegram: TelegramConfig | None = None
    # `meridian migrate` checkpoints (None = never started).
    control_migration: ControlMigration | None = None
    # `meridian restore` checkpoints (None = never restored).
    control_restore: ControlRestore | None = None
    people_adoption: PeopleAdoption | None = None
    # Workload-scoped topology and durable compiled-resource state.
    topology_intent: SetupIntent | None = None
    # Sticky fact, saved immediately before sending named profiles to the service.
    access_profiles_used: bool = False
    workloads: list[WorkloadBinding] = field(default_factory=list)
    managed_bindings: dict[str, ManagedResourceBinding] = field(default_factory=dict)
    allocations: dict[str, ResourceAllocation] = field(default_factory=dict)
    action_checkpoints: dict[str, ActionCheckpoint] = field(default_factory=dict)
    # A Remnawave fleet's saved image pins, kept only until `meridian migrate` clears them.
    image_pins: dict[str, str] = field(default_factory=dict)
    # Newer server binaries (Realm) `fleet upgrade` recorded; see binary_pins.effective_binary_pins.
    binary_pins: dict[str, BinaryPin] = field(default_factory=dict)
    # Random ID shared by every copy of this fleet's state; the control server's
    # apply fence refuses copies with another ID (see state_fence.py).
    fleet_id: str = ""
    active_generation: int = 0
    active_plan_hash: str = ""
    pending_generation: int = 0
    pending_plan_hash: str = ""
    _extra: dict[str, Any] = field(default_factory=dict, repr=False)
    _readonly: bool = field(default=False, repr=False)
    _lock: Any = field(default=None, repr=False)  # threading.RLock for parallel save safety
    # mtime_ns of cluster.yml at load time — used to detect external edits
    # during a long-running apply (save() refuses to clobber if file changed).
    _loaded_mtime_ns: int | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        import threading

        if self._lock is None:
            # RLock (reentrant) so handlers that mutate cluster + save() in
            # one locked region don't deadlock against save()'s own lock.
            self._lock = threading.RLock()

    @classmethod
    def load(cls, path: Path | None = None) -> ClusterConfig:
        """Load from cluster.yml. Returns empty config if file doesn't exist."""
        from meridian.cluster_persistence import load_cluster

        return load_cluster(path)

    def save(self, path: Path | None = None) -> None:
        """Write to cluster.yml (atomic via tempfile+rename).

        Thread-safe: acquires an internal lock to prevent concurrent
        saves from parallel node provisioning.
        """
        from meridian.cluster_persistence import save_cluster

        save_cluster(self, path)

    def clone(self) -> Self:
        """Return an isolated in-memory copy with an independent save lock."""
        import copy
        import threading

        return copy.deepcopy(
            self,
            {id(self._lock): threading.RLock()},
        )

    def validate(self) -> list[str]:
        """Validate cluster config consistency. Returns list of error strings (empty = valid)."""
        errors: list[str] = []
        if self.is_configured:
            if not self.panel.url:
                errors.append("panel.url is empty but cluster is marked as configured")
            if not self.panel.api_token:
                errors.append("panel.api_token is empty but cluster is marked as configured")

        # Panel server_ip
        if self.panel.server_ip and not is_ip(self.panel.server_ip):
            errors.append(f"panel.server_ip is not a valid IP: {self.panel.server_ip}")

        # Panel ssh_port
        if not _is_valid_port(self.panel.ssh_port):
            errors.append(f"panel.ssh_port is out of range: {self.panel.ssh_port}")

        # Panel URL format
        if self.panel.url:
            from urllib.parse import urlparse

            parsed = urlparse(self.panel.url)
            if parsed.scheme not in ("http", "https") or not parsed.netloc:
                errors.append(f"panel.url is not a valid HTTP(S) URL: {self.panel.url}")

        workload_keys: set[tuple[str, int]] = set()
        active_workloads: set[str] = set()
        for i, workload in enumerate(self.workloads):
            label = f"workloads[{i}]"
            workload_key = (workload.id, workload.generation)
            if not workload.id:
                errors.append(f"{label}.id is empty")
            elif workload_key in workload_keys:
                errors.append(f"{label} duplicates workload generation {workload.id}@{workload.generation}")
            workload_keys.add(workload_key)
            if workload.active:
                if workload.id in active_workloads:
                    errors.append(f"{label}: workload {workload.id} has multiple active generations")
                active_workloads.add(workload.id)
            if workload.generation < 0:
                errors.append(f"{label}.generation cannot be negative")
            if workload.config_profile_uuid and not _is_valid_uuid(workload.config_profile_uuid):
                errors.append(f"{label}.config_profile_uuid is not a valid UUID: {workload.config_profile_uuid}")
            for server_ref, node_uuid in workload.node_uuids.items():
                if node_uuid and not _is_valid_uuid(node_uuid):
                    errors.append(f"{label}.node_uuids[{server_ref}] is not a valid UUID: {node_uuid}")
            for protocol, inbound_uuid in workload.inbound_uuids.items():
                if inbound_uuid and not _is_valid_uuid(inbound_uuid):
                    errors.append(f"{label}.inbound_uuids[{protocol}] is not a valid UUID: {inbound_uuid}")
            for server_ref, keys in workload.reality_keys.items():
                present = [bool(keys.public_key), bool(keys.private_key), bool(keys.short_id)]
                if any(present) and not all(present):
                    errors.append(
                        f"{label}.reality_keys[{server_ref}] must contain public, private, and short-ID values"
                    )
            if workload.desired_hash and re.fullmatch(r"[0-9a-f]{64}", workload.desired_hash) is None:
                errors.append(f"{label}.desired_hash is not a SHA-256 hash")

        for key, binding in self.managed_bindings.items():
            if not isinstance(binding.cut_off_on_retire, bool):
                errors.append(f"managed_bindings[{key}].cut_off_on_retire must be a boolean")
            elif binding.cut_off_on_retire and binding.resource_kind != "control_user":
                errors.append(f"managed_bindings[{key}].cut_off_on_retire applies only to control users")
            if key != f"{binding.logical_id}@{binding.generation}":
                errors.append(f"managed_bindings[{key}] key does not match its logical ID and generation")
            if binding.desired_hash and re.fullmatch(r"[0-9a-f]{64}", binding.desired_hash) is None:
                errors.append(f"managed_bindings[{key}].desired_hash is not a SHA-256 hash")
            if binding.observed_hash and re.fullmatch(r"[0-9a-f]{64}", binding.observed_hash) is None:
                errors.append(f"managed_bindings[{key}].observed_hash is not a SHA-256 hash")

        for key, allocation in self.allocations.items():
            if key != allocation.logical_id:
                errors.append(f"allocations[{key}] key does not match logical_id")
            if allocation.port and not _is_valid_port(allocation.port):
                errors.append(f"allocations[{key}].port is out of range: {allocation.port}")
            _append_path_error(errors, f"allocations[{key}].path", allocation.path)

        for key, checkpoint in self.action_checkpoints.items():
            if key != checkpoint.idempotency_key:
                errors.append(f"action_checkpoints[{key}] key does not match idempotency_key")
            if checkpoint.expected_hash and re.fullmatch(r"[0-9a-f]{64}", checkpoint.expected_hash) is None:
                errors.append(f"action_checkpoints[{key}].expected_hash is not a SHA-256 hash")
            if checkpoint.observed_hash and re.fullmatch(r"[0-9a-f]{64}", checkpoint.observed_hash) is None:
                errors.append(f"action_checkpoints[{key}].observed_hash is not a SHA-256 hash")
            if checkpoint.attempts < 0:
                errors.append(f"action_checkpoints[{key}].attempts cannot be negative")

        for field_name, value in (
            ("active_plan_hash", self.active_plan_hash),
            ("pending_plan_hash", self.pending_plan_hash),
        ):
            if value and re.fullmatch(r"[0-9a-f]{64}", value) is None:
                errors.append(f"{field_name} is not a SHA-256 hash")
        if self.active_generation < 0 or self.pending_generation < 0:
            errors.append("cluster generations cannot be negative")
        if self.control_migration is not None and self.control_migration.step not in MIGRATION_STEPS:
            errors.append(f"control_migration.step is unknown: {self.control_migration.step}")
        if self.control_restore is not None and self.control_restore.step not in RESTORE_STEPS:
            errors.append(f"control_restore.step is unknown: {self.control_restore.step}")
        if self.control_restore is not None:
            declarations = self.control_restore.profile_declarations_hash
            if not isinstance(declarations, str) or (
                declarations and re.fullmatch(r"[0-9a-f]{64}", declarations) is None
            ):
                errors.append("control_restore.profile_declarations_hash must be empty or a SHA-256 hash")

        return errors

    def backup(self, path: Path | None = None) -> None:
        """Copy cluster.yml to cluster.yml.bak before mutations."""
        from meridian.cluster_persistence import backup_cluster

        backup_cluster(path)

    @property
    def has_used_access_profiles(self) -> bool:
        """Declarations sent to the service require live evidence, even after their removal."""
        return self.access_profiles_used

    @property
    def runs_control_service(self) -> bool:
        """True when Meridian's own control service, not Remnawave, holds this fleet's users (#95)."""
        return self.topology_intent is not None and self.topology_intent.control.backend == "meridian"

    @property
    def is_configured(self) -> bool:
        """Whether the cluster has a panel configured."""
        return bool(self.panel.url and self.panel.api_token)

    def secret_values(self) -> tuple[str, ...]:
        """Saved values that must never appear in diagnostic text, such as server logs.

        Paths are included because they show up bare in request lines, where
        no pattern-based redaction can recognize them.
        """
        values = [
            self.panel.api_token,
            self.panel.admin_pass,
            self.panel.secret_path,
            self.panel.sub_path,
            self.subscription_page.path if self.subscription_page else "",
            self.telegram.bot_token if self.telegram else "",
            self.control_migration.service_token if self.control_migration else "",
            *(keys.private_key for workload in self.workloads for keys in workload.reality_keys.values()),
            *(allocation.path for allocation in self.allocations.values()),
        ]
        if self.topology_intent is not None:
            values.extend(path.path for exit_ in self.topology_intent.exits for path in exit_.paths)
            values.extend(
                exit_.telegram_web_proxy.base_path
                for exit_ in self.topology_intent.exits
                if exit_.telegram_web_proxy is not None
            )
        return tuple(dict.fromkeys(value for value in values if value))


def _is_valid_uuid(s: str) -> bool:
    """Check if a string matches UUID format (lowercase or uppercase hex)."""
    import re

    return bool(
        re.match(
            r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
            s,
            re.IGNORECASE,
        )
    )


def _is_valid_port(port: int) -> bool:
    """Check if a port number is in the valid range."""
    return isinstance(port, int) and 1 <= port <= 65535


def _append_path_error(errors: list[str], field_name: str, value: str) -> None:
    if not value:
        return
    try:
        normalized = validate_optional_transport_path_value(value)
    except ValueError as exc:
        errors.append(f"{field_name} is invalid: {exc}")
        return
    if normalized != value:
        errors.append(f"{field_name} must be relative without a leading slash")
