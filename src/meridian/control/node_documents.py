"""Compose a node's document: its reviewed spec plus one users resource per managed inbound."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from math import ceil
from typing import Any, Protocol

from meridian.control.errors import ServiceError
from meridian.control.models import ManagedInbound, NodeSpec, UserRecord, users_resource_id
from meridian.control.web_proxy_config import web_proxy_resources
from meridian.core.access_profiles import may_use_inbound

RetiredUsers = UserRecord | list[UserRecord] | None


class NodeDocumentComposer(Protocol):
    def __call__(self, *, retired: RetiredUsers = None) -> None: ...


def with_users(
    spec: NodeSpec,
    users: list[UserRecord],
    *,
    profiles: Mapping[str, Sequence[str]] | None = None,
    offline_expiry: bool = False,
) -> list[dict[str, Any]]:
    """Insert one users resource per managed inbound right after the Xray config."""
    resources = [resource.model_dump(mode="json") for resource in spec.resources]
    configs = [index for index, resource in enumerate(resources) if resource["kind"] == "xray_config"]
    active = [user for user in users if user.status == "active"]
    policy = spec.access_profiles if profiles is None else profiles
    if spec.managed_inbounds:
        if len(configs) != 1:
            raise ServiceError("invalid_request", "Managed inbounds need exactly one xray_config resource.", 400)
        config_id = resources[configs[0]]["id"]
        inserted = [
            users_resource(
                inbound,
                [user for user in active if may_use_inbound(user.profiles, policy, inbound.inbound_ref)],
                config_id,
                offline_expiry=offline_expiry,
            )
            for inbound in spec.managed_inbounds
        ]
        resources = [*resources[: configs[0] + 1], *inserted, *resources[configs[0] + 1 :]]
    if spec.web_proxy is not None:
        refs = spec.web_proxy.inbound_refs
        eligible = (
            [user for user in active if any(may_use_inbound(user.profiles, policy, ref) for ref in refs)]
            if policy and refs
            else active
        )
        resources = [*resources, *web_proxy_resources(spec.web_proxy, eligible)]
    return resources


def users_resource(
    inbound: ManagedInbound, users: list[UserRecord], config_id: str, *, offline_expiry: bool = False
) -> dict[str, Any]:
    def deadline(user: UserRecord) -> dict[str, int]:
        if offline_expiry and user.expire_at:
            return {"expires_unix": ceil(datetime.fromisoformat(user.expire_at).timestamp())}
        return {}

    if inbound.protocol == "hysteria2":
        return {
            "id": users_resource_id(inbound.tag),
            "depends_on": [config_id],
            "kind": "hysteria2_users",
            "inbound_tag": inbound.tag,
            "users": [{"user_id": user.user_id, "auth": user.uuid, **deadline(user)} for user in users],
        }
    return {
        "id": users_resource_id(inbound.tag),
        "depends_on": [config_id],
        "kind": "xray_users",
        "inbound_tag": inbound.tag,
        # An imported UUID keeps its case for Hysteria2; the document wants VLESS UUIDs lowercase.
        "users": [
            {"user_id": user.user_id, "uuid": user.uuid.lower(), "flow": inbound.flow, **deadline(user)}
            for user in users
        ],
    }
