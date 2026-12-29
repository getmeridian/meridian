"""CLI registration for importing people from other panels; execution stays lazy."""

from __future__ import annotations

import typer

from meridian.cli_options import Yes


def migrate_cmd(yes: Yes = False) -> None:
    """Move this Remnawave fleet onto Meridian's own control service, keeping every link"""
    from meridian.commands.migrate import run

    run(yes)


def import_3xui_cmd(
    backup: str = typer.Argument(..., metavar="FILE", help="3x-ui panel SQLite backup (opened read-only)"),
    user: list[str] = typer.Option([], "--user", help="Import only these panel usernames (repeatable)"),
    replace: bool = typer.Option(False, "--replace", help="Overwrite existing Meridian users the backup re-creates"),
    old_port: int = typer.Option(0, "--old-port", metavar="PORT", help="Legacy public subscription port"),
    old_path: str = typer.Option("", "--old-path", metavar="PATH", help="Old subscription prefix (ends with /)"),
    nginx_file: str = typer.Option("", "--nginx-file", metavar="FILE", help="New private nginx location include"),
    dry_run: bool = typer.Option(True, "--dry-run/--apply", help="Report only, or commit the import"),
) -> None:
    """Import users from a 3x-ui backup without changing their subscription links"""
    from meridian.commands.import_3xui import run_import_3xui

    run_import_3xui(backup, list(user), replace, old_port, old_path, dry_run, nginx_file)
