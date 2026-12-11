"""Active-probing checks for Telegram WEB proxy (`telemt` WEB mode) nginx vhosts."""

from __future__ import annotations

import time

from meridian.core.verification import VerificationCheck, VerificationFinding
from meridian.diagnostics.evidence import finding, finish_check
from meridian.diagnostics.network import https_get

_LEAK_MARKERS = (b"telemt", b"tproxy", b"telegramwebproxy", b"webproxy")


def _has_product_leak(headers: dict[str, str], body: bytes) -> bool:
    blob = (
        " ".join(f"{key}:{value}" for key, value in headers.items()).lower().encode("utf-8", errors="ignore")
        + b"\n"
        + body.lower()
    )
    return any(marker in blob for marker in _LEAK_MARKERS)


def check_web_proxy_base_path(
    ip: str,
    domain: str,
    base_path: str,
    *,
    server_name: str = "",
    port: int = 443,
    timeout: float = 5,
) -> VerificationCheck:
    """Confirm unauthenticated WEB proxy paths match the root 404 without redirects or leaks."""
    started = time.monotonic()
    sni = server_name or domain
    prefix = base_path.strip("/")
    root_status, root_headers, root_body = https_get(
        ip,
        "/",
        timeout=timeout,
        server_name=sni,
        host_header=domain,
        port=port,
    )
    if root_status == 0:
        return finish_check(
            "web_proxy_decoy",
            "WEB proxy decoy parity",
            [finding("WEB_PROXY_PROBE_UNAVAILABLE", "skipped", f"HTTPS for {domain} did not complete")],
            started,
        )

    findings: list[VerificationFinding] = []
    if _has_product_leak(root_headers, root_body):
        findings.append(
            finding(
                "WEB_PROXY_ROOT_LEAK",
                "failed",
                f"Root response on {domain} leaked WEB proxy markers",
                "Ensure `/` returns stock nginx 404 with server_tokens off.",
            )
        )

    probes = (
        (f"/{prefix}", "no-slash base path"),
        (f"/{prefix}/", "unauthenticated base path"),
        (f"/{prefix}/api/v1/session", "unauthenticated carrier endpoint"),
    )
    for path, label in probes:
        status, headers, body = https_get(
            ip,
            path,
            timeout=timeout,
            server_name=sni,
            host_header=domain,
            port=port,
        )
        if status == 0:
            findings.append(finding("WEB_PROXY_PATH_UNAVAILABLE", "skipped", f"Probe for {label} did not complete"))
        elif status in (301, 302, 307, 308):
            findings.append(
                finding(
                    "WEB_PROXY_REDIRECT_LEAK",
                    "failed",
                    f"The {label} returned redirect {status} instead of matching root {root_status}",
                    "Keep an exact `location = /<base_path> { return 404; }` rule in nginx.",
                )
            )
        elif status != root_status or _has_product_leak(headers, body):
            findings.append(
                finding(
                    "WEB_PROXY_DECOY_DIFFERENTIAL",
                    "failed",
                    f"The {label} returned {status} (root returned {root_status}) or leaked proxy headers",
                    "Check `netweb.service` and its loopback 404 decoy upstream.",
                )
            )
        else:
            findings.append(
                finding(
                    "WEB_PROXY_DECOY_MATCH",
                    "passed",
                    f"The {label} matched root status {root_status} cleanly",
                )
            )
    return finish_check("web_proxy_decoy", "WEB proxy decoy parity", findings, started)
