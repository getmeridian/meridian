"""Topology and setup entries for the public schema catalog."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from meridian.core.node_commands import NodeExitSettings, NodeSetRequest, NodeSetResult
from meridian.core.schema_envelopes import make_command_envelope
from meridian.core.setup import (
    SetupAccessSelection,
    SetupDraft,
    SetupExitPaths,
    SetupExitRole,
    SetupGatewayRole,
    SetupPathSelection,
    SetupRelayRole,
    SetupRoleSelection,
    SetupRoutingSelection,
)
from meridian.core.topology import (
    AccessIntent,
    ControlPlaneIntent,
    DeliveryIntent,
    EgressOverrideIntent,
    EgressPoolIntent,
    ExitIntent,
    OrderedRouteIntent,
    ProtocolPathIntent,
    RoutingGatewayIntent,
    SetupIntent,
    TopologyServerShelfItem,
    TransparentRelayIntent,
)

TOPOLOGY_SCHEMAS: dict[str, type[BaseModel]] = {
    "setup-access-selection": SetupAccessSelection,
    "setup-draft": SetupDraft,
    "setup-exit-paths": SetupExitPaths,
    "setup-exit-role": SetupExitRole,
    "setup-gateway-role": SetupGatewayRole,
    "setup-path-selection": SetupPathSelection,
    "setup-relay-role": SetupRelayRole,
    "setup-role-selection": SetupRoleSelection,
    "setup-routing-selection": SetupRoutingSelection,
    "setup-intent": SetupIntent,
    "access-intent": AccessIntent,
    "control-plane-intent": ControlPlaneIntent,
    "delivery-intent": DeliveryIntent,
    "egress-override-intent": EgressOverrideIntent,
    "egress-pool-intent": EgressPoolIntent,
    "exit-intent": ExitIntent,
    "ordered-route-intent": OrderedRouteIntent,
    "protocol-path-intent": ProtocolPathIntent,
    "routing-gateway-intent": RoutingGatewayIntent,
    "transparent-relay-intent": TransparentRelayIntent,
    "topology-server-shelf-item": TopologyServerShelfItem,
    "node-exit-settings": NodeExitSettings,
    "node-set-request": NodeSetRequest,
    "node-set": NodeSetResult,
}


def topology_command_schemas(base: type[BaseModel], empty: type[BaseModel]) -> dict[str, type[BaseModel]]:
    """Compose node/topology command envelopes with the catalog's shared base and terminal body."""
    _success, _terminal, node_set_envelope = make_command_envelope(
        "NodeSet",
        "node.set",
        NodeSetResult,
        envelope_base=base,
        failure_data_type=empty,
        success_statuses=Literal["ok", "changed", "no_changes"],
        doc="Envelope schema for `meridian node set EXIT --json`.",
    )
    return {"node-set-envelope": node_set_envelope}
