import io
import logging
import re
from pathlib import Path

import pytest

from app import logging_filters
from app.main import app
from app.validators import check_registration
from tests.test_sponsorship import _offer, _story

ROOT = Path(__file__).resolve().parents[1]


def _capture():
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logging.Formatter('%(client_addr)s - "%(request_line)s" %(status_code)s'))
    return stream, handler


def test_access_log_line_masks_the_secret_token_but_keeps_the_log():
    logging_filters.install()
    logger = logging.getLogger("uvicorn.access")
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
    old = logger.level
    logger.setLevel(logging.INFO)
    try:
        token = "SECRETTOKEN-abc_123"
        logger.info('%s - "%s %s HTTP/%s" %d', "127.0.0.1:1", "GET", f"/sponsorships/manage/{token}", "1.1", 200)
        logger.info('%s - "%s %s HTTP/%s" %d', "127.0.0.1:1", "POST", f"/sponsorships/manage/{token}/rating?x=1", "1.1", 303)
        logger.info('%s - "%s %s HTTP/%s" %d', "127.0.0.1:1", "GET", "/health", "1.1", 200)
    finally:
        logger.removeHandler(handler)
        logger.setLevel(old)
    text = stream.getvalue()
    assert "SECRETTOKEN" not in text
    assert "/sponsorships/manage/[hidden] HTTP/1.1" in text and "/sponsorships/manage/[hidden]/rating?x=1" in text
    assert "/health" in text


def test_real_token_from_an_offer_is_masked(client):
    org_id, _, slug = _story(client)
    token = _offer(client, slug).rsplit("/", 1)[-1]
    masked = logging_filters.mask_secret_paths(f'GET /sponsorships/manage/{token}/withdraw-rating HTTP/1.1')
    assert token not in masked and "[hidden]" in masked


def test_registration_checks_are_driven_by_data_not_by_route_code():
    source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
    assert not re.search(r"cnpj", source, re.I)
    assert check_registration("cnpj", "11.222.333/0001-81") == "11222333000181"
    assert check_registration("cnpj", "11.222.333/0001-82") is None
    assert check_registration(None, "any text 123") == "any text 123"
    assert check_registration("unknown-check", "x") == "x"


def test_invalid_number_error_names_the_document_of_the_country(client):
    response = client.post("/admin/organizations", data={
        "name": "Abrigo", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000182",
        "email": "abrigo@example.org", "password": "senha-segura-123",
    })
    assert response.status_code == 400
    assert "CNPJ" in response.text  # the document name comes from country_rules.json


def test_generic_catalogs_and_register_page_have_no_country_payment_names(client):
    import json
    for code in ("en", "pt", "es", "fr", "de"):
        data = json.loads((ROOT / "app" / "locales" / f"{code}.json").read_text(encoding="utf-8"))
        for key, value in data.items():
            assert not re.search(r"\bpix\b|cnpj", value, re.I), (code, key)
    page = client.get("/register").text
    assert "payment-examples" in page and "PIX" in page  # only inside the country data sent to the form script
    assert re.search(r'placeholder="[^"]*(?:PIX|CNPJ)', page) is None
