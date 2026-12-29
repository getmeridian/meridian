"""The shared names of Meridian's supported public connection protocols."""

from typing import Literal

ProtocolKind = Literal["reality", "xhttp", "wss", "hysteria2"]
TlsFingerprint = Literal["chrome", "firefox", "safari", "ios", "android", "edge", "random", "randomized"]
PROTOCOL_KINDS: tuple[ProtocolKind, ...] = ("reality", "xhttp", "wss", "hysteria2")
