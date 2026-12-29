"""Keep the old subscription address and import users from a 3x-ui backup without changing links.

Imports are deferred so `--help` stays fast.
"""

from __future__ import annotations

import typer

from meridian.console import err_console
from meridian.migrate.backup_users import BackupImportOutcome, block_old_subscription, conflicts_with_existing, read_backup_users


def run_import_3xui(
    backup: str,
    user: list[str],
    replace: bool,
    old_port: int,
    old_path: str,
    dry_run: bool,
) -> None:
    """Read a 3x-ui backup, run a dry report or commit (transactional), print the nginx block."""
    result = read_backup_users(backup, wanted=list(user), replace=replace)
    if result.unreadable:
        err_console.print("[yellow]Skipped (no usable subscription id):[/yellow] " + ", ".join(result.unreadable))
    if result.dropped_inbounds:
        err_console.print("[dim]Left behind (never imported):[/dim] " + "; ".join(result.dropped_inbounds))
    conflicts = conflicts_with_existing(result.batch, [])
    if conflicts and not replace:
        err_console.print("[red]Refused: these already exist[/red] " + ", ".join(conflicts))
        err_console.print("Import a narrower set with --user, clean the backup, or rerun with --replace.")
        raise typer.Exit(2)
    for name, notes in result.notes.items():
        if notes:
            err_console.print(f"[dim]{name}:[/dim] " + "; ".join(notes))
    outcome = BackupImportOutcome(result.batch, dry_run=dry_run, conflicts=conflicts)
    if dry_run:
        err_console.print(f"[cyan]Dry run:[/cyan] would import {len(result.batch.users)} user(s); nothing written.")
        err_console.print("Commit with --apply.")
    else:
        err_console.print(f"[green]Imported[/green] {len(result.batch.users)} user(s) (transactional).")
    if old_port and old_path:
        err_console.print("[dim]Keep the old subscription address with this nginx block:[/dim]")
        err_console.print(block_old_subscription(old_port, old_path))
    elif old_port or old_path:
        err_console.print("[yellow]Pass both --old-port and --old-path to print the nginx preservation block.[/yellow]")
