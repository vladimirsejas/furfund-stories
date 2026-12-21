"""Forwarded-address handling, Content-Security-Policy, inline-code ban and page parsing."""
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.config import settings
from app.main import client_ip, parse_page

TEMPLATES = Path(__file__).resolve().parents[1] / "app" / "templates"


def fake_request(peer, forwarded=None):
    headers = {"x-forwarded-for": forwarded} if forwarded is not None else {}
    return SimpleNamespace(client=SimpleNamespace(host=peer) if peer else None, headers=headers)


@pytest.fixture()
def hops(monkeypatch):
    def set_hops(value):
        monkeypatch.setattr(settings, "trusted_proxy_hops", value)
    return set_hops


def test_default_ignores_forwarded_header_completely(hops):
    hops(0)
    assert client_ip(fake_request("203.0.113.9", "6.6.6.6, 7.7.7.7")) == "203.0.113.9"


def test_one_hop_uses_rightmost_entry_not_the_forged_leftmost(hops):
    hops(1)
    assert client_ip(fake_request("10.0.0.1", "6.6.6.6, 198.51.100.7")) == "198.51.100.7"
    assert client_ip(fake_request("10.0.0.1", "6.6.6.6")) == "6.6.6.6"


def test_two_hops_count_from_the_right(hops):
    hops(2)
    assert client_ip(fake_request("10.0.0.1", "6.6.6.6, 198.51.100.7, 10.0.0.2")) == "198.51.100.7"


def test_header_shorter_than_hops_falls_back_to_peer(hops):
    hops(2)
    assert client_ip(fake_request("10.0.0.1", "6.6.6.6")) == "10.0.0.1"
    assert client_ip(fake_request("10.0.0.1")) == "10.0.0.1"
    assert client_ip(fake_request(None)) == "unknown"


def test_forged_forwarded_header_cannot_dodge_report_limit(client, hops):
    hops(0)
    for number in range(3):
        client.get("/", headers={"x-forwarded-for": f"198.51.100.{number}"})
    assert client_ip(fake_request("testclient", "1.2.3.4")) == "testclient"


@pytest.mark.parametrize("raw,expected", [("", 1), ("abc", 1), ("1.5", 1), ("-3", 1), ("0", 1), ("NaN", 1),
                                           ("٣", 1), ("2", 2), ("99999999999", 100000), (" 4 ", 4)])
def test_parse_page(raw, expected):
    assert parse_page(raw) == expected


@pytest.mark.parametrize("value", ["abc", "1.5", "", "-1", "%00", "٣"])
def test_home_never_errors_on_bad_page(client, value):
    assert client.get("/", params={"page": value}).status_code == 200


@pytest.mark.parametrize("path", ["/", "/login", "/register", "/about", "/nope", "/static/css/style.css"])
def test_csp_header_everywhere(client, path):
    csp = client.get(path).headers["content-security-policy"]
    for part in ("default-src 'self'", "img-src 'self' data:", "frame-ancestors 'none'", "base-uri 'self'", "form-action 'self'"):
        assert part in csp
    assert "unsafe-inline" not in csp


def test_no_inline_script_style_or_handler_in_templates():
    for template in TEMPLATES.glob("*.html"):
        text = template.read_text(encoding="utf-8")
        for tag in re.findall(r"<script\b[^>]*>", text):
            assert "src=" in tag or 'type="application/json"' in tag, (template.name, tag)
        assert "<style" not in text, template.name
        assert not re.search(r"\sstyle\s*=", text), template.name
        assert not re.search(r"\son[a-z]+\s*=", text), template.name
