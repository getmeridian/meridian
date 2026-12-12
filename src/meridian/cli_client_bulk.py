"""Bulk client command registration; all actions share the people-query flags."""

from __future__ import annotations

from typing import Annotated

import typer

from meridian.cli_options import (
    DeviceLimit,
    Expires,
    Json,
    NoRenewal,
    RenewalCalendarMonths,
    RenewalCap,
    RenewalDays,
    ResetAnchorDay,
    TrafficLimit,
    TrafficResetPeriod,
    Yes,
)
from meridian.cli_people import (
    Attention,
    Clients,
    Expiring,
    Lifecycle,
    Never,
    Order,
    Profile,
    Quota,
    Reason,
    Search,
    Sort,
    Status,
    Tag,
)

bulk_app = typer.Typer(help="Review and change many people in one transaction", no_args_is_help=True)
DryRun = Annotated[
    bool, typer.Option("--dry-run", help="Return the frozen preview without committing", rich_help_panel="Review")
]


@bulk_app.command("extend", rich_help_panel="Reviewed changes")
def bulk_extend(
    days: str | None = typer.Option(None, "--days", help="Extend by 1–3650 whole days"),
    months: str | None = typer.Option(None, "--months", help="Extend by 1–120 calendar months"),
    q: Search = "",
    status: Status = "",
    tag: Tag = None,
    match_profile: Profile = "",
    expiring: Expiring = None,
    quota: Quota = None,
    never: Never = False,
    attention: Attention = False,
    reason: Reason = "",
    lifecycle: Lifecycle = "",
    sort: Sort = "name",
    order: Order = None,
    clients: Clients = None,
    dry_run: DryRun = False,
    yes: Yes = False,
    _json: Json = False,
) -> None:
    """Extend expiry by days or months for selected people"""
    from meridian.commands.client_bulk import run_bulk

    run_bulk("extend", locals())


@bulk_app.command("expiry", rich_help_panel="Reviewed changes")
def bulk_expiry(
    expires: Expires = None,
    q: Search = "",
    status: Status = "",
    tag: Tag = None,
    match_profile: Profile = "",
    expiring: Expiring = None,
    quota: Quota = None,
    never: Never = False,
    attention: Attention = False,
    reason: Reason = "",
    lifecycle: Lifecycle = "",
    sort: Sort = "name",
    order: Order = None,
    clients: Clients = None,
    dry_run: DryRun = False,
    yes: Yes = False,
    _json: Json = False,
) -> None:
    """Set or clear the expiry date for selected people"""
    from meridian.commands.client_bulk import run_bulk

    run_bulk("expiry", locals())


@bulk_app.command("quota", rich_help_panel="Reviewed changes")
def bulk_quota(
    limit: TrafficLimit = None,
    reset: TrafficResetPeriod = None,
    reset_day: ResetAnchorDay = None,
    q: Search = "",
    status: Status = "",
    tag: Tag = None,
    match_profile: Profile = "",
    expiring: Expiring = None,
    quota: Quota = None,
    never: Never = False,
    attention: Attention = False,
    reason: Reason = "",
    lifecycle: Lifecycle = "",
    sort: Sort = "name",
    order: Order = None,
    clients: Clients = None,
    dry_run: DryRun = False,
    yes: Yes = False,
    _json: Json = False,
) -> None:
    """Set or clear traffic limits and reset periods for selected people"""
    from meridian.commands.client_bulk import run_bulk

    run_bulk("quota", locals())


@bulk_app.command("reset-traffic", rich_help_panel="Reviewed changes")
def bulk_reset_traffic(
    q: Search = "",
    status: Status = "",
    tag: Tag = None,
    match_profile: Profile = "",
    expiring: Expiring = None,
    quota: Quota = None,
    never: Never = False,
    attention: Attention = False,
    reason: Reason = "",
    lifecycle: Lifecycle = "",
    sort: Sort = "name",
    order: Order = None,
    clients: Clients = None,
    dry_run: DryRun = False,
    yes: Yes = False,
    _json: Json = False,
) -> None:
    """Reset period traffic to zero for selected people"""
    from meridian.commands.client_bulk import run_bulk

    run_bulk("reset-traffic", locals())


@bulk_app.command("enable", rich_help_panel="Reviewed changes")
def bulk_enable(
    q: Search = "",
    status: Status = "",
    tag: Tag = None,
    match_profile: Profile = "",
    expiring: Expiring = None,
    quota: Quota = None,
    never: Never = False,
    attention: Attention = False,
    reason: Reason = "",
    lifecycle: Lifecycle = "",
    sort: Sort = "name",
    order: Order = None,
    clients: Clients = None,
    dry_run: DryRun = False,
    yes: Yes = False,
    _json: Json = False,
) -> None:
    """Enable selected suspended people"""
    from meridian.commands.client_bulk import run_bulk

    run_bulk("enable", locals())


@bulk_app.command("disable", rich_help_panel="Reviewed changes")
def bulk_disable(
    q: Search = "",
    status: Status = "",
    tag: Tag = None,
    match_profile: Profile = "",
    expiring: Expiring = None,
    quota: Quota = None,
    never: Never = False,
    attention: Attention = False,
    reason: Reason = "",
    lifecycle: Lifecycle = "",
    sort: Sort = "name",
    order: Order = None,
    clients: Clients = None,
    dry_run: DryRun = False,
    yes: Yes = False,
    _json: Json = False,
) -> None:
    """Suspend selected people"""
    from meridian.commands.client_bulk import run_bulk

    run_bulk("disable", locals())


@bulk_app.command("tag", rich_help_panel="Reviewed changes")
def bulk_tag(
    set_tag: str | None = typer.Option(None, "--set-tag", help="Set a tag; none clears it"),
    q: Search = "",
    status: Status = "",
    tag: Tag = None,
    match_profile: Profile = "",
    expiring: Expiring = None,
    quota: Quota = None,
    never: Never = False,
    attention: Attention = False,
    reason: Reason = "",
    lifecycle: Lifecycle = "",
    sort: Sort = "name",
    order: Order = None,
    clients: Clients = None,
    dry_run: DryRun = False,
    yes: Yes = False,
    _json: Json = False,
) -> None:
    """Set or clear the private tag for selected people"""
    from meridian.commands.client_bulk import run_bulk

    run_bulk("tag", locals())


@bulk_app.command("devices", rich_help_panel="Reviewed changes")
def bulk_devices(
    devices: DeviceLimit = None,
    q: Search = "",
    status: Status = "",
    tag: Tag = None,
    match_profile: Profile = "",
    expiring: Expiring = None,
    quota: Quota = None,
    never: Never = False,
    attention: Attention = False,
    reason: Reason = "",
    lifecycle: Lifecycle = "",
    sort: Sort = "name",
    order: Order = None,
    clients: Clients = None,
    dry_run: DryRun = False,
    yes: Yes = False,
    _json: Json = False,
) -> None:
    """Set, exempt, or inherit device caps for selected people"""
    from meridian.commands.client_bulk import run_bulk

    run_bulk("devices", locals())


@bulk_app.command("renewal", rich_help_panel="Reviewed changes")
def bulk_renewal(
    renew_days: RenewalDays = None,
    renew_months: RenewalCalendarMonths = None,
    renewals: RenewalCap = None,
    no_renew: NoRenewal = False,
    q: Search = "",
    status: Status = "",
    tag: Tag = None,
    match_profile: Profile = "",
    expiring: Expiring = None,
    quota: Quota = None,
    never: Never = False,
    attention: Attention = False,
    reason: Reason = "",
    lifecycle: Lifecycle = "",
    sort: Sort = "name",
    order: Order = None,
    clients: Clients = None,
    dry_run: DryRun = False,
    yes: Yes = False,
    _json: Json = False,
) -> None:
    """Configure or disable automatic renewal for selected people"""
    from meridian.commands.client_bulk import run_bulk

    run_bulk("renewal", locals())


@bulk_app.command("profiles", rich_help_panel="Reviewed changes")
def bulk_profiles(
    set_profile: list[str] | None = typer.Option(
        None, "--set-profile", metavar="PROFILE", help="Replace memberships; repeat for every profile to keep"
    ),
    q: Search = "",
    status: Status = "",
    tag: Tag = None,
    match_profile: Profile = "",
    expiring: Expiring = None,
    quota: Quota = None,
    never: Never = False,
    attention: Attention = False,
    reason: Reason = "",
    lifecycle: Lifecycle = "",
    sort: Sort = "name",
    order: Order = None,
    clients: Clients = None,
    dry_run: DryRun = False,
    yes: Yes = False,
    _json: Json = False,
) -> None:
    """Replace access profile memberships for selected people"""
    from meridian.commands.client_bulk import run_bulk

    run_bulk("set-profiles", locals())


@bulk_app.command("remove", rich_help_panel="Reviewed changes")
def bulk_remove(
    q: Search = "",
    status: Status = "",
    tag: Tag = None,
    match_profile: Profile = "",
    expiring: Expiring = None,
    quota: Quota = None,
    never: Never = False,
    attention: Attention = False,
    reason: Reason = "",
    lifecycle: Lifecycle = "",
    sort: Sort = "name",
    order: Order = None,
    clients: Clients = None,
    dry_run: DryRun = False,
    yes: Yes = False,
    _json: Json = False,
) -> None:
    """Remove selected people atomically through the control service"""
    from meridian.commands.client_bulk import run_bulk

    run_bulk("delete", locals())


@bulk_app.command("undo", rich_help_panel="Receipts")
def bulk_undo(
    receipt_id: str = typer.Argument(..., help="ID returned by a bulk commit"),
    yes: Yes = False,
    dry_run: DryRun = False,
    _json: Json = False,
) -> None:
    """Undo reversible fields within ten minutes when every person is unchanged"""
    from meridian.commands.client_bulk import run_receipt

    run_receipt(receipt_id, undo=True, yes=yes, dry_run=dry_run)


@bulk_app.command("receipt", rich_help_panel="Receipts")
def bulk_receipt(
    receipt_id: str = typer.Argument(..., help="ID returned by a bulk commit"),
    _json: Json = False,
) -> None:
    """Read a durable receipt without private notes or credentials"""
    from meridian.commands.client_bulk import run_receipt

    run_receipt(receipt_id)
