"""Tests for the discovery features (`probe_page`, `fios discover` / `raw`)."""

import json

from verizon_router_client import cli
from tests.conftest import FakeResponse


def test_probe_page_reports_config_keys(client, routes, dns_js):
    routes["/cgi/cgi_dns_server.js"] = FakeResponse(text=dns_js)
    res = client.probe_page("/cgi/cgi_dns_server.js")
    assert res["ok"] is True
    assert res["is_config"] is True
    assert "dns_name0" in res["cfg_keys"]


def test_probe_page_reports_rod_keys(client, routes, portfwd_js):
    routes["/cgi/cgi_firewall_port_forward.js"] = FakeResponse(text=portfwd_js)
    res = client.probe_page("/cgi/cgi_firewall_port_forward.js")
    assert "portforwardings" in res["rod_keys"]


def test_probe_page_handles_404(client, routes):
    routes["/cgi/cgi_wifi.js"] = FakeResponse(status_code=404)
    res = client.probe_page("/cgi/cgi_wifi.js")
    assert res["ok"] is False
    assert res["status"] == 404


def test_probe_page_detects_login_redirect(client, routes):
    routes["/cgi/cgi_lan.js"] = FakeResponse(text="window.loginToken = '...';")
    res = client.probe_page("/cgi/cgi_lan.js")
    assert res["ok"] is True
    assert res["looks_like_login"] is True
    assert res["is_config"] is False


def test_extract_page_refs_normalizes_paths():
    from verizon_router_client.cr1000a import VerizonRouterClient as C

    text = 'load("cgi_lan.js"); post("reboot.cgi"); src=/cgi/cgi_dhcp.js'
    refs = C.extract_page_refs(text)
    assert "/cgi/cgi_lan.js" in refs
    assert "/cgi/cgi_dhcp.js" in refs
    assert "/reboot.cgi" in refs


def test_probe_page_includes_refs(client, routes):
    routes["/index.html"] = FakeResponse(text='x = "cgi_wireless.js";')
    res = client.probe_page("/index.html")
    assert "/cgi/cgi_wireless.js" in res["refs"]


def _run(monkeypatch, client, argv):
    monkeypatch.setattr(cli, "_resolve", lambda args: {})
    monkeypatch.setattr(cli, "_make_client", lambda settings: client)
    return cli.main(argv)


def test_discover_json(monkeypatch, capsys, client, routes, dns_js):
    routes["/cgi/cgi_dns_server.js"] = FakeResponse(text=dns_js)
    routes["/cgi/cgi_wifi.js"] = FakeResponse(status_code=404)
    rc = _run(
        monkeypatch,
        client,
        ["--json", "discover", "/cgi/cgi_dns_server.js", "/cgi/cgi_wifi.js"],
    )
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    by_path = {d["path"]: d for d in data}
    assert by_path["/cgi/cgi_dns_server.js"]["is_config"] is True
    assert by_path["/cgi/cgi_wifi.js"]["ok"] is False


def test_raw_prints_body(monkeypatch, capsys, client, routes):
    routes["/cgi/cgi_lan.js"] = FakeResponse(text="addCfg(\"x\",\"e\",\"v\");")
    rc = _run(monkeypatch, client, ["raw", "/cgi/cgi_lan.js"])
    assert rc == 0
    assert "addCfg" in capsys.readouterr().out


def test_discover_crawl_follows_refs(monkeypatch, capsys, client, routes, dns_js):
    # Seed page references a page not in any candidate list; crawl should find it.
    routes["/cgi/cgi_seed.js"] = FakeResponse(text='go("cgi_secret_dhcp.js");')
    routes["/cgi/cgi_secret_dhcp.js"] = FakeResponse(text=dns_js)
    # The built-in HTML crawl seeds aren't served by the fake router.
    for seed in cli.CRAWL_SEEDS:
        routes[seed] = FakeResponse(status_code=404)
    rc = _run(
        monkeypatch, client, ["--json", "discover", "--crawl", "/cgi/cgi_seed.js"]
    )
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    paths = {d["path"] for d in data}
    assert "/cgi/cgi_secret_dhcp.js" in paths


def test_discover_dump_writes_files(monkeypatch, tmp_path, client, routes, dns_js):
    routes["/cgi/cgi_dns_server.js"] = FakeResponse(text=dns_js)
    rc = _run(
        monkeypatch,
        client,
        ["discover", "--dump", str(tmp_path), "/cgi/cgi_dns_server.js"],
    )
    assert rc == 0
    assert (tmp_path / "cgi_cgi_dns_server.js").is_file()
    summary = json.loads((tmp_path / "_summary.json").read_text())
    assert summary[0]["path"] == "/cgi/cgi_dns_server.js"
