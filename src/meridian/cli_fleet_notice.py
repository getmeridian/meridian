"""Operator notice commands mounted on the fleet group."""

from __future__ import annotations

import typer

from meridian.cli_options import Json, Yes

notice_app = typer.Typer(help="Preview, publish, or clear one notice for everyone", no_args_is_help=False)


@notice_app.callback(invoke_without_command=True)
def notice_default(
    ctx: typer.Context,
    client: str | None = typer.Option(None, "--client", metavar="NAME", help="Render the notice for this client"),
    _json: Json = False,
) -> None:
    if ctx.invoked_subcommand is None:
        from meridian.commands.fleet_notice import run_notice

        run_notice("show", for_user=client)


@notice_app.command("show", rich_help_panel="Notice")
def notice_show_cmd(
    client: str | None = typer.Option(None, "--client", metavar="NAME", help="Render the notice for this client"),
    _json: Json = False,
) -> None:
    """Show the saved notice and a rendered preview"""
    from meridian.commands.fleet_notice import run_notice

    run_notice("show", for_user=client)


@notice_app.command("set", rich_help_panel="Notice")
def notice_set_cmd(
    text: str = typer.Argument(..., metavar="TEXT", help="One plain paragraph, up to 500 characters"),
    until: str | None = typer.Option(
        None, "--until", metavar="WHEN", help="Future UTC time or date; omit for no expiry"
    ),
    client: str | None = typer.Option(None, "--client", metavar="NAME", help="Preview for this client before saving"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview the rendered notice without saving"),
    yes: Yes = False,
    _json: Json = False,
) -> None:
    """Preview and confirm the owner's notice for apps and connection pages"""
    from meridian.commands.fleet_notice import run_notice

    run_notice("set", text=text, until=until, for_user=client, dry_run=dry_run, yes=yes)


@notice_app.command("clear", rich_help_panel="Notice")
def notice_clear_cmd(yes: Yes = False, _json: Json = False) -> None:
    """Confirm removal of the notice from apps and connection pages"""
    from meridian.commands.fleet_notice import run_notice

    run_notice("clear", yes=yes)
