"""One subscription publication view; authorization is evaluated before these choices."""

from __future__ import annotations

from collections.abc import Sequence

from meridian.compiler.names import fingerprint_label
from meridian.control.models import ENDPOINT_REMARK_MAX_LENGTH, ClientEndpoint
from meridian.core.connection_choices import ConnectionChoices


def published_endpoint_pairs(
    endpoints: Sequence[ClientEndpoint], choices: ConnectionChoices, profiles: Sequence[str]
) -> list[tuple[ClientEndpoint, ClientEndpoint]]:
    """Pair stored endpoints with published variants, without changing credentials or authentication.

    A chosen fingerprint replaces the primary on every supported TLS path. Existing copies
    must not leak other fingerprints or enter Automatic; Hysteria2 keeps its original entry.
    Keeping stored identities lets previews mark omitted entries and avoids mismatched lists.
    """
    if not choices:
        return [(endpoint, endpoint) for endpoint in endpoints]
    resolved = choices.resolve(profiles)
    result = []
    for endpoint in endpoints:
        if endpoint.protocol not in resolved.protocols:
            continue
        if endpoint.protocol == "hysteria2":
            result.append((endpoint, endpoint))
            continue
        if resolved.conflicting_fingerprints:
            continue
        fingerprint = resolved.fingerprint
        if fingerprint is None:
            result.append((endpoint, endpoint))
            continue
        if endpoint.fingerprint_copy:
            continue
        remark = endpoint.remark
        if endpoint.protocol in ("reality", "xhttp"):
            # Compiler-generated labels finish in the fingerprint before any relay suffix.
            title, separator, via = remark.partition(" via ")
            old_label = fingerprint_label(endpoint.fingerprint)
            new_label = fingerprint_label(fingerprint)
            if old_label and title.endswith(" · " + old_label):
                title = title[: -len(old_label)] + new_label
            else:
                title += " · " + new_label
            remark = (title + separator + via)[:ENDPOINT_REMARK_MAX_LENGTH]
        result.append((endpoint, endpoint.model_copy(update={"fingerprint": fingerprint, "remark": remark})))
    return result
