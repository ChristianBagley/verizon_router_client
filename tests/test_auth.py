"""Tests for the login crypto.

These golden values lock the reimplementation of the router's obfuscated JS
auth so a refactor can't silently change the hashing.
"""

from verizon_router_client.cr1000a import (
    _js_8bit_bytes,
    arc_md5,
    luci_password,
    luci_username,
)

ARC_ADMIN = (
    "edbd881f1ee2f76ba0bd70fd184f87711be991a0401fd07ccd4b199665f00761"
    "afc91731d8d8ba6cbb188b2ed5bfb465b9f3d30231eb0430b9f90fe91d136648"
)
ARC_PW = (
    "257292c94f118c69575a635f47131cb39cf9b78981a254425923151e24e03133"
    "94f7cb31e6f875604c605955efb9a1a3cab919a8625bfb8950c18cac23ae35a8"
)
TOKEN = "a" * 32
LUCI_PW_TOKEN = (
    "c07f70c3c96fa63f6d824be845fb01674feefdc0b9602fc7762092661bc3b81c"
    "96d755889f6c8f99a181ac99fa1a10472414014d6260e8799fa7aed10a471840"
)


def test_arc_md5_golden():
    assert arc_md5("admin") == ARC_ADMIN
    assert arc_md5("password123") == ARC_PW


def test_arc_md5_length_and_determinism():
    out = arc_md5("anything")
    assert len(out) == 128  # sha512 hex
    assert out == arc_md5("anything")


def test_luci_username_is_arc_md5():
    assert luci_username("admin") == ARC_ADMIN


def test_luci_password_without_token_is_arc_md5():
    assert luci_password("password123", "") == ARC_PW


def test_luci_password_with_token_golden():
    assert luci_password("password123", TOKEN) == LUCI_PW_TOKEN


def test_js_8bit_bytes_truncates_high_codepoints():
    # 'Ā' is U+0100; charCodeAt & 0xFF -> 0x00.
    assert _js_8bit_bytes("Ā") == b"\x00"
    assert _js_8bit_bytes("AB") == b"AB"
