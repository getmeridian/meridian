"""Reviewed client routing policy reads, changes, and offline explanations."""

from __future__ import annotations

import typer

from meridian.cli_options import Json, Yes
from meridian.cli_types import Context

routing_app = typer.Typer(
    invoke_without_command=True,
    no_args_is_help=False,
    help="Read or change the fleet's client routing policy, or explain a destination",
)


@routing_app.callback()
def routing_read(
    ctx: Context,
    _json: Json = False,
) -> None:
    """Read the fleet's current client routing policy and available choices"""
    if ctx.invoked_subcommand is None:
        from meridian.commands.fleet_routing import run_routing

        run_routing()


@routing_app.command("set", rich_help_panel="Policy")
def routing_set(
    policy: str = typer.Argument(..., metavar="POLICY", help="ru-split, full, or a reviewed policy name"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Review the policy change without applying it"),
    yes: Yes = False,
    _json: Json = False,
) -> None:
    """Review and apply a named fleet policy; apps receive it on subscription refresh"""
    from meridian.commands.fleet_routing import run_routing

    run_routing(policy, dry_run=dry_run, yes=yes, command="fleet.routing.set")


@routing_app.command("explain", rich_help_panel="Preview")
def routing_explain(
    destination: str = typer.Argument(..., help="Hostname or IP, optionally host:port or udp://host:port"),
    client: str | None = typer.Option(
        None, "--client", metavar="NAME", help="Resolve a client's private override and access"
    ),
    document: str = typer.Option("xray-json", "--format", help="xray-json, mihomo, stash, singbox, or base64"),
    port: str | None = typer.Option(
        None, "--port", metavar="PORT", help="Destination port when it is absent from the address"
    ),
    network: str | None = typer.Option(None, "--network", help="tcp or udp; defaults to tcp"),
    protocol: str = typer.Option("other", "--protocol", help="other or detected bittorrent"),
    _json: Json = False,
) -> None:
    """Explain the first matching client rule using cached geodata, without network lookups"""
    from meridian.commands.routing_explain import run_explain

    run_explain(destination, person=client, document=document, port=port, network=network, protocol=protocol)
