"""Unit tests for scripts/wait_for_pypi.py."""

from __future__ import annotations

import urllib.error
from email.message import Message
from typing import Any

import pytest

from scripts.wait_for_pypi import (
    PyPIWaitTimeoutError,
    available_wheels,
    main,
    pypi_release_url,
    wait_for_pypi,
)


class _FakeClock:
    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def _wheel(filename: str = "meridian_vpn-4.0.0-py3-none-any.whl", *, yanked: bool = False) -> dict[str, Any]:
    return {"filename": filename, "packagetype": "bdist_wheel", "yanked": yanked}


def _sdist(filename: str = "meridian_vpn-4.0.0.tar.gz", *, yanked: bool = False) -> dict[str, Any]:
    return {"filename": filename, "packagetype": "sdist", "yanked": yanked}


def test_pypi_release_url_and_wheel_filtering() -> None:
    assert pypi_release_url("4.0.0") == "https://pypi.org/pypi/meridian-vpn/4.0.0/json"
    assert available_wheels({"urls": [_sdist(), _wheel()]}) == ["meridian_vpn-4.0.0-py3-none-any.whl"]
    assert available_wheels({"urls": [_sdist()]}) == []
    assert available_wheels({"urls": [_wheel(yanked=True)]}) == []
    assert available_wheels({"info": {"yanked": True}, "urls": [_wheel(yanked=False)]}) == []


def test_retries_404_until_non_yanked_wheel_is_served() -> None:
    clock = _FakeClock()
    seen_urls: list[str] = []
    responses: list[tuple[int, Any] | Exception] = [
        (404, None),
        urllib.error.HTTPError(
            "https://pypi.org/pypi/meridian-vpn/4.0.0/json",
            404,
            "Not Found",
            Message(),
            None,
        ),
        (200, {"urls": [_sdist()]}),
        (200, {"urls": [_sdist(), _wheel()]}),
    ]

    def fetch(url: str) -> tuple[int, Any]:
        seen_urls.append(url)
        item = responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    wheel = wait_for_pypi(
        "4.0.0",
        timeout=60,
        interval=2,
        fetch=fetch,
        sleep=clock.sleep,
        monotonic=clock.monotonic,
    )

    assert wheel == "meridian_vpn-4.0.0-py3-none-any.whl"
    assert seen_urls == ["https://pypi.org/pypi/meridian-vpn/4.0.0/json"] * 4
    assert clock.sleeps == [2.0, 3.0, 4.5]


def test_refuses_yanked_only_release_until_timeout() -> None:
    clock = _FakeClock()

    def fetch(_url: str) -> tuple[int, Any]:
        return 200, {"urls": [_wheel(yanked=True), _sdist(yanked=True)]}

    with pytest.raises(PyPIWaitTimeoutError, match="all release files are yanked"):
        wait_for_pypi(
            "4.0.0",
            timeout=10,
            interval=4,
            fetch=fetch,
            sleep=clock.sleep,
            monotonic=clock.monotonic,
        )

    assert clock.sleeps == [4.0, 6.0]


def test_times_out_on_persistent_404_with_clear_diagnostic() -> None:
    clock = _FakeClock()

    with pytest.raises(PyPIWaitTimeoutError) as exc_info:
        wait_for_pypi(
            "4.0.0",
            timeout=5,
            interval=2,
            fetch=lambda _url: (404, None),
            sleep=clock.sleep,
            monotonic=clock.monotonic,
        )

    message = str(exc_info.value)
    assert "meridian-vpn==4.0.0" in message
    assert "https://pypi.org/pypi/meridian-vpn/4.0.0/json" in message
    assert "HTTP 404" in message
    assert clock.sleeps == [2.0, 3.0]


def test_main_returns_zero_on_success_and_nonzero_on_timeout(capsys: pytest.CaptureFixture[str]) -> None:
    clock = _FakeClock()
    code = main(
        ["4.0.0", "--timeout", "10", "--interval", "2"],
        fetch=lambda _url: (200, {"urls": [_wheel()]}),
        sleep=clock.sleep,
        monotonic=clock.monotonic,
    )
    assert code == 0
    assert "meridian-vpn==4.0.0" in capsys.readouterr().out

    err_clock = _FakeClock()
    fail_code = main(
        ["4.0.0", "--timeout", "0", "--interval", "1"],
        fetch=lambda _url: (503, None),
        sleep=err_clock.sleep,
        monotonic=err_clock.monotonic,
    )
    assert fail_code == 1
    assert "HTTP 503" in capsys.readouterr().err
