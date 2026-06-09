"""Tests for the JavaScript scraping/parsing helpers — the brittle core."""

import pytest

from verizon_router_client.cr1000a import VerizonRouterClient as C
from verizon_router_client.errors import FiosParseError


def test_parse_addcfg_extracts_key_enc_val():
    cfg = C._parse_addcfg('addCfg("dns_ip0", "enc_i0", "192.168.1.10");')
    assert cfg["dns_ip0"].enc_name == "enc_i0"
    assert cfg["dns_ip0"].val == "192.168.1.10"


def test_parse_addcfg_allows_empty_value():
    cfg = C._parse_addcfg('addCfg("dns_name2", "enc_n2", "");')
    assert cfg["dns_name2"].val == ""


def test_parse_addrod_literal_and_quotes():
    rod = C._parse_addrod('addROD("uptime", "123456");')
    assert rod["uptime"] == "123456"


def test_parse_addrod_object_with_null_true_false():
    text = 'addROD("k", {"a": null, "b": true, "c": false, "d": 3});'
    rod = C._parse_addrod(text)
    assert rod["k"] == {"a": None, "b": True, "c": False, "d": 3}


def test_indexed_groups_by_prefix():
    cfg = {
        "dns_ip0": "10.0.0.1",
        "dns_ip1": "10.0.0.2",
        "dns_name0": "a",
    }
    assert C._indexed("dns_ip", cfg) == {0: "10.0.0.1", 1: "10.0.0.2"}


def test_extract_rule_id_from_response_variants():
    assert C._extract_rule_id_from_response({"id": 7}) == 7
    assert C._extract_rule_id_from_response({"rule_id": "8"}) == 8
    assert C._extract_rule_id_from_response({"body": [{"id": 9}]}) == 9
    assert C._extract_rule_id_from_response({"nope": 1}) is None
    assert C._extract_rule_id_from_response("raw text") is None


def test_extract_js_object_argument_handles_nested_braces():
    src = 'foo addROD("x", {"a": {"b": [1, 2]}, "s": "}"}); bar'
    obj = C._extract_js_object_argument(src, 'addROD("x",')
    assert obj == '{"a": {"b": [1, 2]}, "s": "}"}'


def test_parse_known_devices(owl_js):
    devices = C.parse_known_devices(owl_js)
    assert [d["name"] if "name" in d else d["hostname"] for d in devices] == [
        "laptop",
        "phone",
    ]


def test_parse_known_devices_missing_call_raises():
    with pytest.raises(ValueError):
        C.parse_known_devices("no relevant call here")


def test_list_dns_ipv4_skips_empty_names():
    cfg = C._parse_addcfg(
        'addCfg("dns_name0", "n0", "nas");'
        'addCfg("dns_ip0", "i0", "192.168.1.10");'
        'addCfg("dns_name1", "n1", "");'
        'addCfg("dns_ip1", "i1", "");'
    )
    rows = C.list_dns_ipv4(cfg)
    assert rows == [(0, "nas", "192.168.1.10")]
