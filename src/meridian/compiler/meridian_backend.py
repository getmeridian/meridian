"""Meridian control-service backend: the walking skeleton's resource kinds (#95).

The Remnawave compile already places ports, nginx routes, certificates, and
firewall rules. For the skeleton this module keeps those server-side kinds and
replaces the panel-shaped ones: the control plane becomes `control_service`, an
exit's or routing gateway's Profile, Inbounds, binding, and node become one
`agent_runtime` plus one `node_workload` (a gateway's pools, routes, and gateway
resource fold into it), and primary Hosts become `client_endpoint`s. People have no
compiled resources. Squads, templates, service users, node-API firewall rules, and
panel probes have no equivalent. Once Remnawave is gone the compiler emits these directly.
"""

from __future__ import annotations

from meridian.compiler.access_profiles import compile_access_profiles
from meridian.compiler.builder import PlanBuilder
from meridian.compiler.client_delivery import ALT_FINGERPRINT_TAG
from meridian.compiler.errors import TopologyCompileError
from meridian.compiler.models import (
    AccessUserPayload,
    AgentRuntimePayload,
    CertificatePayload,
    ClientEndpointPayload,
    CompiledResource,
    ConfigProfilePayload,
    ControlPlaneRuntimePayload,
    ControlServicePayload,
    EgressPoolPayload,
    FirewallRulePayload,
    HostPayload,
    NodeRuntimePayload,
    NodeWorkloadPayload,
    ResourcePayload,
    ResourcePostcondition,
    RouteRulePayload,
    RoutingGatewayPayload,
    ServerBaselinePayload,
    ServiceSettingsPayload,
    SubscriptionSettingsPayload,
    WebProxyRuntimePayload,
    make_resource,
)
from meridian.compiler.web_proxy import web_proxy_runtime_id
from meridian.core.access_profiles import profile_declarations_hash
from meridian.core.server_allowances import ServerAllowanceSpec, ServerMetadata
from meridian.core.telegram_web_proxy import TelegramWebProxySpec
from meridian.core.topology import SetupIntent

CONTROL_SERVICE_ID = "control:service"
SERVICE_SETTINGS_ID = "settings:service"


def _server_settings(intent: SetupIntent) -> dict[str, ServerAllowanceSpec]:
    agents = {item.server_ref: item.id for item in intent.exits}
    agents.update({item.server_ref: item.id for item in intent.routing_gateways})
    return {
        ref: ServerAllowanceSpec(node_id=agents.get(ref), metadata=ServerMetadata())
        for ref in sorted(intent.declared_server_refs())
    }


def validate_meridian_backend(intent: SetupIntent) -> None:
    """Refuse what the control service cannot run yet.

    Exits (bare-IP or domain, WSS, self-steal, egress overrides, WARP, Telegram WEB proxy),
    Realm relays, routing gateways with pools and routes, a control domain, and a control server
    without an exit (its bootstrap falls back to default backend ports, as a panel-only server's
    does) run; their nginx, certificates, and firewall rules are shared server kinds, and WARP
    installs over SSH with the agent (`AgentRuntimePayload.warp`). Client IP forwarding changes
    the PROXY protocol chain in front of every workload and waits for its own review.
    """
    if intent.forward_client_ips:
        raise TopologyCompileError("Meridian's control service does not support client IP forwarding yet.")


def _web_proxy_spec(
    exit_id: str,
    intent: SetupIntent,
    old: dict[str, CompiledResource],
    *,
    inbound_refs: list[str],
) -> tuple[TelegramWebProxySpec | None, list[str]]:
    runtime_id = web_proxy_runtime_id(exit_id)
    resource = old.get(runtime_id)
    if resource is None:
        return None, []
    payload = resource.payload
    assert isinstance(payload, WebProxyRuntimePayload)
    exit_ = next((item for item in intent.exits if item.id == exit_id), None)
    region = exit_.region if exit_ is not None else ""
    spec = TelegramWebProxySpec(
        exit_ref=exit_id,
        hostname=payload.hostname,
        base_path=payload.base_path,
        listen_port=payload.listen_port,
        decoy_port=payload.decoy_port,
        api_port=payload.api_port,
        carrier=payload.carrier,  # type: ignore[arg-type]
        padding_mode=payload.padding_mode,  # type: ignore[arg-type]
        region=region,
        inbound_refs=inbound_refs,
    )
    extra = [runtime_id]
    for candidate_id, candidate in old.items():
        if (
            candidate.payload.kind == "nginx_artifact"
            and candidate.payload.layer == "http"
            and candidate.payload.tls_hostname == payload.hostname
            and candidate.payload.server_ref == payload.server_ref
        ):
            extra.append(candidate_id)
    return spec, extra


def to_meridian_backend(builder: PlanBuilder, intent: SetupIntent) -> PlanBuilder:
    """Return a builder whose panel-shaped resources are replaced by Meridian's own kinds."""
    old = builder.resources
    access_profiles = compile_access_profiles(intent, old)
    renamed: dict[str, str | None] = {}
    replacements: dict[str, tuple[ResourcePayload, list[str], list[ResourcePostcondition]]] = {}

    def replace(
        logical_id: str,
        payload: ResourcePayload,
        sources: list[str],
        *,
        extra: list[str] | None = None,
        connected: bool = False,
    ) -> None:
        """Replace *sources* by one resource that inherits their outside dependencies."""
        for source in sources:
            renamed[source] = logical_id
        inherited = {dep for source in sources for dep in old[source].dependencies} - set(sources)
        conditions = _connected(logical_id) if connected else _exists(logical_id)
        replacements[logical_id] = (payload, sorted({*inherited, *(extra or [])}), conditions)

    for logical_id, resource in old.items():
        payload = resource.payload
        if isinstance(payload, ControlPlaneRuntimePayload):
            replace(
                CONTROL_SERVICE_ID,
                ControlServicePayload(
                    server_ref=payload.server_ref,
                    public_hostname=payload.public_hostname,
                    internal_https_port=payload.internal_https_port,
                ),
                [logical_id],
            )
        elif isinstance(payload, NodeRuntimePayload):
            exit_id = payload.workload_ref
            profile = old[f"profile:{exit_id}"].payload
            assert isinstance(profile, ConfigProfilePayload)
            agent_id = f"agent:{exit_id}"
            replacements[agent_id] = (
                AgentRuntimePayload(workload_ref=exit_id, server_ref=payload.server_ref, warp=payload.warp),
                [CONTROL_SERVICE_ID, *(dep for dep in resource.dependencies if dep.startswith("baseline:"))],
                _connected(agent_id),
            )
            workload_id = f"workload:{exit_id}"
            web_proxy, web_proxy_deps = _web_proxy_spec(
                exit_id,
                intent,
                old,
                inbound_refs=list(profile.inbound_refs) if access_profiles else [],
            )
            replace(
                workload_id,
                NodeWorkloadPayload(
                    workload_ref=exit_id,
                    server_ref=payload.server_ref,
                    agent_ref=agent_id,
                    profile=profile,
                    access_profiles=access_profiles,
                    web_proxy=web_proxy,
                ),
                [f"profile:{exit_id}", f"binding:{exit_id}", logical_id, *profile.inbound_refs],
                extra=[agent_id, *web_proxy_deps],
                connected=True,
            )
        elif isinstance(payload, HostPayload):
            # Keep the entries Base64 clients see; the service renders every other format from them.
            if payload.is_hidden or "XRAY_BASE64" in payload.exclude_from_subscription_types:
                renamed[logical_id] = None
                continue
            replace(
                "endpoint:" + logical_id.removeprefix("host:"),
                ClientEndpointPayload(
                    owner_ref=payload.owner_ref,
                    # A relay owns its Host, but the keys belong to the exit whose node serves it.
                    workload_ref=_workload_of(payload, old),
                    inbound_ref=payload.inbound_ref if access_profiles else "",
                    remark=payload.remark,
                    protocol=payload.protocol,
                    address_server_ref=payload.address_server_ref,
                    address=payload.address,
                    public_port=payload.public_port,
                    sni=payload.sni,
                    host=payload.host,
                    path=payload.path,
                    fingerprint=payload.fingerprint,
                    position=payload.view_position,
                    fingerprint_copy=ALT_FINGERPRINT_TAG in payload.tags,
                ),
                [logical_id],
            )
        elif isinstance(payload, AccessUserPayload):
            renamed[logical_id] = None
        elif isinstance(payload, SubscriptionSettingsPayload):
            renamed[logical_id] = SERVICE_SETTINGS_ID
            telegram_web_proxies: list[TelegramWebProxySpec] = []
            for exit_ in intent.exits_in_delivery_order():
                profile_resource = old.get(f"profile:{exit_.id}")
                inbound_refs = (
                    list(profile_resource.payload.inbound_refs)
                    if access_profiles
                    and profile_resource is not None
                    and isinstance(profile_resource.payload, ConfigProfilePayload)
                    else []
                )
                spec, _ = _web_proxy_spec(exit_.id, intent, old, inbound_refs=inbound_refs)
                if spec is not None:
                    telegram_web_proxies.append(spec)
            replacements[SERVICE_SETTINGS_ID] = (
                ServiceSettingsPayload(
                    access_profiles=access_profiles,
                    access_profile_declarations_hash=(
                        profile_declarations_hash(intent.access_profiles) if intent.access_profiles else None
                    ),
                    servers=_server_settings(intent),
                    profile_title="Meridian",
                    client_routing=payload.client_routing,
                    delivery_policies=intent.delivery.delivery_policies,
                    default_policy=intent.delivery.default_policy,
                    profile_policies=intent.delivery.profile_policies,
                    connection_choices=intent.delivery.connection_choices,
                    response_rules=intent.delivery.response_rules,
                    exit_countries=list(
                        dict.fromkeys(exit_.region for exit_ in intent.exits_in_delivery_order() if exit_.region)
                    ),
                    telegram_web_proxies=telegram_web_proxies,
                ),
                [CONTROL_SERVICE_ID],
                _exists(SERVICE_SETTINGS_ID),
            )
        elif isinstance(payload, RoutingGatewayPayload | EgressPoolPayload | RouteRulePayload):
            # The gateway's node spec carries its edges, balancers, and rules; its agent applies them at once.
            gateway_ref = payload.gateway_id if isinstance(payload, RoutingGatewayPayload) else payload.gateway_ref
            renamed[logical_id] = f"workload:{gateway_ref}"
        elif isinstance(payload, ServerBaselinePayload):
            replacements[logical_id] = (
                payload.model_copy(update={"install_docker": False}),
                list(resource.dependencies),
                list(resource.postconditions),
            )
        elif _panel_only(payload, old):
            renamed[logical_id] = None

    settings, dependencies, conditions = replacements[SERVICE_SETTINGS_ID]
    replacements[SERVICE_SETTINGS_ID] = (
        settings,
        sorted(
            {
                *dependencies,
                *(
                    logical_id
                    for logical_id, (payload, _, _) in replacements.items()
                    if isinstance(payload, NodeWorkloadPayload | ClientEndpointPayload)
                ),
            }
        ),
        conditions,
    )
    result = PlanBuilder()
    for logical_id, resource in old.items():
        if logical_id in renamed:
            continue
        payload, dependencies, conditions = replacements.get(
            logical_id, (resource.payload, list(resource.dependencies), list(resource.postconditions))
        )
        dependencies = _rewrite(dependencies, renamed, logical_id)
        if isinstance(payload, CertificatePayload):
            # A Hysteria2 workload loads its certificate at startup, so the certificate never waits on it.
            dependencies = [dep for dep in dependencies if not dep.startswith("workload:")]
        result.resources[logical_id] = make_resource(
            logical_id,
            payload,
            dependencies=dependencies,
            postconditions=conditions,
        )
    for logical_id, (payload, dependencies, conditions) in replacements.items():
        if logical_id in old:
            continue
        result.resources[logical_id] = make_resource(
            logical_id,
            payload,
            dependencies=_rewrite(dependencies, renamed, logical_id),
            postconditions=conditions,
        )
    return result


def _panel_only(payload: ResourcePayload, old: dict[str, CompiledResource]) -> bool:
    """Kinds with no Meridian equivalent: squads, templates, panel probes, the node-API rule.

    A gateway's service users go too: each bridge's one client ID derives from its exit's keys.
    """
    if payload.kind in {"internal_squad", "external_squad", "subscription_template", "probe", "service_user"}:
        return True
    if isinstance(payload, FirewallRulePayload):
        # Exactly a node's API rule: its server and port, opened to the control server alone. A relay
        # hop listening on the same port elsewhere, or from another hop, keeps its rule.
        control = {
            item.payload.server_ref for item in old.values() if isinstance(item.payload, ControlPlaneRuntimePayload)
        }
        node_apis = {
            (item.payload.server_ref, item.payload.api_port)
            for item in old.values()
            if isinstance(item.payload, NodeRuntimePayload)
        }
        return (
            payload.transport == "tcp"
            and (payload.server_ref, payload.port) in node_apis
            and len(payload.source_server_refs) == 1
            and payload.source_server_refs[0] in control
        )
    return False


def _workload_of(host: HostPayload, old: dict[str, CompiledResource]) -> str:
    runtime = old[host.node_ref].payload
    if not isinstance(runtime, NodeRuntimePayload):
        raise TopologyCompileError(f"Host {host.remark!r} is not served by a node.")
    return runtime.workload_ref


def _rewrite(dependencies: list[str], renamed: dict[str, str | None], owner: str) -> list[str]:
    rewritten = {renamed.get(dep, dep) for dep in dependencies}
    return sorted(dep for dep in rewritten if dep is not None and dep != owner)


def _exists(logical_id: str) -> list[ResourcePostcondition]:
    return [ResourcePostcondition(kind="exists", target_ref=logical_id)]


def _connected(logical_id: str) -> list[ResourcePostcondition]:
    return [*_exists(logical_id), ResourcePostcondition(kind="connected", target_ref=logical_id)]
