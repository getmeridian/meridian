"""`meridian node set` -- inspect and update settings on an existing exit node."""

from __future__ import annotations

import typer
from rich.markup import escape

from meridian import config
from meridian.commands._helpers import (
    apply_reviewed_intent,
    load_topology_cluster,
    require_intent,
    resolve_exit,
    reviewed_runtime,
)
from meridian.commands._validation import validate_command_input
from meridian.commands.sni import (
    refuse_unusable_camouflage,
    require_own_hostname,
    require_reachable_camouflage,
)
from meridian.console import confirm, err_console, error_context, fail, has_tty, info, is_json_mode, ok, warn
from meridian.core.apply import CompiledApplyPreview, build_compiled_apply_result
from meridian.core.errors import LocalStateError, MeridianError
from meridian.core.fleet_document import IntentChange, change_line, intent_changes
from meridian.core.inputs import is_ip
from meridian.core.models import OutputStatus, Summary
from meridian.core.node_commands import NodeExitSettings, NodeSetRequest, NodeSetResult
from meridian.core.output import OperationContext, command_envelope
from meridian.core.setup import SetupDraft
from meridian.core.topology import ExitIntent, SetupIntent
from meridian.i18n import t
from meridian.provision.common import parse_host_interface_addresses
from meridian.renderers import emit_json
from meridian.servers import ServerEntry, ServerRegistry
from meridian.setup.editor import update_exit_in_intent
from meridian.setup.profile_review import profile_review_needed, review_profile_access
from meridian.ssh import SSHError
from meridian.ssh_ui import RichSSHUI

COMMAND = "node.set"
_CHANGE_STYLES = {"add": "green", "remove": "red", "change": "yellow"}


def run_node_set(
    target: str,
    *,
    name: str | None = None,
    country: str | None = None,
    domain: str | None = None,
    no_domain: bool = False,
    sni: str | None = None,
    self_steal: bool | None = None,
    warp: bool | None = None,
    geo_block: bool | None = None,
    block_bittorrent: bool | None = None,
    egress_address: str | None = None,
    no_egress_address: bool = False,
    hysteria2: bool | None = None,
    fingerprint: str | None = None,
    dry_run: bool = False,
    yes: bool = False,
) -> None:
    """Inspect or update settings on a deployed exit node."""
    operation = OperationContext()
    with error_context(COMMAND, timer=operation.timer):
        request = validate_command_input(
            NodeSetRequest,
            "Invalid node set request",
            target=target,
            name=name,
            country=country,
            domain=domain,
            no_domain=no_domain,
            sni=sni,
            self_steal=self_steal,
            warp=warp,
            geo_block=geo_block,
            block_bittorrent=block_bittorrent,
            egress_address=egress_address,
            no_egress_address=no_egress_address,
            hysteria2=hysteria2,
            fingerprint=fingerprint,
            dry_run=dry_run,
            yes=yes,
        )
        _run(request, operation)


def _run(request: NodeSetRequest, operation: OperationContext) -> None:
    cluster = load_topology_cluster()
    intent = require_intent(cluster)
    registry = ServerRegistry(config.SERVER_PROFILES_FILE)
    exit_ = resolve_exit(intent, request.target)
    try:
        entry = registry.find(exit_.server_ref)
    except LocalStateError as exc:
        fail(exc)

    if not request.has_changes:
        if request.dry_run:
            fail(
                "Choose at least one option to review with --dry-run.",
                hint=f"Example: meridian node set {exit_.display_name} --name edge --dry-run",
                hint_type="user",
            )
        settings = _exit_settings(exit_, entry)
        result = NodeSetResult(
            exit_id=exit_.id,
            display_name=exit_.display_name,
            settings=settings,
        )
        if is_json_mode():
            _emit_json(result, operation, status="ok", text=f"Exit {exit_.display_name} settings")
            return
        _print_settings(settings)
        return

    effective_domain = "" if request.no_domain else request.domain
    effective_egress = "" if request.no_egress_address else request.egress_address
    address = entry.host if entry is not None else ""
    try:
        updated = update_exit_in_intent(
            intent,
            exit_.id,
            address=address,
            name=request.name,
            region=request.country,
            domain=effective_domain,
            reality_sni=request.sni,
            self_steal=request.self_steal,
            warp=request.warp,
            geo_block=request.geo_block,
            block_bittorrent=request.block_bittorrent,
            egress_address=effective_egress,
            hysteria2=request.hysteria2,
            fingerprint=request.fingerprint,
        )
    except ValueError as exc:
        fail(str(exc), hint=f"Check current settings with: meridian node set {exit_.display_name}", hint_type="user")

    updated_exit = next(item for item in updated.exits if item.id == exit_.id)
    old_reality = next(path for path in exit_.paths if path.protocol == "reality")
    new_reality = next(path for path in updated_exit.paths if path.protocol == "reality")
    sni_changed = (new_reality.reality_sni, new_reality.self_steal) != (
        old_reality.reality_sni,
        old_reality.self_steal,
    )
    if sni_changed and not new_reality.self_steal:
        refuse_unusable_camouflage(new_reality.reality_sni)

    changes = intent_changes(intent, updated)
    if not changes:
        settings = _exit_settings(exit_, entry)
        result = NodeSetResult(
            exit_id=exit_.id,
            display_name=exit_.display_name,
            dry_run=request.dry_run,
            changed=False,
            settings=settings,
        )
        if is_json_mode():
            _emit_json(result, operation, status="no_changes", text=f"Exit {exit_.display_name} is unchanged")
            return
        ok(f"Exit {exit_.display_name} is already up to date")
        return

    if not request.dry_run and not request.yes and (is_json_mode() or not has_tty()):
        fail(
            "Applying node changes non-interactively requires --yes.",
            hint="Pass --dry-run to preview, or --yes to apply.",
            hint_type="user",
        )

    try:
        review = reviewed_runtime(registry, cluster).review(SetupDraft.from_intent(updated), cluster=cluster)
    except MeridianError as exc:
        fail(exc)
    preview = CompiledApplyPreview(
        plan_hash=review.plan.plan_hash,
        resource_count=len(review.plan.resources),
        review_hash=review.review_hash,
        retiring_resources=[binding.logical_id for binding in review.retiring],
    )
    try:
        access_review = (
            review_profile_access(cluster, review.plan)
            if profile_review_needed(cluster, updated, allow_bootstrap=not request.dry_run)
            else None
        )
    except MeridianError as exc:
        fail(exc)

    notes = _advisory_notes(
        intent,
        exit_,
        updated_exit,
        sni_changed=sni_changed,
        warp_requested=request.warp,
    )
    if not is_json_mode():
        _print_review(exit_.display_name, changes, preview, notes)
        if access_review is not None:
            from meridian.commands.profiles import print_access_review

            print_access_review(access_review)

    if request.dry_run:
        settings = _exit_settings(updated_exit, entry)
        result = NodeSetResult(
            exit_id=exit_.id,
            display_name=updated_exit.display_name,
            dry_run=True,
            changed=True,
            settings=settings,
            changes=changes,
            review=preview,
        )
        if is_json_mode():
            _emit_json(result, operation, status="ok", text=f"Dry run for exit {exit_.display_name}")
            return
        info("Dry run — no changes were applied.")
        return

    if not request.yes and not confirm(f"Apply {len(changes)} change(s) to exit {exit_.display_name}?", default=False):
        raise typer.Exit(1)

    if sni_changed:
        _verify_camouflage(registry, intent, exit_, new_sni=new_reality.reality_sni, self_steal=new_reality.self_steal)
    if updated_exit.egress_address and updated_exit.egress_address != exit_.egress_address:
        _verify_egress_address(registry, exit_, updated_exit.egress_address)

    apply_result = apply_reviewed_intent(
        cluster,
        registry,
        updated,
        failure=f"Exit {updated_exit.display_name} did not converge",
        hint="Fix the cause and rerun this command or `meridian apply`.",
        expected_plan_hash=review.review_hash,
        access_review_hash=access_review.access_hash if access_review is not None else None,
    )
    if request.name is not None and entry is not None:
        _sync_server_title(registry, entry, old_exit=exit_, new_exit=updated_exit)
        entry = registry.find(exit_.server_ref) or entry

    applied = build_compiled_apply_result(apply_result, exit_code=0, summary="Topology converged.")
    settings = _exit_settings(updated_exit, entry)
    result = NodeSetResult(
        exit_id=exit_.id,
        display_name=updated_exit.display_name,
        dry_run=False,
        changed=True,
        settings=settings,
        changes=changes,
        review=preview,
        applied=applied,
    )
    if is_json_mode():
        _emit_json(
            result,
            operation,
            status="changed",
            text=f"Updated exit {updated_exit.display_name} ({len(changes)} change(s))",
        )
        return
    ok(f"Updated exit {updated_exit.display_name} ({len(changes)} change(s))")
    if sni_changed:
        info(t("sni.refresh", hours=updated.delivery.update_interval_hours))


def _exit_settings(exit_: ExitIntent, entry: ServerEntry | None) -> NodeExitSettings:
    reality = next(path for path in exit_.paths if path.protocol == "reality")
    tls_path = next((path for path in exit_.paths if path.tls_sni), None)
    domain = tls_path.tls_sni if (tls_path is not None and not is_ip(tls_path.tls_sni)) else ""
    return NodeExitSettings(
        id=exit_.id,
        name=exit_.name,
        display_name=exit_.display_name,
        server=(entry.name or entry.host) if entry is not None else exit_.server_ref,
        ip=entry.host if entry is not None else "",
        country=exit_.region,
        domain=domain,
        sni=reality.reality_sni,
        self_steal=reality.self_steal,
        warp=exit_.warp,
        geo_block=exit_.geo_block,
        block_bittorrent=exit_.block_bittorrent,
        egress_address=exit_.egress_address,
        hysteria2=any(path.protocol == "hysteria2" for path in exit_.paths),
        fingerprint=reality.fingerprint,
    )


def _advisory_notes(
    intent: SetupIntent,
    before: ExitIntent,
    after: ExitIntent,
    *,
    sni_changed: bool,
    warp_requested: bool | None,
) -> list[str]:
    notes: list[str] = []
    if sni_changed:
        reality_path = next(path for path in before.paths if path.protocol == "reality")
        new_reality = next(path for path in after.paths if path.protocol == "reality")
        relays = [
            relay
            for relay in intent.transparent_relays
            if (relay.exit_ref, relay.protocol_path_ref) == (before.id, reality_path.id)
        ]
        following = sorted(relay.id for relay in relays if not relay.reality_sni)
        keeping = sorted(relay.id for relay in relays if relay.reality_sni)
        gateways = sorted(
            gateway.id for gateway in intent.routing_gateways if gateway.bridge_path_ref == reality_path.id
        )
        if new_reality.self_steal:
            notes.append(t("sni.self_steal_line", sni=new_reality.reality_sni))
        if following:
            notes.append(t("sni.followers", relays=", ".join(following)))
        if keeping:
            notes.append(t("sni.own_sni", relays=", ".join(keeping)))
        if gateways:
            notes.append(t("sni.gateways", gateways=", ".join(gateways)))
        notes.append(t("sni.refresh", hours=intent.delivery.update_interval_hours))
    if warp_requested is False and after.needs_warp:
        notes.append(
            "WARP stays enabled on this exit because egress overrides still route through WARP "
            f"(check `meridian route list {after.display_name}`)."
        )
    if after.egress_address and after.warp:
        notes.append(
            f"Egress address {after.egress_address} only applies to the direct outbound "
            "(traffic routed through WARP still leaves from Cloudflare)."
        )
    return notes


def _verify_egress_address(registry: ServerRegistry, exit_: ExitIntent, egress_address: str) -> None:
    """Confirm the requested egress IP is assigned to a network interface on the exit server."""
    from meridian.resolve import connection_for_entry

    try:
        entry = registry.find(exit_.server_ref)
    except LocalStateError as exc:
        fail(exc)
    if entry is None:
        fail(
            f"Saved server {exit_.server_ref!r} is missing.",
            hint="Check: meridian server list",
            hint_type="user",
        )
    conn = connection_for_entry(entry)
    try:
        conn.check_ssh(ui=RichSSHUI())
    except SSHError as exc:
        fail(exc)
    result = conn.run("ip -o addr show", timeout=15)
    if result.returncode != 0:
        detail = result.stderr.strip() or f"ip exited with {result.returncode}"
        fail(
            f"Could not inspect network interfaces on {entry.name or entry.host}: {detail}",
            hint="Check SSH access and that `ip` (iproute2) is installed on the server.",
            hint_type="system",
        )
    if egress_address not in parse_host_interface_addresses(result.stdout):
        fail(
            f"Egress address {egress_address} is not assigned to any interface on {entry.name or entry.host}.",
            hint="Assign the IP on the host first (check `ip -o addr show`), or omit `--egress-address`.",
            hint_type="user",
        )


def _verify_camouflage(
    registry: ServerRegistry,
    intent: SetupIntent,
    exit_: ExitIntent,
    *,
    new_sni: str,
    self_steal: bool,
) -> None:
    if self_steal:
        require_own_hostname(registry, exit_.server_ref, new_sni)
        return
    reality_path = next(path for path in exit_.paths if path.protocol == "reality")
    built_on = [gateway for gateway in intent.routing_gateways if gateway.bridge_path_ref == reality_path.id]
    for server_ref in dict.fromkeys([exit_.server_ref, *(gateway.server_ref for gateway in built_on)]):
        require_reachable_camouflage(registry, server_ref, new_sni)


def _sync_server_title(
    registry: ServerRegistry,
    entry: ServerEntry,
    *,
    old_exit: ExitIntent,
    new_exit: ExitIntent,
) -> None:
    """Keep the saved server's local title aligned when it previously tracked this exit's name or IP."""
    previous_titles = {entry.host, old_exit.id, old_exit.name, old_exit.display_name}
    if entry.name not in previous_titles:
        return
    desired = new_exit.display_name
    if desired == entry.name:
        return
    try:
        registry.add(
            ServerEntry(
                host=entry.host,
                user=entry.user,
                name=desired,
                port=entry.port,
                auth_state=entry.auth_state,
                key_path=entry.key_path,
                machine_id=entry.machine_id,
            )
        )
    except LocalStateError as exc:
        if not is_json_mode():
            warn(f"Exit renamed, but saved server title was left as {entry.name!r}: {exc}")


def _print_settings(settings: NodeExitSettings) -> None:
    from rich.box import SIMPLE
    from rich.table import Table

    table = Table(show_header=False, box=SIMPLE, pad_edge=False, padding=(0, 2))
    table.add_column("Field", style="bold")
    table.add_column("Value")
    table.add_row("Name", escape(settings.display_name))
    if settings.name and settings.name != settings.id:
        table.add_row("Exit ID", escape(settings.id))
    table.add_row(
        "Server",
        escape(
            f"{settings.server} ({settings.ip})"
            if settings.ip and settings.server != settings.ip
            else settings.ip or settings.server
        ),
    )
    table.add_row("Country", escape(settings.country or "-"))
    table.add_row("Domain", escape(settings.domain or "-"))
    table.add_row("SNI", escape(f"{settings.sni} (self-steal)" if settings.self_steal else settings.sni))
    table.add_row("WARP", "on" if settings.warp else "off")
    table.add_row("Geo-block", "on" if settings.geo_block else "off")
    table.add_row("BitTorrent block", "on" if settings.block_bittorrent else "off")
    table.add_row("Egress address", escape(settings.egress_address or "-"))
    table.add_row("Hysteria2", "on" if settings.hysteria2 else "off")
    table.add_row("Fingerprint", escape(settings.fingerprint))
    err_console.print()
    err_console.print(table)
    err_console.print(
        f"  [dim]Edit with: meridian node set {escape(settings.display_name)} --name ... --country ...[/dim]"
    )
    err_console.print()


def _print_review(
    display_name: str,
    changes: list[IntentChange],
    preview: CompiledApplyPreview,
    notes: list[str],
) -> None:
    err_console.print()
    err_console.print(f"  [bold]Changes for exit {escape(display_name)}[/bold]")
    for change in changes:
        style = _CHANGE_STYLES[change.action]
        err_console.print(f"  [{style}]{escape(change_line(change))}[/{style}]")
    for note in notes:
        err_console.print(f"  {escape(note)}")
    if preview.retiring_resources:
        err_console.print(f"  Retiring {len(preview.retiring_resources)} resource(s):")
        for logical_id in preview.retiring_resources:
            err_console.print(f"    [red]remove[/red] {escape(logical_id)}")
    err_console.print(f"  [dim]Review {preview.review_hash}[/dim]")
    err_console.print()


def _emit_json(
    result: NodeSetResult,
    operation: OperationContext,
    *,
    status: OutputStatus,
    text: str,
) -> None:
    emit_json(
        command_envelope(
            command=COMMAND,
            status=status,
            data=result.to_data(),
            summary=Summary(
                text=text,
                changed=result.changed and not result.dry_run,
                counts={"changes": len(result.changes)},
            ),
            timer=operation.timer,
        )
    )
