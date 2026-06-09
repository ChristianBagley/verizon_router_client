# Router capabilities & API map

This document maps what the client talks to today and where it can grow. It is
derived from reading the client code, **not** from probing a live router, so the
"confirmed" section is reliable while the "candidate" section lists hypotheses
to verify against an actual CR1000A (or its UI's JavaScript bundle).

The router is the Verizon **CR1000A**, served over HTTPS at `https://192.168.1.1`
with a certificate bound to `mynetworksettings.com` (handled by the client's
`HostHeaderSSLAdapter` + bundled root CA).

## Authentication

The web UI uses an obfuscated challenge/response that this client reimplements
in `cr1000a.py`:

1. `GET /loginStatus.cgi` → JSON containing `loginToken` (32 hex chars) and,
   after login, a non-empty `token` used for writes.
2. Hash helpers:
   - `ArcMD5(s)` = `sha512_hex(md5_hex(js_8bit_bytes(s)))` — note the JS quirk
     that each character is masked with `& 0xFF` before hashing.
   - `luci_username` = `ArcMD5(username)`.
   - `luci_password` = `ArcMD5(password)` when no token, else
     `sha512_hex(token + ArcMD5(password))`.
3. `POST /login.cgi` (form-encoded) with `luci_username`, `luci_password`,
   `luci_view`, `luci_token`, `luci_keep_login`. On success a `sysauth` cookie
   is set on the session.

## Confirmed endpoints (implemented)

| Method & path | Purpose | Read/Write |
|---|---|---|
| `GET /loginStatus.cgi` | login + apply tokens | read |
| `POST /login.cgi` | authenticate | write |
| `GET /cgi/cgi_status.js` | `uptime`, `get_wan4_ip`, `cgi_wan_ip6_addr`, `wan_ip4_dns` | read |
| `GET /cgi/cgi_dns_server.js` | local DNS table (`dns_name*`, `dns_ip*`, `dns_ipv6_*`) | read |
| `GET /cgi/cgi_firewall_port_forward.js` | port forwards, UPnP, port/schedule rules | read |
| `GET /cgi/cgi_owl.js` | `known_device_list` | read |
| `POST /apply_abstract.cgi` | `action=dnsmasq_reload` + obfuscated field updates (DNS add/clear) | write |
| `POST /db.cgi` | `{data, token}`, `type=edit`, `to=forwardrule` (port-forward create/delete) | write |

### Response format

Config pages are JavaScript that call `addCfg("key","encName","value")` and
`addROD("key", <json-ish literal>)`. The client scrapes these with regexes and a
brace-matcher. Field names in `apply_abstract.cgi` are **obfuscated** (`encName`)
and must be read from the page before writing — they are not stable constants.

## Two general-purpose write channels

Most settings likely flow through one of two endpoints already in use:

- **`apply_abstract.cgi`** — `action=<name>` plus obfuscated `encName=value`
  pairs. Today only `dnsmasq_reload` is used. Other `action` values almost
  certainly exist for other settings pages.
- **`db.cgi`** — a JSON `{type, to, body}` envelope with a `token`. Today only
  `to="forwardrule"` is used. Other `to` targets are the most promising lead for
  new write features.

Discovering the other `action`/`to` values is the key to expanding write
support. See "How to discover more" below.

## Candidate endpoints (unverified — expansion targets)

These follow the observed `cgi/cgi_*.js` (read) + `apply_abstract.cgi`/`db.cgi`
(write) conventions. Names are educated guesses pending confirmation:

| Feature | Likely read page | Confidence | Notes |
|---|---|---|---|
| Wi-Fi (SSID, password, band, channel) | `cgi/cgi_wireless.js` / `cgi_wifi.js` | medium | High-value; band steering + guest network likely separate fields |
| DHCP server + leases / reservations | `cgi/cgi_dhcp.js` / `cgi_lan.js` | medium | Active leases may overlap with `cgi_owl.js` |
| Firewall settings / access control | `cgi/cgi_firewall.js` | medium | `db.cgi` `to=` target likely exists |
| Static routes | `cgi/cgi_routing.js` | low | |
| Reboot / reset | `apply_abstract.cgi action=reboot` or `reboot.cgi` | medium | Verify exact action name before wiring |
| Firmware / version info | part of `cgi_status.js` or `cgi_sysinfo.js` | low | Some fields may already be in the status payload |
| Parental controls / schedules | ties into `schedulerules` seen in port-forward page | low | |

## How to discover more (needs a live router)

The fastest path is the built-in discovery command, run from a machine on the
LAN:

```bash
# Probe the built-in list of candidate pages and report what exists
fios discover

# Best: crawl outward from the UI shell to auto-find pages not in the
# built-in guess list, and save every available body for parser work
fios discover --crawl --dump ./router-dump

# Fetch a single arbitrary page
fios raw /cgi/cgi_lan.js
```

`--crawl` follows `cgi_*.js` / `*.cgi` references found in each page (seeded
from the SPA shell), so it discovers real endpoint names instead of relying on
the hard-coded candidate list.

`fios discover` reports, per page, whether it exists and how many
`addCfg`/`addROD` keys it exposes — which is exactly what's needed to write a
parser. **Review dumps before sharing**; pages like Wi-Fi config may contain
passwords.

You can also explore manually from the logged-in UI:

1. **Browser DevTools → Network tab.** Open each settings page in the UI and
   watch which `cgi/cgi_*.js` it fetches and which `apply_abstract.cgi` /
   `db.cgi` POST it sends on save. The POST body reveals the `action`/`to`
   value and the obfuscated field names.
2. **Fetch the JS directly** with an authenticated session:
   ```python
   from verizon_router_client import VerizonRouterClient
   c = VerizonRouterClient(tls_hostname="mynetworksettings.com")
   c.login("admin", "...")
   print(c._get("/cgi/cgi_wireless.js").text)  # try candidate names
   ```
3. **Capture a real payload**, drop it into `tests/conftest.py` as a fixture,
   and write the parser test-first — the existing parsers/models are the
   template.

Once a new read page or write action is confirmed, adding a client method plus a
`fios` subcommand is mechanical: parse with `_parse_addcfg`/`_parse_addrod`,
project into a model in `models.py`, and wire a handler in `cli.py`.
