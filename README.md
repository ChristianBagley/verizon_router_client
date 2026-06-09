# verizon-router-client

Python library **and `fios` CLI** for Verizon Fios routers (focused on the
CR1000A web UI endpoints) — because the stock web UI is slow and cumbersome.

## Features

- Login/token helpers for the web UI (reimplements the obfuscated JS auth).
- Fetch status details (uptime, WAN IPs, DNS servers).
- Read/write local DNS entries.
- Read/add/remove port forwarding rules.
- List known devices.
- A `fios` command-line tool over all of the above, with `--json` output.

## CLI quickstart

```bash
pip install -e .

# Configure once via env vars (or flags, or a config file — see below)
export FIOS_PASSWORD='your-router-password'

fios status
fios dns list
fios dns add nas 192.168.1.10
fios dns rm nas
fios pf list
fios pf add --name ssh --ip 192.168.1.20 --port 22
fios pf rm 5
fios devices

# Map what your router actually exposes (for adding new features)
fios discover
fios discover --crawl --dump ./router-dump   # auto-find + save pages for parser work

# Anything is scriptable with --json
fios --json status | jq .wan_ipv4
```

### Configuration

Settings resolve with the precedence **flags > environment > config file > defaults**:

| Setting    | Flag             | Env var             | Default               |
|------------|------------------|---------------------|-----------------------|
| Base URL   | `--url`          | `FIOS_URL`          | `https://192.168.1.1` |
| Username   | `--username`     | `FIOS_USERNAME`     | `admin`               |
| Password   | `--password`     | `FIOS_PASSWORD`     | _(prompts)_           |
| TLS host   | `--tls-hostname` | `FIOS_TLS_HOSTNAME` | `mynetworksettings.com` |
| CA bundle  | `--ca-cert`      | `FIOS_CA_CERT`      | _(bundled Fios CA)_   |

Optionally, an INI config file at `~/.config/fios/config.ini` (or `$FIOS_CONFIG`):

```ini
[router]
url = https://192.168.1.1
username = admin
password = your-router-password
```

## Install

Local editable install:

```bash
pip install -e .
```

Or with uv:

```bash
uv pip install -e .
```

## Quickstart

```python
from verizon_router_client.cr1000a import VerizonRouterClient

client = VerizonRouterClient(
    base_url="https://192.168.1.1",
    # The router uses a hostname-bound TLS cert; this adapter handles it.
    tls_hostname="mynetworksettings.com",
)

client.login("admin", "your-password")

print(client.get_uptime_seconds())
print(client.get_wan_ipv4())
print(client.get_wan_ipv6())
```

## DNS entries

```python
from verizon_router_client.cr1000a import VerizonRouterClient

client = VerizonRouterClient(
    base_url="https://192.168.1.1",
    # The router uses a hostname-bound TLS cert; this adapter handles it.
    tls_hostname="mynetworksettings.com",
)
client.login("admin", "your-password")

print(client.get_dns_entries_v4())
slot = client.add_dns_ipv4("nas", "192.168.1.10")
client.clear_dns_ipv4_slot(slot)
```

## Port forwarding

```python
from verizon_router_client.cr1000a import VerizonRouterClient

client = VerizonRouterClient(
    base_url="https://192.168.1.1",
    # The router uses a hostname-bound TLS cert; this adapter handles it.
    tls_hostname="mynetworksettings.com",
)
client.login("admin", "your-password")

rule_id = client.add_port_forward(
    name="ssh",
    private_ip="192.168.1.20",
    forward_port=22,
    dest_port=22,
)

client.remove_port_forward(rule_id=rule_id)
```

## Known devices

```python
from verizon_router_client.cr1000a import VerizonRouterClient

client = VerizonRouterClient(
    base_url="https://192.168.1.1",
    # The router uses a hostname-bound TLS cert; this adapter handles it.
    tls_hostname="mynetworksettings.com",
)
devices = client.fetch_known_devices()
```

If you are not already logged in, pass a `sysauth` cookie value:

```python
from verizon_router_client.cr1000a import VerizonRouterClient

client = VerizonRouterClient(
    base_url="https://192.168.1.1",
    # The router uses a hostname-bound TLS cert; this adapter handles it.
    tls_hostname="mynetworksettings.com",
)
devices = client.fetch_known_devices(sysauth_cookie_value="...")
```

## TLS notes

By default the client uses the bundled Verizon Fios root CA (`cert/Verizon Fios Root CA.pem`)
and sets the TLS SNI/Host header to `mynetworksettings.com` when the base URL is an IP.
If your router uses different TLS settings, override `verify_tls` or `tls_hostname`.

## Extending it

See [CAPABILITIES.md](CAPABILITIES.md) for a map of the router endpoints the
client already uses, the two general-purpose write channels, and a prioritized
list of candidate features (Wi-Fi, DHCP, reboot, ...) with notes on how to
discover and wire them.

## Development

- Python: 3.9+
- Runtime dependency: `requests`

Install dev dependencies and run the test suite:

```bash
uv pip install -e ".[dev]"
pytest
```

## Disclaimer

This project is not affiliated with Verizon. Use at your own risk.
