"""Wait until PyPI serves a non-yanked wheel for a newly published release.

Usage:
    python3 scripts/wait_for_pypi.py <version> [--timeout 300] [--interval 5]

Polls https://pypi.org/pypi/meridian-vpn/<version>/json with capped backoff
until HTTP 200 returns at least one non-yanked wheel in ``urls`` (exit 0), or
times out with a clear diagnostic on stderr (exit 1).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from typing import Any

PACKAGE = "meridian-vpn"
DEFAULT_TIMEOUT = 300.0
DEFAULT_INTERVAL = 5.0
MAX_INTERVAL = 30.0
REQUEST_TIMEOUT = 15.0

FetchFn = Callable[[str], tuple[int, Any]]
SleepFn = Callable[[float], None]
ClockFn = Callable[[], float]


class PyPIWaitTimeoutError(RuntimeError):
    """PyPI did not serve a non-yanked wheel before the timeout elapsed."""


def pypi_release_url(version: str, package: str = PACKAGE) -> str:
    """Return the PyPI JSON API URL for a specific package release."""
    pkg = urllib.parse.quote(package.strip(), safe="")
    ver = urllib.parse.quote(version.strip(), safe="")
    return f"https://pypi.org/pypi/{pkg}/{ver}/json"


def available_wheels(payload: Any) -> list[str]:
    """Return filenames of non-yanked wheels in a PyPI release JSON payload."""
    if not isinstance(payload, dict):
        return []
    info = payload.get("info")
    if isinstance(info, dict) and info.get("yanked") is True:
        return []
    urls = payload.get("urls")
    if not isinstance(urls, list):
        return []
    found: list[str] = []
    for item in urls:
        if not isinstance(item, dict) or item.get("yanked") is True:
            continue
        packagetype = item.get("packagetype")
        filename = item.get("filename")
        if packagetype is not None:
            if packagetype != "bdist_wheel":
                continue
        elif isinstance(filename, str) and not filename.endswith(".whl"):
            continue
        found.append(filename if isinstance(filename, str) and filename else "wheel")
    return found


def _describe_unavailable_payload(payload: Any) -> str:
    if not isinstance(payload, dict):
        return "HTTP 200 with non-object JSON payload"
    info = payload.get("info")
    if isinstance(info, dict) and info.get("yanked") is True:
        return "HTTP 200 but release is marked yanked"
    urls = payload.get("urls")
    if not isinstance(urls, list) or not urls:
        return "HTTP 200 with empty urls list"
    entries = [item for item in urls if isinstance(item, dict)]
    if entries and all(item.get("yanked") is True for item in entries):
        return "HTTP 200 but all release files are yanked"
    return "HTTP 200 but no non-yanked wheel in urls"


def fetch_json(url: str, *, request_timeout: float = REQUEST_TIMEOUT) -> tuple[int, Any]:
    """Fetch JSON from PyPI, returning ``(status_code, payload_or_none)``."""
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "meridian-release-wait-for-pypi",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=request_timeout) as response:
            status = int(getattr(response, "status", 200))
            raw = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        return int(exc.code), None
    if status != 200:
        return status, None
    return status, json.loads(raw)


def wait_for_pypi(
    version: str,
    *,
    package: str = PACKAGE,
    timeout: float = DEFAULT_TIMEOUT,
    interval: float = DEFAULT_INTERVAL,
    max_interval: float = MAX_INTERVAL,
    fetch: FetchFn = fetch_json,
    sleep: SleepFn = time.sleep,
    monotonic: ClockFn = time.monotonic,
) -> str:
    """Poll PyPI with capped backoff until a non-yanked wheel is served."""
    clean_version = version.strip()
    if not clean_version:
        raise ValueError("version must not be empty")
    if timeout < 0:
        raise ValueError("timeout must be >= 0")
    if interval <= 0:
        raise ValueError("interval must be > 0")

    url = pypi_release_url(clean_version, package)
    started = monotonic()
    deadline = started + timeout
    delay = interval
    attempts = 0
    last_reason = "no response received"

    while True:
        attempts += 1
        try:
            status, payload = fetch(url)
        except urllib.error.HTTPError as exc:
            last_reason = (
                "HTTP 404 (release not yet visible on PyPI)" if int(exc.code) == 404 else f"HTTP {int(exc.code)}"
            )
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
            last_reason = f"{type(exc).__name__}: {exc}"
        else:
            if status == 200:
                wheels = available_wheels(payload)
                if wheels:
                    return wheels[0]
                last_reason = _describe_unavailable_payload(payload)
            elif status == 404:
                last_reason = "HTTP 404 (release not yet visible on PyPI)"
            else:
                last_reason = f"HTTP {status}"

        now = monotonic()
        remaining = deadline - now
        if remaining <= 0:
            elapsed = max(0.0, now - started)
            raise PyPIWaitTimeoutError(
                f"Timed out after {elapsed:.1f}s ({attempts} attempts) waiting for "
                f"{package}=={clean_version} at {url}: {last_reason}."
            )
        sleep(min(delay, remaining))
        delay = min(delay * 1.5, max(max_interval, interval))


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Wait until PyPI serves a non-yanked wheel for a published release.",
    )
    parser.add_argument("version", help="Exact package version to wait for (for example, 4.0.0)")
    parser.add_argument("--package", default=PACKAGE, help=f"PyPI package name (default: {PACKAGE})")
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help=f"Maximum wait time in seconds (default: {DEFAULT_TIMEOUT:g})",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=DEFAULT_INTERVAL,
        help=f"Initial polling interval in seconds (default: {DEFAULT_INTERVAL:g})",
    )
    return parser.parse_args(argv)


def main(
    argv: list[str] | None = None,
    *,
    fetch: FetchFn = fetch_json,
    sleep: SleepFn = time.sleep,
    monotonic: ClockFn = time.monotonic,
) -> int:
    args = parse_args(argv)
    try:
        wheel = wait_for_pypi(
            args.version,
            package=args.package,
            timeout=args.timeout,
            interval=args.interval,
            fetch=fetch,
            sleep=sleep,
            monotonic=monotonic,
        )
    except (PyPIWaitTimeoutError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(f"PyPI serves {args.package}=={args.version.strip()} ({wheel})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
