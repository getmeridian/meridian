"""Bounded integer options shared by HTTP query adapters and human CLI flags."""

from __future__ import annotations


def bounded_integer(value: str, name: str, lower: int, upper: int) -> int:
    """Parse one decimal integer, including Persian digits, with a plain field-specific error."""
    if not value.isdecimal() or len(value) > 16 or not lower <= int(value) <= upper:
        raise ValueError(f"{name} must be one integer between {lower} and {upper}.")
    return int(value)


def optional_ssh_port(value: str | int | None) -> int:
    """Parse an optional CLI ``--ssh-port`` value; omitted returns 0 (saved port, else 22)."""
    if value is None:
        return 0
    if not isinstance(value, bool) and isinstance(value, int):
        if value == 0:
            return 0
        if not 1 <= value <= 65535:
            raise ValueError("--ssh-port must be one integer between 1 and 65535.")
        return value
    if not isinstance(value, str):
        raise ValueError("--ssh-port must be one integer between 1 and 65535.")
    return bounded_integer(value, "--ssh-port", 1, 65535)
