"""`meridian restore --to NEW-SERVER` (hidden while the control service is): rebuild the control server (#95).

For a control server that died or was seized: the newest snapshot in this context
(or `--snapshot FILE`), opened with this device's key or `--recovery-key`, becomes
the control service on NEW-SERVER at the next fleet epoch, and the normal reviewed
apply re-enrolls every agent. On a machine with no fleet files, the snapshot's own
copy of `cluster.yml` and `servers.json` is restored into the context first.
"""

from __future__ import annotations

import getpass
import sys
from collections.abc import Callable
from pathlib import Path

import typer
from rich.markup import escape

from meridian import config
from meridian.backup.keys import load_device_key, write_private
from meridian.backup.profile_restore import (
    load_deposited_cluster,
    review_restore_profiles,
    review_restored_profile_access,
)
from meridian.backup.pull import finished_restore, newer_saved_snapshot, saved_snapshots
from meridian.backup.restore import ControlRestorer, RestoreOutcome, RestoreReview, RestoreSource, check_snapshot_fleet
from meridian.cluster import ClusterConfig
from meridian.commands._helpers import apply_reviewed_intent, load_cluster, persist_reviewed_apply
from meridian.commands.backup import offer_device_revocation, offer_token_revocation
from meridian.commands.panel import print_panel_access
from meridian.console import confirm, err_console, fail, has_tty, info, ok, warn
from meridian.control.client import ControlServiceError
from meridian.control.restore import read_deployer_state
from meridian.control.snapshot import Snapshot, decrypt_snapshot
from meridian.core.errors import MeridianError
from meridian.core.setup import SetupDraft
from meridian.core.topology import SetupIntent
from meridian.servers import ServerRegistry
from meridian.setup.runtime import SetupRuntime


def run(
    to: str,
    *,
    snapshot: str = "",
    recovery_key: bool = False,
    force: bool = False,
    yes: bool = False,
    user: str = "",
    ssh_port: int = 0,
    name: str = "",
) -> None:
    from meridian.commands.resolve import resolve_server
    from meridian.commands.server import register_server

    cluster = load_cluster()
    restore = cluster.control_restore
    staged_resume = restore is not None and restore.step != "done" and restore.reached("staged")
    if staged_resume and restore is not None:
        source = (
            RestoreSource(Path(restore.snapshot), None)
            if restore.profile_declarations_hash
            else _open_snapshot(snapshot or restore.snapshot, recovery_key=recovery_key)
        )
    else:
        source = _open_snapshot(snapshot, recovery_key=recovery_key)
    try:
        if source.snapshot is not None and (cluster.fleet_id or cluster.topology_intent is not None or staged_resume):
            check_snapshot_fleet(source, cluster.fleet_id)
        if not staged_resume:
            cluster = _fleet_state(cluster, source.snapshot)
        review_restore_profiles(cluster, source.snapshot.database if source.snapshot is not None else None)
    except MeridianError as exc:
        fail(exc)
    registry = ServerRegistry(config.SERVER_PROFILES_FILE)
    target = register_server(registry, resolve_server(registry, explicit_ip=to, user=user, port=ssh_port), name=name)
    restorer = ControlRestorer(cluster, registry, persist=persist_reviewed_apply, on_step=info)
    try:
        review = restorer.review(target, source, force=force)
    except MeridianError as exc:
        fail(exc)
    _render(review, registry)
    question = "Restore the control service now?"
    if review.takeover:
        question = f"Take this fleet over from context {', '.join(sorted(review.takeover))} and restore now?"
    if not yes and not confirm(question, default=False):
        if not has_tty():
            err_console.print("  [dim]No terminal to confirm on; pass --yes to restore without asking.[/dim]")
        raise typer.Exit(1)

    def apply(state: ClusterConfig, intent: SetupIntent, before_retirement: Callable[[], None] | None = None) -> None:
        try:
            setup = SetupRuntime(registry, cluster_loader=lambda: state).review(SetupDraft.from_intent(intent))
            access_review = review_restored_profile_access(state, setup.plan)
        except MeridianError as exc:
            fail(exc)
        apply_reviewed_intent(
            state,
            registry,
            intent,
            failure="The restored fleet did not finish applying",
            before_retirement=before_retirement,
            hint="Run the same `meridian restore` again; it continues from here.",
            expected_plan_hash=setup.review_hash,
            access_review_hash=access_review.access_hash if access_review is not None else None,
        )

    try:
        outcome = restorer.run(review, apply)
    except MeridianError as exc:
        fail(exc)
    _done(outcome)
    _hand_back(cluster, ask=not yes and has_tty())


def _hand_back(cluster: ClusterConfig, *, ask: bool) -> None:
    """What the owner needs next: a setup link for the restored panel, and a say over other computers' keys."""
    try:
        # A snapshot never carries owner credentials, so the restored panel always needs a new owner.
        print_panel_access(cluster, setup_link=False)
    except ControlServiceError as exc:
        warn(f"Could not reach the web panel: {exc}. Its setup link: meridian panel")
    offer_device_revocation(cluster, ask=ask)
    offer_token_revocation(cluster, ask=ask)


def _open_snapshot(explicit: str, *, recovery_key: bool) -> RestoreSource:
    if explicit:
        path = Path(explicit).expanduser()
    else:
        saved = saved_snapshots()
        if not saved:
            fail(
                f"No snapshots in {config.HOME_DISPLAY}/snapshots",
                hint="Name one with --snapshot FILE (a copy from another machine or an offsite store).",
                hint_type="user",
            )
        path = saved[0]
    try:
        blob = path.read_bytes()
    except OSError as exc:
        fail(f"Cannot read {path}: {exc}", hint_type="user")
    if recovery_key:
        keys = [_read_recovery_key()]
    else:
        try:
            device = load_device_key()
        except MeridianError as exc:
            fail(exc)
        if device is not None:
            keys = [device.secret]
        elif sys.stdin.isatty():
            info("This machine has no backup key for the fleet; the recovery key opens the snapshot.")
            keys = [_read_recovery_key()]
        else:
            fail(
                "This context has no device key to open the snapshot with",
                hint="Use the fleet's recovery key: add --recovery-key and pipe it on stdin.",
                hint_type="user",
            )
    try:
        opened = decrypt_snapshot(blob, keys)
    except MeridianError as exc:
        fail(exc)
    newer = newer_saved_snapshot(opened, keys, path) if explicit else None
    if newer is not None:
        warn(
            f"{newer.name} is newer than this snapshot. The older state brings back API tokens and backup "
            "devices revoked since, and undoes changes to people made since: revoke them again afterwards "
            "(meridian backup devices; tokens in the web console)."
        )
    return RestoreSource(path, opened)


def _read_recovery_key() -> str:
    """The recovery key from a hidden prompt, or from stdin without a terminal; never from argv."""
    if sys.stdin.isatty():
        try:
            key = getpass.getpass("  Recovery key (AGE-SECRET-KEY-1...): ")
        except EOFError:
            key = ""
    else:
        key = sys.stdin.readline()
    if not key.strip():
        fail("No recovery key given", hint="Paste it at the prompt, or pipe it on stdin.", hint_type="user")
    return key


def _fleet_state(cluster: ClusterConfig, snapshot: Snapshot | None) -> ClusterConfig:
    """This context's fleet files, or the snapshot's copy of them on a machine that has none."""
    if snapshot is None:
        return cluster
    try:
        deposited = read_deployer_state(snapshot.database)
    except MeridianError as exc:
        fail(exc)
    if cluster.topology_intent is not None:
        if deposited is not None and cluster.fleet_id == snapshot.header.fleet_id:
            if deposited.generation > cluster.active_generation:
                fail(
                    "This machine's copy of the fleet is behind the snapshot's",
                    hint=f"The snapshot holds generation {deposited.generation}, this copy "
                    f"{cluster.active_generation}. Restore into a new context, which takes the snapshot's copy "
                    f"and, once you confirm, takes the servers over from {config.CONTEXT!r}: "
                    "meridian restore --to NEW-SERVER --context NAME",
                    hint_type="user",
                )
            carried = load_deposited_cluster(deposited.cluster_yml, deposited.servers_json, snapshot.header.fleet_id)
            cluster.access_profiles_used = cluster.has_used_access_profiles or carried.has_used_access_profiles
            if cluster.people_adoption is None and carried.people_adoption is not None:
                cluster.people_adoption = carried.people_adoption
        return cluster
    if deposited is None:
        fail(
            "The snapshot carries no fleet files, and this context has none",
            hint="Copy cluster.yml and servers.json from a machine that managed the fleet, then retry.",
            hint_type="user",
        )
    if config.SERVER_PROFILES_FILE.exists() and config.SERVER_PROFILES_FILE.read_text(encoding="utf-8").strip():
        fail(
            f"{config.HOME_DISPLAY} holds saved servers but no fleet",
            hint="Restore into an empty context: meridian restore --to NEW-SERVER --context NAME",
            hint_type="user",
        )
    restored = load_deposited_cluster(deposited.cluster_yml, deposited.servers_json, snapshot.header.fleet_id)
    restored.control_restore = finished_restore(restored.control_restore)
    profiles = review_restore_profiles(restored, snapshot.database)
    restored.access_profiles_used = profiles.profiles_used
    restored._loaded_mtime_ns = cluster._loaded_mtime_ns
    restored.save()
    write_private(config.SERVER_PROFILES_FILE, deposited.servers_json)
    info(f"Restored this fleet's cluster.yml and servers.json from the snapshot into {config.HOME_DISPLAY}")
    return restored


def _render(review: RestoreReview, registry: ServerRegistry) -> None:
    def label(server_ref: str) -> str:
        entry = registry.find(server_ref)
        return escape(entry.name or entry.host) if entry is not None else escape(server_ref)

    print_ = err_console.print
    target = escape(review.target.name or review.target.host)
    print_()
    print_(f"  [bold]Restore this fleet's control service onto {target}[/bold]")
    if review.resume_from is not None:
        print_(f"  [dim]Continuing after step: {escape(review.resume_from)}[/dim]")
    header = review.header
    if header is not None:
        print_(
            f"  From {escape(review.source.path.name)}: taken {escape(header.created_at)}, revision {header.revision}; "
            f"the fleet moves from epoch {header.fleet_epoch} to {review.next_epoch}"
        )
    old = label(review.from_server_ref)
    if review.from_server_ref != review.target.id:
        moved = f" and exits {escape(', '.join(review.moved_exits))}" if review.moved_exits else ""
        print_(f"  Moves the control plane{moved} from {old} to {target}.")
        if review.old_reachable:
            print_(f"  {old} still answers over SSH: Meridian removes what it deployed there.")
        else:
            print_(
                f"  {old} does not answer over SSH: its resources are forgotten. Delete or wipe it at your provider."
            )
    print_("  Every agent enrolls again under a new fleet CA; once an agent sees the new epoch, it refuses")
    print_("  anything the old control server still signs.")
    print_("  A new admin token replaces the old one: other machines that manage this fleet need a fresh copy")
    print_(f"  of {escape(config.HOME_DISPLAY)} afterwards.")
    print_(
        "  [dim]Restoring an older snapshot can re-enable people, backup devices, or API tokens revoked after "
        "it was taken; review them afterwards.[/dim]"
    )
    if review.links_change:
        print_(
            f"  [bold yellow]Every subscription URL changes[/bold yellow]: links name {escape(review.from_address)}, "
            f"and will name {escape(review.target.host)}."
        )
        print_("  Everyone's new link is printed at the end; send it to them. Their apps keep failing on the old")
        print_("  link until they import the new one.")
    else:
        print_("  Subscription URLs stay the same once DNS points at the new server.")
    if review.dns_names:
        names = escape(", ".join(review.dns_names))
        print_(f"  [bold]Point DNS[/bold] for {names} at {escape(review.target.host)} (before or right after).")
    for binding in review.setup.retiring:
        where = label(binding.server_ref) if binding.server_ref else "service"
        print_(f"    [red]remove[/red] {escape(binding.logical_id)} [dim]({where})[/dim]")
    for name, hosts in sorted(review.takeover.items()):
        print_(
            f"  [bold yellow]Takes over from context {escape(name)}[/bold yellow] "
            f"(an older copy of this fleet): {escape(', '.join(hosts))}."
        )
        print_(
            f"  {escape(name)} is marked superseded and refuses to change the fleet; its files stay until "
            f"`meridian context remove {escape(name)}`."
        )
    print_()


def _done(outcome: RestoreOutcome) -> None:
    ok(f"Restored the control service at fleet epoch {outcome.fleet_epoch}")
    if outcome.links_error:
        warn(
            f"Every subscription URL changed, but the new links could not be read: {outcome.links_error}. "
            "Share them from the web panel, or with `meridian client show NAME`."
        )
    elif outcome.links_change and outcome.links:
        warn("Every subscription URL changed. Send each person their new link:")
    elif outcome.links_change:
        info("Every subscription URL changed; nobody has one yet.")
    else:
        info("Subscription URLs are unchanged.")
    for links in outcome.links:
        if links.error:
            err_console.print(f"    [warn]{escape(links.name)}[/warn]: {escape(links.error)}")
            continue
        err_console.print(f"    [bold]{escape(links.name)}[/bold]  {escape(links.subscription_url)}")
        if links.page_url:
            err_console.print(f"      [dim]page: {escape(links.page_url)}[/dim]")
