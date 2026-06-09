"""Shared test fixtures.

Tests run fully offline: the router's responses are simulated with captured
JavaScript payload shapes. No network access or live device is required.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Allow `import verizon_router_client` without an editable install.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from verizon_router_client.cr1000a import VerizonRouterClient  # noqa: E402


class FakeResponse:
    """Minimal stand-in for requests.Response."""

    def __init__(self, text: str = "", json_data=None, status_code: int = 200):
        self.text = text
        self._json = json_data
        self.status_code = status_code

    def json(self):
        if self._json is None:
            raise ValueError("no json")
        return self._json

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests

            raise requests.HTTPError(f"HTTP {self.status_code}", response=self)
        return None


@pytest.fixture
def routes():
    """Mutable mapping of request path -> FakeResponse, shared with the client."""
    return {}


@pytest.fixture
def client(routes):
    """A VerizonRouterClient whose HTTP layer is replaced by the `routes` map."""
    c = VerizonRouterClient(base_url="https://192.168.1.1", verify_tls=False)

    # The client is a slots dataclass, so methods can't be patched on the
    # instance. Both `_get` and `fetch_known_devices` funnel through
    # `session.get`, so stubbing that one seam covers all reads.
    def fake_session_get(url: str, *args, **kwargs) -> FakeResponse:
        from urllib.parse import urlparse

        path = urlparse(url).path
        if path not in routes:
            raise AssertionError(f"unexpected GET {path}")
        return routes[path]

    c.session.get = fake_session_get  # type: ignore[assignment]
    return c


STATUS_JS = """
addROD("uptime", "123456");
addROD("get_wan4_ip", "100.20.30.40");
addROD("cgi_wan_ip6_addr", "2600:dead:beef::1");
addCfg("wan_ip4_dns", "enc_dns", "8.8.8.8 8.8.4.4");
"""

DNS_JS = """
addCfg("dns_name0", "enc_n0", "nas");
addCfg("dns_ip0", "enc_i0", "192.168.1.10");
addCfg("dns_name1", "enc_n1", "printer");
addCfg("dns_ip1", "enc_i1", "192.168.1.11");
addCfg("dns_name2", "enc_n2", "");
addCfg("dns_ip2", "enc_i2", "");
addCfg("dns_ipv6_name0", "enc_v6n0", "nas6");
addCfg("dns_ipv6_ip0", "enc_v6i0", "fd00::10");
"""

PORTFWD_JS = """
addROD("portforwardings", {"portforwardings": [
  {"id": 5, "name": "ssh", "privateIP": "192.168.1.20", "forward_port": "22", "enable": "1", "port_rule_id": 3},
  {"id": 6, "name": "web", "privateIP": "192.168.1.21", "forward_port": "443", "enable": "0", "port_rule_id": 4},
  null
]});
addROD("upnpportforwardings", null);
addROD("readonly_portforwardings", null);
addROD("portrules", {"portrules": [
  {"id": 3, "ports": [{"dest_port": "22"}]},
  {"id": 4, "ports": [{"dest_port": "8443"}]}
]});
"""

OWL_JS = """
some_preamble_function();
addROD("known_device_list", {"known_devices": [
  {"name": "laptop", "mac": "AA:BB:CC:DD:EE:FF", "ip": "192.168.1.50", "active": true},
  {"hostname": "phone", "mac_address": "11:22:33:44:55:66", "ipaddr": "192.168.1.51", "active": false}
]});
trailing();
"""


@pytest.fixture
def status_js():
    return STATUS_JS


@pytest.fixture
def dns_js():
    return DNS_JS


@pytest.fixture
def portfwd_js():
    return PORTFWD_JS


@pytest.fixture
def owl_js():
    return OWL_JS
