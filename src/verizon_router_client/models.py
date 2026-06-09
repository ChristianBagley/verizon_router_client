"""Typed return models for the Verizon Fios router client.

These dataclasses give callers (and the ``fios`` CLI) a stable, documented
shape to work against instead of loosely-typed dicts. Where the underlying
router payload is large or firmware-dependent, the model keeps the original
mapping available as ``raw`` so nothing is lost.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class DnsEntry:
    """A single local DNS host override.

    ``family`` is 4 or 6 to distinguish the IPv4 and IPv6 tables, and ``idx``
    is the slot index on the router (needed to clear the entry).
    """

    idx: int
    name: str
    ip: str
    family: int = 4

    def as_dict(self) -> dict[str, Any]:
        return {"idx": self.idx, "name": self.name, "ip": self.ip, "family": self.family}


@dataclass(frozen=True, slots=True)
class RouterStatus:
    """A snapshot of WAN/uptime status, built from a single status fetch."""

    uptime_seconds: int | None = None
    wan_ipv4: str | None = None
    wan_ipv6: str | None = None
    wan_dns_servers: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "uptime_seconds": self.uptime_seconds,
            "wan_ipv4": self.wan_ipv4,
            "wan_ipv6": self.wan_ipv6,
            "wan_dns_servers": list(self.wan_dns_servers),
        }


@dataclass(frozen=True, slots=True)
class PortForwardRule:
    """A port-forwarding rule.

    Only the fields reliably present across firmwares are projected; the full
    router record is retained in ``raw`` for everything else.
    """

    id: int | None
    name: str
    private_ip: str
    forward_port: str
    enabled: bool = True
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_raw(cls, entry: dict[str, Any]) -> "PortForwardRule":
        rid = entry.get("id")
        enable = entry.get("enable")
        enabled = str(enable) in ("1", "true", "True") if enable is not None else True
        return cls(
            id=rid if isinstance(rid, int) else None,
            name=str(entry.get("name", "")),
            private_ip=str(entry.get("privateIP", "")),
            forward_port=str(entry.get("forward_port", "")),
            enabled=enabled,
            raw=entry,
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "private_ip": self.private_ip,
            "forward_port": self.forward_port,
            "enabled": self.enabled,
        }


@dataclass(frozen=True, slots=True)
class Device:
    """A known/attached device as reported by the router.

    Field names on the router vary, so common aliases are checked. The full
    record is kept in ``raw``.
    """

    name: str
    mac: str
    ip: str
    active: bool | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_raw(cls, entry: dict[str, Any]) -> "Device":
        def first(*keys: str) -> str:
            for k in keys:
                v = entry.get(k)
                if isinstance(v, str) and v:
                    return v
            return ""

        active = entry.get("active")
        if not isinstance(active, bool):
            active = None if active is None else str(active) in ("1", "true", "True")

        return cls(
            name=first("name", "hostname", "host_name", "friendly_name"),
            mac=first("mac", "mac_address", "macAddr"),
            ip=first("ip", "ipaddr", "ip_address", "ipv4"),
            active=active,
            raw=entry,
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "mac": self.mac,
            "ip": self.ip,
            "active": self.active,
        }
