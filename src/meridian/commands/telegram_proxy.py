"""`meridian node telegram-proxy` -- enable, update, or remove Telegram WEB proxy on an exit."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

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
from meridian.commands.wizard_prompts import Choice, Prompter
from meridian.console import confirm, err_console, fail, info, ok
from meridian.core.command_inputs import TelegramProxyChangeRequest
from meridian.core.errors import MeridianError
from meridian.core.inputs import is_ip, validate_optional_hostname_value
from meridian.core.setup import SetupDraft
from meridian.core.telegram_web_proxy import (
    TelegramWebProxyIntent,
    auto_reflector_hostname,
    classify_telegram_proxy_hostname,
    generate_web_proxy_base_path,
    is_auto_telegram_proxy_token,
    telegram_proxy_docs_url,
)
from meridian.core.topology import SetupIntent
from meridian.i18n import current_locale, t
from meridian.servers import ServerRegistry

if TYPE_CHECKING:
    from meridian.diagnostics.camouflage import OwnHostname


def prompt_telegram_web_proxy(
    prompt: Prompter,
    server_ref: str,
    address: str,
    *,
    previous: TelegramWebProxyIntent | None,
    reserved: set[str],
    check_own_domain: Callable[[str, str], OwnHostname] | None = None,
) -> TelegramWebProxyIntent | None:
    """Interactive Stage 3 wizard selector for an optional Telegram WEB proxy on one exit."""
    docs = telegram_proxy_docs_url(current_locale())
    reflector = auto_reflector_hostname(address) if is_ip(address) else ""
    if reflector and reflector in reserved:
        reflector = ""

    def validate_proxy_domain(value: str) -> str:
        cleaned = validate_optional_hostname_value(value)
        if not cleaned:
            return ""
        if is_ip(cleaned):
            raise ValueError(t("paths.own_not_ip"))
        if cleaned.lower() in reserved:
            raise ValueError(t("paths.telegram_proxy_dedicated"))
        return cleaned.lower()

    choices = [
        Choice("skip", t("paths.telegram_proxy_skip"), t("paths.telegram_proxy_skip_hint")),
        Choice("own", t("paths.telegram_proxy_own"), t("paths.telegram_proxy_own_hint", address=address)),
        Choice("ddns", t("paths.telegram_proxy_ddns"), t("paths.telegram_proxy_ddns_hint", address=address)),
    ]
    if reflector:
        choices.append(
            Choice("auto", t("paths.telegram_proxy_auto", host=reflector), t("paths.telegram_proxy_auto_hint"))
        )

    default_mode = "skip"
    if previous is not None:
        kind = classify_telegram_proxy_hostname(previous.hostname)
        if kind == "reflector" and reflector:
            default_mode = "auto"
        elif kind == "free_ddns":
            default_mode = "ddns"
        else:
            default_mode = "own"

    prompt.explain(t("paths.telegram_proxy_explain", docs=docs))
    mode = prompt.choose(t("paths.telegram_proxy_mode", address=address), choices, default=default_mode)
    if mode == "skip":
        return None

    if mode == "auto":
        prompt.say(t("paths.telegram_proxy_auto_notice", host=reflector, docs=docs), style="warn")
        hostname = reflector
    else:
        if mode == "ddns":
            prompt.explain(t("paths.telegram_proxy_ddns_steps", address=address, docs=docs))
        else:
            prompt.explain(t("paths.telegram_proxy_own_steps", address=address))
        default_host = (
            previous.hostname
            if previous is not None and classify_telegram_proxy_hostname(previous.hostname) != "reflector"
            else ""
        )
        hostname = prompt.ask(
            t("paths.telegram_proxy_domain", address=address),
            default=default_host,
            validate=validate_proxy_domain,
        )
        if not hostname:
            return None

    if check_own_domain is not None:
        found = check_own_domain(server_ref, hostname)
        if found.state == "unresolved":
            prompt.say(t("paths.own_unresolved", sni=hostname, address=address), style="warn")
        elif found.state == "elsewhere":
            prompt.say(
                t("paths.own_elsewhere", sni=hostname, addresses=", ".join(found.addresses), address=address),
                style="warn",
            )
    base_path = (
        previous.base_path if previous is not None and previous.hostname == hostname else generate_web_proxy_base_path()
    )
    return TelegramWebProxyIntent(
        hostname=hostname,
        base_path=base_path,
        carrier=previous.carrier if previous is not None else "https",
        padding_mode=previous.padding_mode if previous is not None else "dd",
    )


def telegram_proxy_guidance_lines(hostname: str, *, exit_id: str, lang: str = "en") -> list[str]:
    """Return honest, plain-language operator notes for *hostname*."""
    kind = classify_telegram_proxy_hostname(hostname)
    docs = telegram_proxy_docs_url(lang)
    if kind == "reflector":
        return [
            f"Quick-test address ({hostname}) needs no DNS setup, with clear trade-offs:",
            "  - Shared Let's Encrypt weekly cap on sslip.io/nip.io can delay certificates or renewals.",
            "  - Your server IP appears in the address, and shared reflector suffixes are easier to block.",
            "  - Moving to a new server IP changes the hostname, so everyone needs the new link from their page.",
            f"Switch to your own subdomain anytime: meridian node telegram-proxy {exit_id} tg.example.com",
            f"Guide: {docs}",
        ]
    if kind == "free_ddns":
        return [
            f"Free subdomain ({hostname}): keep it DNS-only; it has its own Let's Encrypt quota.",
            "Shared DDNS suffixes depend on the provider and can be blocked as a group; "
            "if you change VPS later, update its A record.",
            f"Guide: {docs}",
        ]
    return [
        f"Keep {hostname} DNS-only (not behind CDN JS challenges); '/' stays stock nginx 404.",
        "Every active eligible person gets their own live-synced Telegram WEB proxy link on their connection page.",
        f"Guide: {docs}",
    ]


def run_exit_telegram_proxy(
    exit_arg: str,
    domain: str = "",
    *,
    carrier: str = "https",
    auto: bool = False,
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
        auto=auto,
        remove=remove,
        yes=yes,
    )
    cluster = load_topology_cluster()
    intent = require_intent(cluster)
    exit_ = resolve_exit(intent, request.target)
    current = exit_.telegram_web_proxy
    registry = ServerRegistry(SERVER_PROFILES_FILE)

    if request.remove:
        if current is None:
            ok(f"Exit {exit_.id} has no Telegram WEB proxy configured")
            return
        try:
            updated = remove_exit_telegram_web_proxy(intent, exit_.id)
        except ValueError as exc:
            fail(str(exc), hint="Check: meridian node list", hint_type="user")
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

    if request.auto or is_auto_telegram_proxy_token(request.domain):
        server = registry.find(exit_.server_ref)
        if server is None:
            fail(
                f"Saved server profile {exit_.server_ref!r} for exit {exit_.id} was not found.",
                hint="Pass an explicit domain name instead, or check `meridian server list`.",
                hint_type="user",
            )
        try:
            normalized_domain = auto_reflector_hostname(server.host)
        except ValueError as exc:
            fail(
                str(exc),
                hint="Pass an explicit domain name for exits saved by hostname rather than IP.",
                hint_type="user",
            )
    else:
        normalized_domain = request.domain.strip().lower()

    if current is not None and current.hostname == normalized_domain and current.carrier == request.carrier:
        ok(f"Exit {exit_.id} already serves Telegram WEB proxy on {current.hostname} ({current.carrier})")
        return
    try:
        updated = set_exit_telegram_web_proxy(intent, exit_.id, normalized_domain, carrier=request.carrier)
    except ValueError as exc:
        fail(str(exc), hint="Check: meridian node list", hint_type="user")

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
        extra_lines=telegram_proxy_guidance_lines(normalized_domain, exit_id=exit_.id, lang=current_locale()),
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
