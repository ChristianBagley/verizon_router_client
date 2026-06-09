"""Tests for the typed return models."""

from verizon_router_client.models import Device, DnsEntry, PortForwardRule


def test_dns_entry_as_dict():
    e = DnsEntry(idx=0, name="nas", ip="192.168.1.10", family=4)
    assert e.as_dict() == {
        "idx": 0,
        "name": "nas",
        "ip": "192.168.1.10",
        "family": 4,
    }


def test_port_forward_rule_from_raw_projects_and_keeps_raw():
    raw = {
        "id": 5,
        "name": "ssh",
        "privateIP": "192.168.1.20",
        "forward_port": "22",
        "enable": "1",
        "extra": "kept",
    }
    r = PortForwardRule.from_raw(raw)
    assert r.id == 5
    assert r.name == "ssh"
    assert r.private_ip == "192.168.1.20"
    assert r.forward_port == "22"
    assert r.enabled is True
    assert r.raw["extra"] == "kept"


def test_port_forward_rule_disabled():
    r = PortForwardRule.from_raw({"name": "web", "enable": "0"})
    assert r.enabled is False
    assert r.id is None


def test_device_from_raw_handles_field_aliases():
    d = Device.from_raw(
        {"hostname": "phone", "mac_address": "11:22", "ipaddr": "192.168.1.51", "active": "0"}
    )
    assert d.name == "phone"
    assert d.mac == "11:22"
    assert d.ip == "192.168.1.51"
    assert d.active is False


def test_device_from_raw_active_bool_passthrough():
    d = Device.from_raw({"name": "laptop", "mac": "AA", "ip": "1.2.3.4", "active": True})
    assert d.active is True
