"""Python client for Verizon Fios routers (CR1000A web UI endpoints)."""

from __future__ import annotations

from .cr1000a import VerizonRouterClient
from .errors import (
    FiosAuthError,
    FiosError,
    FiosParseError,
    FiosResponseError,
)
from .models import Device, DnsEntry, PortForwardRule, RouterStatus

__all__ = [
    "VerizonRouterClient",
    "FiosError",
    "FiosAuthError",
    "FiosParseError",
    "FiosResponseError",
    "DnsEntry",
    "RouterStatus",
    "PortForwardRule",
    "Device",
]
