"""Integration-style tests for the client against simulated router payloads."""

import pytest

from verizon_router_client.errors import FiosParseError
from tests.conftest import FakeResponse


def test_get_status_single_fetch(client, routes, status_js):
    routes["/cgi/cgi_status.js"] = FakeResponse(text=status_js)
    status = client.get_status()
    assert status.uptime_seconds == 123456
    assert status.wan_ipv4 == "100.20.30.40"
    assert status.wan_ipv6 == "2600:dead:beef::1"
    assert status.wan_dns_servers == ["8.8.8.8", "8.8.4.4"]


def test_list_dns_entries_v4(client, routes, dns_js):
    routes["/cgi/cgi_dns_server.js"] = FakeResponse(text=dns_js)
    entries = client.list_dns_entries(4)
    assert [(e.name, e.ip) for e in entries] == [
        ("nas", "192.168.1.10"),
        ("printer", "192.168.1.11"),
    ]
    assert all(e.family == 4 for e in entries)


def test_list_dns_entries_v6(client, routes, dns_js):
    routes["/cgi/cgi_dns_server.js"] = FakeResponse(text=dns_js)
    entries = client.list_dns_entries(6)
    assert [(e.name, e.ip) for e in entries] == [("nas6", "fd00::10")]


def test_list_dns_entries_bad_family(client):
    with pytest.raises(ValueError):
        client.list_dns_entries(99)


def test_list_port_forwards(client, routes, portfwd_js):
    routes["/cgi/cgi_firewall_port_forward.js"] = FakeResponse(text=portfwd_js)
    rules = client.list_port_forwards()
    assert [(r.id, r.name, r.enabled) for r in rules] == [
        (5, "ssh", True),
        (6, "web", False),
    ]


def test_list_devices(client, routes, owl_js):
    routes["/cgi/cgi_owl.js"] = FakeResponse(text=owl_js)
    devices = client.list_devices()
    assert [(d.name, d.ip, d.active) for d in devices] == [
        ("laptop", "192.168.1.50", True),
        ("phone", "192.168.1.51", False),
    ]


def test_status_parse_error_on_empty(client, routes):
    routes["/cgi/cgi_status.js"] = FakeResponse(text="// login page, no cfg")
    with pytest.raises(FiosParseError):
        client.get_status()


def test_get_login_token_validates_length(client, routes):
    routes["/loginStatus.cgi"] = FakeResponse(json_data={"loginToken": "short"})
    from verizon_router_client.errors import FiosAuthError

    with pytest.raises(FiosAuthError):
        client.get_login_token()


def test_get_login_token_ok(client, routes):
    routes["/loginStatus.cgi"] = FakeResponse(json_data={"loginToken": "A" * 32})
    assert client.get_login_token() == "a" * 32
