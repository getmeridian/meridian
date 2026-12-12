"""`meridian node telegram-proxy` -- enable, update, or remove Telegram WEB proxy on an exit."""

from __future__ import annotations

import typer
from rich.markup import escape

from meridian.cluster import ClusterConfig
from meridian.commands._helpers import (
    apply_reviewed_intent,
    load_topology_cluster,
    require_intent,
    resolve_exit,
    reviewed_runtime,
)
from meridian.commands._validation import validate_command_input
from meridian.commands.sni import require_own_hostname
from meridian.console import confirm, err_console, fail, info, ok
from meridian.core.command_inputs import TelegramProxyChangeRequest
from meridian.core.errors import MeridianError
from meridian.core.setup import SetupDraft
from meridian.core.topology import SetupIntent
from meridian.servers import ServerRegistry


def run_exit_telegram_proxy(
    exit_arg: str,
    domain: str = "",
    *,
    carrier: str = "https",
    remove: bool = False,
    yes: bool = False,
) -> None:
    """Attach, update, or remove Telegram WEB proxy (`telemt` WEB mode) on an existing exit."""
    from meridian.config import SERVER_PROFILES_FILE
    from meridian.setup.editor import remove_exit_telegram_web_proxy, set_exit_telegram_web_proxy

    request = validate_command_input(
        TelegramProxyChangeRequest,
        "Invalid node telegram-proxy request",
        target=exit_arg,
        domain=domain,
        carrier=carrier,
        remove=remove,
        yes=yes,
    )
    cluster = load_topology_cluster()
    intent = require_intent(cluster)
    exit_ = resolve_exit(intent, request.target)
    current = exit_.telegram_web_proxy

    if request.remove:
        if current is None:
            ok(f"Exit {exit_.id} has no Telegram WEB proxy configured")
            return
        try:
            updated = remove_exit_telegram_web_proxy(intent, exit_.id)
        except ValueError as exc:
            fail(str(exc), hint="Check: meridian node list", hint_type="user")
        registry = ServerRegistry(SERVER_PROFILES_FILE)
        _review_and_apply(
            cluster,
            registry,
            updated,
            title=f"Remove Telegram WEB proxy from exit {exit_.id} ({current.hostname})",
            confirm_prompt=f"Remove Telegram WEB proxy from exit {exit_.id}?",
            done_message=f"Telegram WEB proxy removed from exit {exit_.id}",
            extra_lines=[
                "People's connection pages will stop showing Telegram WEB proxy links for this exit.",
            ],
            yes=request.yes,
        )
        return

    normalized_domain = request.domain.strip().lower()
    if current is not None and current.hostname == normalized_domain and current.carrier == request.carrier:
        ok(f"Exit {exit_.id} already serves Telegram WEB proxy on {current.hostname} ({current.carrier})")
        return
    try:
        updated = set_exit_telegram_web_proxy(intent, exit_.id, normalized_domain, carrier=request.carrier)
    except ValueError as exc:
        fail(str(exc), hint="Check: meridian node list", hint_type="user")

    registry = ServerRegistry(SERVER_PROFILES_FILE)
    if current is None or current.hostname != normalized_domain:
        require_own_hostname(registry, exit_.server_ref, normalized_domain)

    action = (
        f"Update Telegram WEB proxy on exit {exit_.id}: {current.hostname} ({current.carrier})"
        f" -> {normalized_domain} ({request.carrier})"
        if current is not None
        else f"Enable Telegram WEB proxy on exit {exit_.id}: {normalized_domain} ({request.carrier})"
    )
    _review_and_apply(
        cluster,
        registry,
        updated,
        title=action,
        confirm_prompt=f"Apply Telegram WEB proxy on exit {exit_.id} ({normalized_domain})?",
        done_message=f"Telegram WEB proxy active on exit {exit_.id} ({normalized_domain}, {request.carrier})",
        extra_lines=[
            f"Keep {normalized_domain} DNS-only (not behind CDN JS challenges); '/' stays stock nginx 404.",
            "Every active eligible person gets their own live-synced Telegram WEB proxy link on their connection page.",
        ],
        yes=request.yes,
    )


def _review_and_apply(
    cluster: ClusterConfig,
    registry: ServerRegistry,
    updated: SetupIntent,
    *,
    title: str,
    confirm_prompt: str,
    done_message: str,
    extra_lines: list[str],
    yes: bool,
) -> None:
    try:
        review = reviewed_runtime(registry, cluster).review(SetupDraft.from_intent(updated), cluster=cluster)
    except MeridianError as exc:
        fail(exc)
    err_console.print()
    err_console.print(f"  [bold]{escape(title)}[/bold]")
    for line in extra_lines:
        err_console.print(f"  {escape(line)}")
    if review.retiring:
        err_console.print(f"  Retiring {len(review.retiring)} resource(s):")
        for binding in review.retiring:
            err_console.print(f"    [red]remove[/red] {escape(binding.logical_id)}")
    err_console.print(f"  [dim]Review {review.review_hash}[/dim]")
    err_console.print()
    if not yes and not confirm(confirm_prompt):
        raise typer.Exit(1)

    apply_reviewed_intent(
        cluster,
        registry,
        updated,
        failure=f"Failed to converge Telegram WEB proxy change: {title}",
        hint="Fix the cause and rerun this command or `meridian apply`.",
        expected_plan_hash=review.review_hash,
    )
    ok(done_message)
    info("Verify with: meridian check  and  meridian test --probe")
    err_console.print()
