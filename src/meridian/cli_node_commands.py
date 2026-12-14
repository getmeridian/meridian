"""Thin Typer entry points for signed node operations and exit editing."""

from __future__ import annotations

from typing import Annotated

import typer

from meridian.cli_options import Json, Yes


def node_set_cmd(
    exit: Annotated[
        str,
        typer.Argument(metavar="EXIT", help="Exit ID, display name, or the saved name/IP of the exit's server"),
    ],
    name: str | None = typer.Option(
        None, "--name", metavar="NAME", help="Display name for the exit (empty string resets to exit ID)"
    ),
    country: str | None = typer.Option(
        None, "--country", metavar="CODE", help="Two-letter country code shown in connection names (empty clears it)"
    ),
    domain: str | None = typer.Option(
        None, "--domain", "-d", metavar="DOMAIN", help="Exit's domain for XHTTP, WSS, and Hysteria2"
    ),
    no_domain: bool = typer.Option(
        False, "--no-domain", help="Clear the exit's domain and fall back to its IPv4 address (drops WSS)"
    ),
    sni: str | None = typer.Option(None, "--sni", "-s", metavar="SNI", help="Reality camouflage SNI hostname"),
    self_steal: bool | None = typer.Option(
        None,
        "--self-steal/--no-self-steal",
        help="Serve the Reality SNI from the exit itself (your own domain) or borrow a public site",
    ),
    warp: bool | None = typer.Option(
        None, "--warp/--no-warp", help="Route all exit traffic through Cloudflare WARP by default"
    ),
    geo_block: bool | None = typer.Option(
        None, "--geo-block/--no-geo-block", help="Block Russian destinations on this exit"
    ),
    block_bittorrent: bool | None = typer.Option(
        None,
        "--block-bittorrent/--no-block-bittorrent",
        help="Block recognized BitTorrent traffic on this exit (Xray native sniffing)",
    ),
    egress_address: str | None = typer.Option(
        None,
        "--egress-address",
        metavar="IP",
        help="Source IPv4/IPv6 address on the exit host for direct outbound traffic (sendThrough)",
    ),
    no_egress_address: bool = typer.Option(
        False,
        "--no-egress-address",
        help="Clear the custom egress address and use the host's default outgoing address",
    ),
    hysteria2: bool | None = typer.Option(
        None, "--hysteria2/--no-hysteria2", help="Enable or disable the Hysteria2 UDP path on this exit"
    ),
    fingerprint: str | None = typer.Option(
        None,
        "--fingerprint",
        metavar="FP",
        help="uTLS fingerprint (chrome, firefox, safari, ios, android, edge, random, randomized)",
    ),
    dry_run: bool = typer.Option(False, "--dry-run", help="Review changes without applying them"),
    yes: Yes = False,
    _json: Json = False,
) -> None:
    """Inspect or edit settings on a deployed exit node

    Without options, shows the exit's current settings. Omitted options keep
    their values. Display name and country updates keep Reality keys, node
    identity, and traffic history intact; domain, SNI, WARP, geo-block,
    BitTorrent block, egress address, Hysteria2, and fingerprint changes go
    through the same reviewed apply as `meridian apply`.

    [dim]Examples:[/dim]
      [cyan]meridian node set exit-2[/cyan]
      [cyan]meridian node set exit-2 --name nodexyz --yes[/cyan]
      [cyan]meridian node set nodexyz --country FI --warp --dry-run[/cyan]
      [cyan]meridian node set nodexyz --domain vpn.example.com --yes[/cyan]
      [cyan]meridian node set nodexyz --no-domain --yes --json[/cyan]
    """
    from meridian.commands.node_set import run_node_set

    run_node_set(
        exit,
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


def node_restart_cmd(
    name: str = typer.Argument(..., metavar="NODE", help="Node name"),
    core: bool = typer.Option(False, "--core", help="Restart Xray (netcore); the default"),
    all_units: bool = typer.Option(
        False, "--all", help="Restart every running unit managed by the node's held document"
    ),
    yes: Yes = False,
    _json: Json = False,
) -> None:
    """Restart Xray or every managed unit on a node

    Default and --core restart Xray. --all restarts each running managed unit, one at a time.
    Active connections drop while their unit restarts. Waits up to five minutes for typed per-node results.

    [dim]Examples:[/dim]
      [cyan]meridian node restart main --yes --json[/cyan]
      [cyan]meridian node restart main --all --yes[/cyan]
    """
    from meridian.commands.node_restart import run_restart

    run_restart(name, core=core, all_units=all_units, yes=yes)
