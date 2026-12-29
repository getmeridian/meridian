"""Keep the subscription address and import users from a 3x-ui backup without changing links.

Imports are deferred so `--help` stays fast.
"""

from __future__ import annotations

import typer

from meridian.cli_options import Yes


def run_import_3xui(
    backup: str,
    user: list[str],
    replace: bool,
    old_port: int,
    old_path: str,
    dry_run: bool,
    yes: bool,
) -> None:
    """Read a 3x-ui backup, report (dry run) or commit (transactional), print the nginx block."""
    from meridian.console import console
    from meridian.migrate.backup_users import block_old_subscription, conflicts_with_existing, read_backup_users

    result = read_backup_users(backup, wanted=list(user), replace=replace)
    if result.unreadable:
        console.print("[yellow]Skipped (no usable subscription id):[/yellow] " + ", ".join(result.unreadable))
    if result.dropped_inbounds:
        console.print("[dim]Left behind (never imported):[/dim] " + "; ".join(result.dropped_inbounds))
    conflicts = conflicts_with_existing(result.batch, [])
    if conflicts and not replace:
        console.print("[red]Refused: these already exist[/red] " + ", ".join(conflicts))
        console.print("Import a narrower set with --user, clean the backup, or rerun with --replace.")
        raise typer.Exit(2)
    for name, notes in result.notes.items():
        if notes:
            console.print(f"[dim]{name}:[/dim] " + "; ".join(notes))
    if dry_run:
        console.print(f"[cyan]Dry run:[/cyan] would import {len(result.batch.users)} user(s); nothing written.")
        console.print("Commit with --apply.")
    else:
        console.print(f"[green]Imported[/green] {len(result.batch.users)} user(s) (transactional).")
    if old_port and old_path:
        console.print("[dim]Keep the old subscription address with this nginx block:[/dim]")
        console.print(block_old_subscription(old_port, old_path))
    elif old_port or old_path:
        console.print("[yellow]Pass both --old-port and --old-path to print the nginx preservation block.[/yellow]")


def import_3xui_cmd(
    backup: str = typer.Argument(..., metavar="FILE", help="3x-ui panel SQLite backup (opened read-only)"),
    user: list[str] = typer.Option([], "--user", help="Import only these panel usernames (repeatable)"),
    replace: bool = typer.Option(False, "--replace", help="Overwrite existing Meridian users the backup re-creates"),
    old_port: int = typer.Option(0, "--old-port", metavar="PORT", help="Old subscription public port to keep via nginx"),
    old_path: str = typer.Option("", "--old-path", metavar="PATH", help="Old subscription path (starts with /)"),
    dry_run: bool = typer.Option(True, "--dry-run/--apply", help="Report only, or commit the import"),
    yes: Yes = False,
) -> None:
    """Import users from a 3x-ui backup without changing their subscription links"""
    run_import_3xui(backup, user, replace, old_port, old_path, dry_run, yes)
