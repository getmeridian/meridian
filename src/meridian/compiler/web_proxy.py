"""Compile an exit's optional Telegram WEB proxy (`telemt` WEB mode) resources."""

from __future__ import annotations

from meridian.compiler.allocations import PortAllocator
from meridian.compiler.builder import PlanBuilder
from meridian.compiler.certificates import ensure_certificate
from meridian.compiler.errors import TopologyCompileError
from meridian.compiler.firewalls import add_firewall, stable_token
from meridian.compiler.models import (
    NginxArtifactPayload,
    NginxRouteSpec,
    ResourcePostcondition,
    WebProxyRuntimePayload,
)
from meridian.core.topology import ExitIntent

WEB_PROXY_PORT_BASE = 19000
WEB_PROXY_DECOY_PORT_BASE = 19500
WEB_PROXY_API_PORT_BASE = 20000


def web_proxy_runtime_id(exit_id: str) -> str:
    return f"webproxy:{exit_id}"


def compile_exit_web_proxy(
    *,
    builder: PlanBuilder,
    ports: PortAllocator,
    exit_: ExitIntent,
    runtime_id: str,
    stream_routes: dict[tuple[str, int], list[NginxRouteSpec]],
    stream_dependencies: dict[tuple[str, int], set[str]],
    stream_targets: dict[tuple[str, int, str], tuple[str, int]],
) -> None:
    """Emit certificate, binary runtime, nginx TLS/decoy server, and port-443 SNI route for one exit."""
    web_proxy = exit_.telegram_web_proxy
    if web_proxy is None:
        return

    hostname = web_proxy.hostname
    listen_port = ports.auxiliary_tcp(
        exit_.server_ref,
        f"webproxy:{exit_.id}:backend",
        base=WEB_PROXY_PORT_BASE,
        size=500,
    )
    decoy_port = ports.auxiliary_tcp(
        exit_.server_ref,
        f"webproxy:{exit_.id}:decoy",
        base=WEB_PROXY_DECOY_PORT_BASE,
        size=500,
    )
    api_port = ports.auxiliary_tcp(
        exit_.server_ref,
        f"webproxy:{exit_.id}:api",
        base=WEB_PROXY_API_PORT_BASE,
        size=500,
    )
    tls_port = ports.auxiliary_tcp(
        exit_.server_ref,
        f"tls:{exit_.id}:{hostname}:443",
        base=18000,
        size=1000,
    )

    binary_id = web_proxy_runtime_id(exit_.id)
    builder.add(
        binary_id,
        WebProxyRuntimePayload(
            exit_ref=exit_.id,
            server_ref=exit_.server_ref,
            hostname=hostname,
            base_path=web_proxy.base_path,
            listen_port=listen_port,
            decoy_port=decoy_port,
            api_port=api_port,
            carrier=web_proxy.carrier,
            padding_mode=web_proxy.padding_mode,
        ),
        postconditions=[ResourcePostcondition(kind="exists", target_ref=binary_id)],
    )

    certificate_id = ensure_certificate(
        builder,
        exit_id=exit_.id,
        server_ref=exit_.server_ref,
        hostname=hostname,
        runtime_id=runtime_id,
    )
    http_id = f"nginx:{exit_.id}:{stable_token(hostname)}:webproxy"
    builder.add(
        http_id,
        NginxArtifactPayload(
            server_ref=exit_.server_ref,
            listener_port=tls_port,
            layer="http",
            tls_hostname=hostname,
            decoy_port=decoy_port,
            routes=[
                NginxRouteSpec(
                    match="host_path",
                    server_names=[hostname],
                    path=web_proxy.base_path,
                    backend_server_ref=exit_.server_ref,
                    backend_port=listen_port,
                    kind="webproxy",
                )
            ],
        ),
        dependencies=[certificate_id, binary_id],
        postconditions=[
            ResourcePostcondition(kind="exists", target_ref=http_id),
            ResourcePostcondition(kind="listening", target_ref=http_id, detail=str(tls_port)),
        ],
    )

    stream_key = (exit_.server_ref, 443)
    target = (exit_.server_ref, tls_port)
    key = (exit_.server_ref, 443, hostname)
    existing = stream_targets.get(key)
    if existing is not None and existing != target:
        raise TopologyCompileError(f"{exit_.server_ref}:443 cannot route SNI {hostname!r} to multiple workloads.")
    stream_targets[key] = target
    stream_routes[stream_key].append(
        NginxRouteSpec(
            match="sni",
            server_names=[hostname],
            backend_server_ref=exit_.server_ref,
            backend_port=tls_port,
        )
    )
    stream_dependencies[stream_key].add(http_id)
    add_firewall(builder, exit_.server_ref, "tcp", 443)
