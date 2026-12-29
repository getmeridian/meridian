"""Import reviewed 3x-ui client backups through the existing control API."""

from __future__ import annotations

import os
from pathlib import Path

from rich.markup import escape

from meridian.commands._helpers import load_people_cluster
from meridian.console import err_console, fail, ok
from meridian.control.client import ControlClient
from meridian.core.errors import LocalStateError, MeridianError, RemnawaveFleetError
from meridian.migrate.backup_users import conflicts_with_existing, legacy_locations, read_backup_users
from meridian.people_adoption import require_people_service


def run_import_3xui(
    backup: str,
    user: list[str],
    replace: bool,
    old_port: int,
    old_path: str,
    dry_run: bool,
    nginx_file: str = "",
) -> None:
    """Review locally and against current users; import with one transactional API call."""
    try:
        result = read_backup_users(backup, wanted=user, replace=replace)
        if result.unreadable:
            err_console.print("Skipped clients: " + escape(", ".join(result.unreadable)))
        for name, notes in result.notes.items():
            err_console.print(f"{escape(name)}: {escape('; '.join(notes))}")
        if not result.batch.users:
            fail("No supported clients to import.", hint_type="user")
        if any((old_port, old_path, nginx_file)) and not all((old_port, old_path, nginx_file)):
            fail("Pass --old-port, --old-path and --nginx-file together.", hint_type="user")
        if not dry_run and not nginx_file and any(old != new for old, new in result.aliases.items()):
            fail(
                "Merged clients have distinct old links; provide --nginx-file and the old port/path.", hint_type="user"
            )
        output = Path(nginx_file) if nginx_file else None
        snippet = legacy_locations(old_port, old_path, result.aliases) if output is not None else None
        if output is not None and (output.exists() or output.is_symlink() or not output.parent.is_dir()):
            fail("Choose a new nginx output file in an existing directory.", hint_type="user")
        cluster = load_people_cluster(read_only=True)
        if not cluster.runs_control_service:
            fail(RemnawaveFleetError())
        if not cluster.is_configured:
            fail(LocalStateError("No configured control service; deploy a Meridian fleet first."))
        with ControlClient(cluster.panel.url, cluster.panel.api_token) as client:
            existing = client.list_users()
            if any(not person.uuid or not person.sub_token for person in existing):
                fail("Control credentials cannot review existing subscription identities.", hint_type="user")
            conflicts = conflicts_with_existing(result.batch, existing)
            # An old alias cannot redirect a current user's subscription to another identity.
            tokens = {person.sub_token.casefold(): person.uuid.casefold() for person in existing}
            owners = {person.sub_token: person.uuid.casefold() for person in result.batch.users}
            if any(
                tokens[old.casefold()] != owners[new] for old, new in result.aliases.items() if old.casefold() in tokens
            ):
                fail("A legacy alias conflicts with a current subscription; nothing imported.", hint_type="user")
            if conflicts:
                fail("Conflicting existing users: " + ", ".join(conflicts), hint_type="user")
            if dry_run:
                ok(f"Dry run: reviewed {len(result.batch.users)} user(s); nothing written.")
                return
            require_people_service(client)
            imported = client.import_users(result.batch)
        ok(
            f"Imported: {len(imported.created)} created, {len(imported.unchanged)} unchanged, "
            f"{len(imported.replaced)} replaced."
        )
        if output is not None and snippet is not None:
            try:
                fd = os.open(output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                with os.fdopen(fd, "w", encoding="utf-8") as file:
                    file.write(snippet)
            except OSError:
                fail(
                    "Users were imported, but the private nginx file could not be saved. "
                    "Run again with a fresh --nginx-file; existing credentials are unchanged.",
                    hint_type="system",
                )
            ok("Private nginx location include saved. Install it inside the existing legacy subscription server.")
    except MeridianError as exc:
        fail(exc)
