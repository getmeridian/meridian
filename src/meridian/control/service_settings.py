"""Read and persist the control service's topology-owned delivery settings."""

from __future__ import annotations

import json
from collections.abc import Callable

from pydantic import TypeAdapter

from meridian.control.access_memberships import profile_access_hash, read_access_profiles, save_access_profiles
from meridian.control.delivery_policy_settings import read_delivery_policies, save_delivery_policies
from meridian.control.delivery_settings import (
    client_routing,
    save_client_routing,
    save_update_interval_hours,
    update_interval_hours,
)
from meridian.control.errors import ServiceError
from meridian.control.models import ServiceSettings
from meridian.control.page_settings import page_settings, save_page_settings
from meridian.control.presentation import VERSION_KEY, merge_topology_settings, read_presentation
from meridian.control.profile_declarations import (
    check_profile_declarations,
    read_profile_declarations_hash,
    save_profile_declarations_hash,
)
from meridian.control.response_rule_settings import read_response_rules, save_response_rules
from meridian.control.server_allowances import save_server_settings, server_settings
from meridian.control.store import Store
from meridian.control.times import utc_now
from meridian.core.connection_choices import ConnectionChoices
from meridian.core.telegram_web_proxy import TelegramWebProxySpec

_WEB_PROXIES_KEY = "telegram_web_proxies"
_WEB_PROXIES_ADAPTER = TypeAdapter(list[TelegramWebProxySpec])


def _read_web_proxies(store: Store) -> list[TelegramWebProxySpec]:
    raw = store.meta(_WEB_PROXIES_KEY)
    if not raw:
        return []
    return _WEB_PROXIES_ADAPTER.validate_json(raw)


def _save_web_proxies(store: Store, proxies: list[TelegramWebProxySpec]) -> None:
    if proxies:
        payload = json.dumps([item.model_dump(mode="json") for item in proxies], ensure_ascii=True)
        store.set_meta(_WEB_PROXIES_KEY, payload)
    else:
        store.set_meta(_WEB_PROXIES_KEY, "")


def save_settings(
    store: Store,
    settings: ServiceSettings,
    *,
    compose: Callable[[], None] | None = None,
    now: Callable[[], str] = utc_now,
    adopt_presentation: bool = False,
    expected_presentation_version: int | None = None,
    expected_access_hash: str | None = None,
    expected_profile_declarations_hash: str | None = None,
) -> ServiceSettings:
    with store.transaction():
        if expected_access_hash is not None and expected_access_hash != profile_access_hash(store):
            raise ServiceError("stale_access", "Profile membership changed since review. Preview again.", 409)
        check_profile_declarations(
            store,
            settings,
            current_profiles=read_access_profiles(store),
            expected_access_hash=expected_access_hash,
            expected_profile_declarations_hash=expected_profile_declarations_hash,
        )
        previous = read_presentation(store)
        if (
            adopt_presentation
            and (not previous.seeded or expected_presentation_version is not None)
            and expected_presentation_version != previous.version
        ):
            raise ServiceError("stale_presentation", "Presentation changed before handover. Review again.", 409)
        settings = merge_topology_settings(store, settings, previous, adopt=adopt_presentation)
        save_access_profiles(store, settings.access_profiles)
        save_profile_declarations_hash(store, settings.access_profile_declarations_hash)
        save_delivery_policies(store, settings, access_profiles=settings.access_profiles)
        unknown_choices = sorted(settings.connection_choices.profiles.keys() - settings.access_profiles.keys())
        if unknown_choices:
            raise ServiceError(
                "unknown_profile", "Connection choices name unknown access profiles: " + ", ".join(unknown_choices), 400
            )
        store.set_meta(
            "connection_choices", settings.connection_choices.model_dump_json() if settings.connection_choices else ""
        )
        save_response_rules(store, settings)
        store.set_meta("profile_title", settings.profile_title)
        store.set_meta("public_url", settings.public_url)
        save_update_interval_hours(store, settings.update_interval_hours)
        save_client_routing(store, settings.client_routing)
        save_page_settings(store, settings)
        _save_web_proxies(store, settings.telegram_web_proxies)
        save_server_settings(store, settings.servers, now())
        if read_presentation(store) != previous:
            store.set_meta(VERSION_KEY, str(previous.version + 1))
        if compose is not None:
            compose()
        return read_settings(store)


def read_settings(store: Store) -> ServiceSettings:
    policies = read_delivery_policies(store)
    return ServiceSettings(
        access_profiles=read_access_profiles(store),
        access_profile_declarations_hash=read_profile_declarations_hash(store),
        profile_title=store.meta("profile_title") or "Meridian",
        public_url=store.meta("public_url") or "",
        update_interval_hours=update_interval_hours(store),
        client_routing=client_routing(store),
        delivery_policies=policies.delivery_policies,
        default_policy=policies.default_policy,
        profile_policies=policies.profile_policies,
        connection_choices=ConnectionChoices.model_validate_json(store.meta("connection_choices") or "{}"),
        response_rules=read_response_rules(store),
        servers=server_settings(store),
        telegram_web_proxies=_read_web_proxies(store),
        **page_settings(store).model_dump(),
    )
