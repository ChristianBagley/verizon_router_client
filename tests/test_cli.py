"""Tests for the `fios` CLI.

Output-formatting and command dispatch are exercised by injecting the stubbed
`client` fixture, so no login or network occurs.
"""

import json

import pytest

from verizon_router_client import cli
from tests.conftest import FakeResponse


def run(monkeypatch, client, argv):
    """Invoke cli.main with auth/config bypassed and the fake client injected."""
    monkeypatch.setattr(cli, "_resolve", lambda args: {})
    monkeypatch.setattr(cli, "_make_client", lambda settings: client)
    return cli.main(argv)


def test_status_text(monkeypatch, capsys, client, routes, status_js):
    routes["/cgi/cgi_status.js"] = FakeResponse(text=status_js)
    assert run(monkeypatch, client, ["status"]) == 0
    out = capsys.readouterr().out
    assert "WAN IPv4" in out and "100.20.30.40" in out
    assert "1d 10h 17m" in out  # 123456s formatted


def test_status_json(monkeypatch, capsys, client, routes, status_js):
    routes["/cgi/cgi_status.js"] = FakeResponse(text=status_js)
    assert run(monkeypatch, client, ["--json", "status"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["wan_ipv4"] == "100.20.30.40"
    assert data["wan_dns_servers"] == ["8.8.8.8", "8.8.4.4"]


def test_dns_list_json(monkeypatch, capsys, client, routes, dns_js):
    routes["/cgi/cgi_dns_server.js"] = FakeResponse(text=dns_js)
    assert run(monkeypatch, client, ["--json", "dns", "list"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert {d["name"] for d in data} == {"nas", "printer"}


def test_pf_list_text(monkeypatch, capsys, client, routes, portfwd_js):
    routes["/cgi/cgi_firewall_port_forward.js"] = FakeResponse(text=portfwd_js)
    assert run(monkeypatch, client, ["pf", "list"]) == 0
    out = capsys.readouterr().out
    assert "ssh" in out and "off" in out  # rule 6 is disabled


def test_devices_text(monkeypatch, capsys, client, routes, owl_js):
    routes["/cgi/cgi_owl.js"] = FakeResponse(text=owl_js)
    assert run(monkeypatch, client, ["devices"]) == 0
    out = capsys.readouterr().out
    assert "laptop" in out and "192.168.1.50" in out


def test_error_path_returns_1(monkeypatch, capsys, client, routes):
    routes["/cgi/cgi_status.js"] = FakeResponse(text="login page")
    rc = run(monkeypatch, client, ["status"])
    assert rc == 1
    assert "fios:" in capsys.readouterr().err


def test_missing_subcommand_errors():
    with pytest.raises(SystemExit):
        cli.build_parser().parse_args([])


def test_fmt_uptime():
    assert cli._fmt_uptime(None) == "unknown"
    assert cli._fmt_uptime(90) == "1m"
    assert cli._fmt_uptime(3661) == "1h 1m"
    assert cli._fmt_uptime(123456) == "1d 10h 17m"
