"""Command-line interface for managing a Verizon Fios router.

A thin, scriptable shell over :class:`VerizonRouterClient`. Designed to make
the common things (check status, manage local DNS, manage port forwards, list
devices) fast from a terminal — the things the stock web UI makes slow.

Configuration is resolved with this precedence (first wins):

    command-line flags  >  environment variables  >  config file  >  defaults

Environment variables: ``FIOS_URL``, ``FIOS_USERNAME``, ``FIOS_PASSWORD``,
``FIOS_TLS_HOSTNAME``, ``FIOS_CA_CERT``.

Config file (INI): ``$FIOS_CONFIG`` or ``~/.config/fios/config.ini`` with a
``[router]`` section, e.g.::

    [router]
    url = https://192.168.1.1
    username = admin
    password = hunter2
"""

from __future__ import annotations

import argparse
import configparser
import getpass
import json
import os
import sys
from pathlib import Path
from typing import Any, Sequence

from .cr1000a import VerizonRouterClient
from .errors import FiosError

DEFAULT_URL = "https://192.168.1.1"
DEFAULT_USERNAME = "admin"

# Candidate config pages to probe with `fios discover`. The first four are
# confirmed in use; the rest are educated guesses based on the router's naming
# convention (see CAPABILITIES.md). A 404 simply means "not this name".
CANDIDATE_PAGES = (
    "/cgi/cgi_status.js",
    "/cgi/cgi_dns_server.js",
    "/cgi/cgi_firewall_port_forward.js",
    "/cgi/cgi_owl.js",
    "/cgi/cgi_lan.js",
    "/cgi/cgi_dhcp.js",
    "/cgi/cgi_dhcp_server.js",
    "/cgi/cgi_dhcp_static.js",
    "/cgi/cgi_wireless.js",
    "/cgi/cgi_wifi.js",
    "/cgi/cgi_wireless_basic.js",
    "/cgi/cgi_wan.js",
    "/cgi/cgi_wan_ipv6.js",
    "/cgi/cgi_ipv6.js",
    "/cgi/cgi_routing.js",
    "/cgi/cgi_static_route.js",
    "/cgi/cgi_firewall.js",
    "/cgi/cgi_port_trigger.js",
    "/cgi/cgi_upnp.js",
    "/cgi/cgi_ddns.js",
    "/cgi/cgi_parental.js",
    "/cgi/cgi_sysinfo.js",
    "/cgi/cgi_system.js",
)


def _config_path() -> Path:
    env = os.environ.get("FIOS_CONFIG")
    if env:
        return Path(env)
    base = os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))
    return Path(base) / "fios" / "config.ini"


def _load_config() -> dict[str, str]:
    path = _config_path()
    if not path.is_file():
        return {}
    parser = configparser.ConfigParser()
    try:
        parser.read(path)
    except configparser.Error as exc:
        raise SystemExit(f"fios: could not parse config {path}: {exc}")
    if not parser.has_section("router"):
        return {}
    return dict(parser.items("router"))


def _resolve(args: argparse.Namespace) -> dict[str, Any]:
    """Merge flags, environment, and config into connection settings."""
    cfg = _load_config()

    def pick(flag: str | None, env: str, cfg_key: str, default: str | None = None):
        if flag is not None:
            return flag
        if env in os.environ:
            return os.environ[env]
        if cfg_key in cfg:
            return cfg[cfg_key]
        return default

    url = pick(args.url, "FIOS_URL", "url", DEFAULT_URL)
    username = pick(args.username, "FIOS_USERNAME", "username", DEFAULT_USERNAME)
    password = pick(args.password, "FIOS_PASSWORD", "password", None)
    tls_hostname = pick(args.tls_hostname, "FIOS_TLS_HOSTNAME", "tls_hostname", None)
    ca_cert = pick(args.ca_cert, "FIOS_CA_CERT", "ca_cert", None)

    if args.insecure:
        verify: bool | str = False
    elif ca_cert:
        verify = ca_cert
    else:
        verify = None  # let the client use its bundled CA default

    return {
        "url": url,
        "username": username,
        "password": password,
        "tls_hostname": tls_hostname,
        "verify": verify,
    }


def _make_client(settings: dict[str, Any]) -> VerizonRouterClient:
    password = settings["password"]
    if not password:
        password = getpass.getpass(f"Password for {settings['username']}: ")

    kwargs: dict[str, Any] = {"base_url": settings["url"]}
    if settings["tls_hostname"]:
        kwargs["tls_hostname"] = settings["tls_hostname"]
    if settings["verify"] is not None:
        kwargs["verify_tls"] = settings["verify"]
        if settings["verify"] is False:
            import urllib3

            urllib3.disable_warnings()

    client = VerizonRouterClient(**kwargs)
    resp = client.login(settings["username"], password)
    if resp.status_code >= 400:
        raise FiosError(f"login failed with HTTP {resp.status_code}")
    return client


# ---- output helpers ----
def _emit(data: Any, *, as_json: bool, table: Sequence[Sequence[str]] | None = None,
          headers: Sequence[str] | None = None) -> None:
    if as_json:
        print(json.dumps(data, indent=2, sort_keys=False))
        return
    if table is not None and headers is not None:
        _print_table(headers, table)
    else:
        print(data)


def _print_table(headers: Sequence[str], rows: Sequence[Sequence[str]]) -> None:
    cols = [headers, *rows]
    widths = [max(len(str(r[i])) for r in cols) for i in range(len(headers))]
    line = "  ".join(str(h).ljust(widths[i]) for i, h in enumerate(headers))
    print(line)
    print("  ".join("-" * widths[i] for i in range(len(headers))))
    for row in rows:
        print("  ".join(str(c).ljust(widths[i]) for i, c in enumerate(row)))


def _fmt_uptime(seconds: int | None) -> str:
    if seconds is None:
        return "unknown"
    d, rem = divmod(seconds, 86400)
    h, rem = divmod(rem, 3600)
    m, _ = divmod(rem, 60)
    parts = []
    if d:
        parts.append(f"{d}d")
    if h or d:
        parts.append(f"{h}h")
    parts.append(f"{m}m")
    return " ".join(parts)


# ---- command handlers ----
def cmd_status(client: VerizonRouterClient, args: argparse.Namespace) -> int:
    status = client.get_status()
    if args.json:
        _emit(status.as_dict(), as_json=True)
        return 0
    rows = [
        ["Uptime", _fmt_uptime(status.uptime_seconds)],
        ["WAN IPv4", status.wan_ipv4 or "-"],
        ["WAN IPv6", status.wan_ipv6 or "-"],
        ["WAN DNS", ", ".join(status.wan_dns_servers) or "-"],
    ]
    _print_table(["Field", "Value"], rows)
    return 0


def cmd_dns_list(client: VerizonRouterClient, args: argparse.Namespace) -> int:
    family = 6 if args.ipv6 else 4
    entries = client.list_dns_entries(family)
    if args.json:
        _emit([e.as_dict() for e in entries], as_json=True)
        return 0
    if not entries:
        print("No DNS entries.")
        return 0
    rows = [[str(e.idx), e.name, e.ip] for e in entries]
    _print_table(["Slot", "Hostname", "IP"], rows)
    return 0


def cmd_dns_add(client: VerizonRouterClient, args: argparse.Namespace) -> int:
    slot = client.add_dns_ipv4(args.hostname, args.ip)
    _emit(
        {"added": {"slot": slot, "hostname": args.hostname, "ip": args.ip}},
        as_json=args.json,
    )
    if not args.json:
        print(f"Added {args.hostname} -> {args.ip} (slot {slot})")
    return 0


def cmd_dns_rm(client: VerizonRouterClient, args: argparse.Namespace) -> int:
    if args.by_ip:
        removed = client.remove_dns_ipv4_by_ip(args.target, remove_all=args.all)
    else:
        removed = client.remove_dns_ipv4_by_hostname(args.target, remove_all=args.all)
    _emit({"removed_slots": removed}, as_json=args.json)
    if not args.json:
        if removed:
            print(f"Removed {len(removed)} entr(y/ies) at slot(s) {removed}")
        else:
            print(f"No matching DNS entry for {args.target!r}")
    return 0


def cmd_pf_list(client: VerizonRouterClient, args: argparse.Namespace) -> int:
    rules = client.list_port_forwards()
    if args.json:
        _emit([r.as_dict() for r in rules], as_json=True)
        return 0
    if not rules:
        print("No port-forwarding rules.")
        return 0
    rows = [
        [str(r.id), r.name, r.private_ip, r.forward_port, "on" if r.enabled else "off"]
        for r in rules
    ]
    _print_table(["ID", "Name", "Private IP", "Port", "Enabled"], rows)
    return 0


def cmd_pf_add(client: VerizonRouterClient, args: argparse.Namespace) -> int:
    dest = args.dest_port if args.dest_port is not None else args.port
    rule_id = client.add_port_forward(
        name=args.name,
        private_ip=args.ip,
        forward_port=args.port,
        dest_port=dest,
    )
    _emit({"added": {"id": rule_id, "name": args.name}}, as_json=args.json)
    if not args.json:
        print(f"Added port forward {args.name!r} (id {rule_id})")
    return 0


def cmd_pf_rm(client: VerizonRouterClient, args: argparse.Namespace) -> int:
    client.remove_port_forward(rule_id=args.id)
    _emit({"removed_id": args.id}, as_json=args.json)
    if not args.json:
        print(f"Removed port forward id {args.id}")
    return 0


def cmd_devices(client: VerizonRouterClient, args: argparse.Namespace) -> int:
    devices = client.list_devices()
    if args.json:
        _emit([d.as_dict() for d in devices], as_json=True)
        return 0
    if not devices:
        print("No known devices.")
        return 0
    rows = [
        [
            d.name or "-",
            d.ip or "-",
            d.mac or "-",
            "-" if d.active is None else ("yes" if d.active else "no"),
        ]
        for d in devices
    ]
    _print_table(["Name", "IP", "MAC", "Active"], rows)
    return 0


# Extra seed pages for --crawl: the SPA shells that reference the cgi_*.js pages.
CRAWL_SEEDS = ("/", "/index.html", "/main.html", "/home.html")
CRAWL_LIMIT = 250


def cmd_discover(client: VerizonRouterClient, args: argparse.Namespace) -> int:
    seeds = args.paths if args.paths else list(CANDIDATE_PAGES)
    if args.crawl:
        seeds = list(dict.fromkeys([*seeds, *CRAWL_SEEDS]))

    results = []
    seen: set[str] = set()
    queue = list(seeds)
    while queue and len(seen) < CRAWL_LIMIT:
        path = queue.pop(0)
        if path in seen:
            continue
        seen.add(path)
        res = client.probe_page(path)
        results.append(res)
        if args.crawl and res.get("ok"):
            for ref in res.get("refs", []):
                if ref not in seen and ref not in queue:
                    queue.append(ref)

    results.sort(key=lambda r: r["path"])

    dump_dir = None
    if args.dump:
        dump_dir = Path(args.dump)
        dump_dir.mkdir(parents=True, exist_ok=True)
        for res in results:
            if res.get("ok"):
                name = res["path"].strip("/").replace("/", "_")
                text = client.get_page_text(res["path"])
                (dump_dir / name).write_text(text)
        (dump_dir / "_summary.json").write_text(json.dumps(results, indent=2))

    if args.json:
        _emit(results, as_json=True)
        return 0

    rows = []
    for res in results:
        if not res.get("ok"):
            note = f"unavailable ({res.get('status') or res.get('error', '?')})"
            rows.append([res["path"], "-", "-", note])
            continue
        if res.get("looks_like_login"):
            note = "login page (not authed?)"
        elif res.get("is_config"):
            note = "config"
        else:
            note = "no addCfg/addROD"
        rows.append(
            [
                res["path"],
                str(len(res.get("cfg_keys", []))),
                str(len(res.get("rod_keys", []))),
                note,
            ]
        )
    _print_table(["Page", "cfg", "rod", "Note"], rows)
    if dump_dir is not None:
        print(f"\nDumped available pages to {dump_dir}/")
    print(
        "\nShare the dumped files (or --json output) to wire up the matching "
        "features.\nReview dumps for secrets before sharing (Wi-Fi passwords, etc.)."
    )
    return 0


def cmd_raw(client: VerizonRouterClient, args: argparse.Namespace) -> int:
    print(client.get_page_text(args.path))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fios",
        description="Manage a Verizon Fios router (CR1000A) from the command line.",
    )
    parser.add_argument("--url", help=f"Router base URL (default {DEFAULT_URL})")
    parser.add_argument("--username", help=f"Login username (default {DEFAULT_USERNAME})")
    parser.add_argument("--password", help="Login password (prompts if omitted)")
    parser.add_argument("--tls-hostname", help="Override TLS SNI/Host hostname")
    parser.add_argument("--ca-cert", help="Path to a CA cert bundle to verify with")
    parser.add_argument(
        "--insecure", action="store_true", help="Disable TLS verification"
    )
    parser.add_argument(
        "--json", action="store_true", help="Emit machine-readable JSON"
    )

    sub = parser.add_subparsers(dest="command", required=True)

    p_status = sub.add_parser("status", help="Show uptime and WAN status")
    p_status.set_defaults(func=cmd_status)

    p_dns = sub.add_parser("dns", help="Manage local DNS host entries")
    dns_sub = p_dns.add_subparsers(dest="dns_command", required=True)
    p_dns_list = dns_sub.add_parser("list", help="List DNS entries")
    p_dns_list.add_argument("--ipv6", action="store_true", help="List IPv6 entries")
    p_dns_list.set_defaults(func=cmd_dns_list)
    p_dns_add = dns_sub.add_parser("add", help="Add a DNS entry")
    p_dns_add.add_argument("hostname")
    p_dns_add.add_argument("ip")
    p_dns_add.set_defaults(func=cmd_dns_add)
    p_dns_rm = dns_sub.add_parser("rm", help="Remove a DNS entry by hostname or IP")
    p_dns_rm.add_argument("target", help="Hostname (or IP with --by-ip)")
    p_dns_rm.add_argument("--by-ip", action="store_true", help="Match on IP")
    p_dns_rm.add_argument("--all", action="store_true", help="Remove all matches")
    p_dns_rm.set_defaults(func=cmd_dns_rm)

    p_pf = sub.add_parser("pf", help="Manage port-forwarding rules")
    pf_sub = p_pf.add_subparsers(dest="pf_command", required=True)
    p_pf_list = pf_sub.add_parser("list", help="List port-forwarding rules")
    p_pf_list.set_defaults(func=cmd_pf_list)
    p_pf_add = pf_sub.add_parser("add", help="Add a port-forwarding rule")
    p_pf_add.add_argument("--name", required=True)
    p_pf_add.add_argument("--ip", required=True, help="Private (LAN) IP to forward to")
    p_pf_add.add_argument("--port", required=True, help="External port")
    p_pf_add.add_argument("--dest-port", help="Internal port (defaults to --port)")
    p_pf_add.set_defaults(func=cmd_pf_add)
    p_pf_rm = pf_sub.add_parser("rm", help="Remove a port-forwarding rule by ID")
    p_pf_rm.add_argument("id")
    p_pf_rm.set_defaults(func=cmd_pf_rm)

    p_devices = sub.add_parser("devices", help="List known devices")
    p_devices.set_defaults(func=cmd_devices)

    p_discover = sub.add_parser(
        "discover",
        help="Probe candidate config pages to map what this router exposes",
    )
    p_discover.add_argument(
        "paths", nargs="*", help="Specific paths to probe (default: built-in list)"
    )
    p_discover.add_argument(
        "--dump", metavar="DIR", help="Save available page bodies to DIR for sharing"
    )
    p_discover.add_argument(
        "--crawl",
        action="store_true",
        help="Follow page references to auto-discover endpoints beyond the built-in list",
    )
    p_discover.set_defaults(func=cmd_discover)

    p_raw = sub.add_parser("raw", help="Fetch and print an arbitrary page")
    p_raw.add_argument("path", help="e.g. /cgi/cgi_lan.js")
    p_raw.set_defaults(func=cmd_raw)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        settings = _resolve(args)
        client = _make_client(settings)
        return args.func(client, args)
    except FiosError as exc:
        print(f"fios: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    except Exception as exc:  # network/TLS/etc.
        print(f"fios: unexpected error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
