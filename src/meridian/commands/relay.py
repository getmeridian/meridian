"""Relay management -- deploy, list, remove, check relay nodes.

Relays are lightweight Realm TCP forwarders that provide domestic entry
points. Each relay hop is published as a client endpoint of the control
service; topology is persisted in cluster.yml.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import typer
from rich.markup import escape

from meridian import config
from meridian.adapters.cluster import topology_from_local_cluster
from meridian.commands._helpers import apply_reviewed_intent, load_topology_cluster, require_intent
from meridian.commands._validation import validate_command_input
from meridian.console import confirm, err_console, fail, info, ok, warn
from meridian.control_access import fleet_panel
from meridian.core.command_inputs import RelayDeployRequest, RelayTargetRequest
from meridian.core.errors import LocalStateError
from meridian.core.fleet import build_relay_list_result
from meridian.core.models import ErrorModel, Summary
from meridian.core.output import OperationContext, command_envelope
from meridian.core.topology import SetupIntent, TransparentRelayIntent
from meridian.remnawave import RemnawaveError
from meridian.ssh import SSHError
from meridian.ssh_ui import RichSSHUI

if TYPE_CHECKING:
    from meridian.servers import ServerRegistry


_SUGGESTED_RELAY_PORTS: tuple[int, ...] = (8443, 2053, 2083, 2087, 2096, 9443)


def _suggest_relay_port(used_ports: set[int]) -> int:
    for candidate in _SUGGESTED_RELAY_PORTS:
        if candidate not in used_ports:
            return candidate
    port = 10443
    while port in used_ports and port < 65535:
        port += 1
    return port


def run_deploy(
    relay_ip: str,
    exit_arg: str,
    user: str = "",
    relay_name: str = "",
    listen_port: int = 443,
    yes: bool = False,
    sni: str = "",
    ssh_port: int = 0,
) -> None:
    """Deploy a relay node that forwards traffic to an exit server."""
    from meridian.commands.resolve import resolve_server
    from meridian.servers import ServerEntry, ServerRegistry
    from meridian.setup.editor import add_relay_to_intent

    target = resolve_server(ServerRegistry(config.SERVER_PROFILES_FILE), explicit_ip=relay_ip, user=user, port=ssh_port)
    request = validate_command_input(
        RelayDeployRequest,
        "Invalid relay add request",
        relay_ip=target.ip,
        exit_arg=exit_arg,
        user=target.user,
        relay_name=relay_name,
        listen_port=listen_port,
        yes=yes,
        sni=sni,
        ssh_port=target.port,
    )
    if request.sni:
        from meridian.commands.sni import refuse_unusable_camouflage

        refuse_unusable_camouflage(request.sni)

    cluster = load_topology_cluster()
    intent = require_intent(cluster)
    registry = ServerRegistry(config.SERVER_PROFILES_FILE)
    exit_ref = ""
    try:
        for exit_ in intent.exits:
            entry = registry.find(exit_.server_ref)
            selectors = {
                exit_.id,
                exit_.server_ref,
                *({entry.host, entry.name} if entry is not None else set()),
            }
            if request.exit_arg in selectors:
                exit_ref = exit_.id
                break
    except LocalStateError as exc:
        fail(exc)
    if not exit_ref:
        fail(
            f"Exit {request.exit_arg!r} was not found in your topology.",
            hint="Run `meridian setup` to review exit roles.",
            hint_type="user",
        )
    confirm_port = f" on port {request.listen_port}" if request.listen_port != 443 else ""
    if not request.yes and not confirm(
        f"Add {request.relay_name or request.relay_ip} as a relay to {exit_ref}{confirm_port}?"
    ):
        raise typer.Exit(1)

    connection = target.conn
    try:
        connection.check_ssh(ui=RichSSHUI())
    except SSHError as exc:
        fail(exc)
    try:
        existing_entry = registry.find(request.relay_ip)
    except LocalStateError as exc:
        fail(exc)
    saved_name = (
        existing_entry.name
        if existing_entry is not None and existing_entry.name and existing_entry.name != request.relay_ip
        else (request.relay_name or request.relay_ip)
    )
    try:
        registry.add(
            ServerEntry(
                host=request.relay_ip,
                user=request.user,
                name=saved_name,
                port=request.ssh_port,
                auth_state="validated",
                machine_id=target.machine_id,
            )
        )
    except LocalStateError as exc:
        fail(exc)
    except OSError as exc:
        fail(
            f"Could not save the relay server profile: {exc}",
            hint=f"Check {config.HOME_DISPLAY} permissions and disk space, then retry.",
            hint_type="system",
        )
    entry = existing_entry
    if entry is None:
        try:
            entry = registry.find(request.relay_ip)
        except LocalStateError as exc:
            fail(exc)
    if entry is None:
        raise RuntimeError("Validated relay server was not saved")

    relays_on_server = [relay for relay in intent.transparent_relays if entry.id in relay.hop_server_refs]
    label = request.relay_name or request.relay_ip
    exact = next(
        (
            relay
            for relay in relays_on_server
            if relay.hop_server_refs == [entry.id]
            and relay.exit_ref == exit_ref
            and relay.listen_port == request.listen_port
        ),
        None,
    )
    if exact is not None:
        if request.sni and request.sni != exact.reality_sni:
            current = f"SNI {exact.reality_sni}" if exact.reality_sni else "its exit's SNI"
            fail(
                f"{label} already relays to {exact.exit_ref} with {current}.",
                hint=f"Change its SNI with `meridian relay sni {exact.id} {request.sni}`.",
                hint_type="user",
            )
        # A re-run after a failed or interrupted add resumes the declared relay.
        updated = intent
    else:
        same_port = next((relay for relay in relays_on_server if relay.listen_port == request.listen_port), None)
        if same_port is not None:
            suggested = _suggest_relay_port({relay.listen_port for relay in relays_on_server})
            fail(
                f"{label} already relays to {same_port.exit_ref} on port {same_port.listen_port}.",
                hint=(
                    f"Use another port to share this relay with {exit_ref} "
                    f"(e.g. `meridian relay add {request.relay_ip} --exit {exit_ref} --port {suggested}`), "
                    f"or remove it first with `meridian relay remove {same_port.id}`."
                ),
                hint_type="user",
            )
        same_exit = next(
            (relay for relay in relays_on_server if relay.hop_server_refs == [entry.id] and relay.exit_ref == exit_ref),
            None,
        )
        if same_exit is not None:
            fail(
                f"{label} already relays to {same_exit.exit_ref} on port {same_exit.listen_port}.",
                hint=(
                    f"Remove it first with `meridian relay remove {same_exit.id}`, "
                    f"then add it on port {request.listen_port}."
                ),
                hint_type="user",
            )
        default_title = (
            f"{entry.name}-{exit_ref}"
            if relays_on_server and entry.name and entry.name != entry.host
            else f"relay-{len(intent.transparent_relays) + 1}"
        )
        updated = add_relay_to_intent(
            intent,
            server_ref=entry.id,
            title=request.relay_name or default_title,
            exit_ref=exit_ref,
            listen_port=request.listen_port,
            reality_sni=request.sni,
        )
    result = apply_reviewed_intent(
        cluster,
        registry,
        updated,
        failure=f"Relay {request.relay_name or request.relay_ip} did not converge",
        hint="The relay stays in the topology; fix the cause and rerun this command or `meridian apply`.",
    )
    ok(f"Relay {request.relay_name or request.relay_ip} {'added' if result.changed else 'already converged'}")


def run_list(
    exit_arg: str = "",
) -> None:
    """List relay nodes from cluster configuration."""
    from meridian.console import error_context

    operation = OperationContext()
    with error_context("relay.list", timer=operation.timer):
        _run_list(exit_arg=exit_arg, operation=operation)


def _run_list(
    *,
    exit_arg: str = "",
    operation: OperationContext,
) -> None:
    from rich.box import ROUNDED
    from rich.table import Table

    cluster = load_topology_cluster()
    try:
        topology = topology_from_local_cluster(cluster)
    except LocalStateError as exc:
        fail(exc)

    relays = topology.relays
    if exit_arg:
        exit_node = next(
            (node for node in topology.nodes if node.ip == exit_arg or node.name == exit_arg),
            None,
        )
        if exit_node is None:
            fail(
                f"Exit node '{exit_arg}' not found in cluster",
                hint="List nodes: meridian node list",
                hint_type="user",
            )
        exit_ip = exit_node.ip
        relays = [r for r in relays if r.exit_node_ip == exit_ip]

    from meridian.console import is_json_mode

    if not relays and not is_json_mode():
        info(f"No relays {'attached to exit ' + exit_arg if exit_arg else 'configured'}")
        err_console.print("\n  [dim]Deploy one: meridian relay add RELAY_IP --exit EXIT_IP[/dim]\n")
        return

    host_status: dict[tuple[str, int], bool | None] = {}
    warnings: list[ErrorModel] = []
    if relays:
        try:
            with fleet_panel(cluster, topology) as panel:
                host_map = {h.uuid: h for h in panel.list_hosts()}
                for relay in relays:
                    endpoint = (relay.ip, relay.port)
                    for host_ref in relay.host_refs:
                        h = host_map.get(host_ref.uuid)
                        if h and (endpoint not in host_status or not host_status[endpoint]):
                            host_status[endpoint] = not h.is_disabled
        except RemnawaveError as exc:
            warnings.append(
                ErrorModel(
                    code="MERIDIAN_RELAY_HOST_STATUS_UNAVAILABLE",
                    category="system",
                    message="Relay topology is available, but panel host status could not be collected.",
                    hint=exc.hint or "Check panel connectivity and retry.",
                    retryable=True,
                    exit_code=3,
                )
            )
            if not is_json_mode():
                warn("Panel host status is unavailable; relay rows are shown as unknown")

    if is_json_mode():
        from meridian.renderers import emit_json

        result = build_relay_list_result(relays, host_status)
        count = len(result.relays)
        exit_code = 3 if warnings else 0
        emit_json(
            command_envelope(
                command="relay.list",
                data=result.to_data(),
                summary=Summary(
                    text=f"{count} relay(s) configured",
                    changed=False,
                    counts={"relays": count},
                ),
                exit_code=exit_code,
                warnings=warnings,
                timer=operation.timer,
            )
        )
        if exit_code:
            raise typer.Exit(exit_code)
        return

    title = f"Relays for {exit_arg}" if exit_arg else "All Relay Nodes"
    table = Table(title=title, show_lines=False, pad_edge=False, box=ROUNDED, padding=(0, 2))
    for col, kw in [
        ("Relay IP", {"style": "bold cyan"}),
        ("Name", {"style": "dim"}),
        ("Exit", {"style": "bold"}),
        ("Port", {"justify": "right"}),
        ("SNI", {"style": "dim"}),
        ("Status", {"justify": "center"}),
    ]:
        table.add_column(col, **kw)  # type: ignore[arg-type]

    for relay in relays:
        enabled = host_status.get((relay.ip, relay.port))
        if enabled:
            status_str = "[green]enabled[/green]"
        elif enabled is False:
            status_str = "[dim]disabled[/dim]"
        else:
            status_str = "[dim]-[/dim]"
        table.add_row(
            escape(relay.ip),
            escape(relay.name) if relay.name else "-",
            escape(relay.exit_node_ip),
            str(relay.port),
            escape(relay.sni) if relay.sni else "-",
            status_str,
        )

    err_console.print()
    err_console.print(table)
    err_console.print()
    err_console.print(f"  [dim]Total: {len(relays)} relay(s)[/dim]\n")
    if warnings:
        raise typer.Exit(3)


def select_relay_chains(
    intent: SetupIntent,
    registry: ServerRegistry,
    query: str,
    exit_arg: str = "",
) -> tuple[list[TransparentRelayIntent], str, str]:
    """Resolve a relay server (IP or saved name) or chain ID to its chains, server ref, and label."""
    try:
        entry = registry.find(query)
        exit_entries = {exit_.id: registry.find(exit_.server_ref) for exit_ in intent.exits} if exit_arg else {}
    except LocalStateError as exc:
        fail(exc)
    server_ref = entry.id if entry is not None else ""
    chains = [
        relay
        for relay in intent.transparent_relays
        if relay.id == query or (server_ref and server_ref in relay.hop_server_refs)
    ]
    if exit_arg:
        exits = {
            exit_.id
            for exit_ in intent.exits
            if exit_arg
            in {
                exit_.id,
                exit_.server_ref,
                *({found.host, found.name} if (found := exit_entries.get(exit_.id)) is not None else set()),
            }
        }
        chains = [relay for relay in chains if relay.exit_ref in exits]
    if not chains:
        scope = f" toward exit {exit_arg}" if exit_arg else ""
        fail(f"Relay {query} not found in the topology{scope}", hint="Check: meridian relay list", hint_type="user")
    label = (entry.name or entry.host) if entry is not None else query
    return chains, server_ref, label


def run_remove(
    relay_ip: str,
    exit_arg: str = "",
    yes: bool = False,
    forget_unreachable: bool = False,
) -> None:
    """Drop every relay chain through a relay server (or one chain by ID), then apply the reviewed removal."""
    request = validate_command_input(
        RelayTargetRequest,
        "Invalid relay remove request",
        relay_ip=relay_ip,
        exit_arg=exit_arg,
        yes=yes,
    )
    from meridian.commands.topology_removal import apply_topology_removal
    from meridian.servers import ServerRegistry
    from meridian.setup.editor import remove_relays_from_intent

    cluster = load_topology_cluster()
    intent = require_intent(cluster)
    chains, _server_ref, label = select_relay_chains(
        intent,
        ServerRegistry(config.SERVER_PROFILES_FILE),
        request.relay_ip,
        request.exit_arg,
    )
    chain_ids = sorted(relay.id for relay in chains)
    try:
        updated = remove_relays_from_intent(intent, set(chain_ids))
    except ValueError as exc:
        fail(str(exc), hint="Check: meridian relay list", hint_type="user")
    noun = "relay chain" if len(chain_ids) == 1 else "relay chains"
    subject = f"{noun} {', '.join(chain_ids)}" + (f" through {label}" if label not in chain_ids else "")
    hop_counts = [len(relay.hop_server_refs) for relay in chains]
    extra = (f"Every hop of the chain stops forwarding ({sum(hop_counts)} hops in total).",)
    apply_topology_removal(
        cluster, updated, subject=subject, yes=request.yes, extra_lines=extra, forget_unreachable=forget_unreachable
    )
