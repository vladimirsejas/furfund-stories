"""Supplemental compliance matrix. These tests inspect repository artifacts and app contracts."""
import json
import re
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[2]
LANGS = ("en", "pt", "es", "fr", "de")


@pytest.mark.parametrize("language", LANGS)
def test_translation_catalogs_have_matching_keys(language):
    catalogs = {code: json.loads((ROOT/"app"/"locales"/f"{code}.json").read_text(encoding="utf-8")) for code in LANGS}
    assert set(catalogs[language]) == set(catalogs["en"])


@pytest.mark.parametrize("language", LANGS)
def test_translation_catalogs_are_valid_utf8_json(language):
    path = ROOT/"app"/"locales"/f"{language}.json"
    json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("term", ("Visa","Mastercard","credit card number","bank account number","CVV"))
def test_product_copy_does_not_request_card_or_account_secrets(term):
    for path in (ROOT/"app"/"templates").glob("*.html"):
        source = path.read_text(encoding="utf-8").lower()
        assert term.lower() not in source


@pytest.mark.parametrize("source", ("app/security.py","app/config.py","app/templates/base.html","app/templates/home.html",
                                    "app/templates/story.html","app/templates/register.html"))
def test_country_specific_codes_are_not_hardcoded_in_selected_product_sources(source):
    text = (ROOT/source).read_text(encoding="utf-8")
    # This catches explicit ISO alpha-2 literals; country data belongs in JSON.
    assert not re.search(r'["\'](?:BR|US|PT|MX|FR|DE|CA)["\']', text)


@pytest.mark.parametrize("migration", ("0001_existing_schema.py","0002_story_updates.py",
                                       "0003_organization_approval.py","0004_donor_reports.py"))
def test_expected_migration_files_exist(migration):
    assert (ROOT/"migrations"/"versions"/migration).is_file()


@pytest.mark.parametrize("locale", LANGS)
def test_demo_and_species_copy_have_language_catalog(locale):
    data = json.loads((ROOT/"app"/"locales"/f"{locale}.json").read_text(encoding="utf-8"))
    assert "demo.notice" in data
    assert "species.dog" in data and "species.cat" in data


@pytest.mark.parametrize("doc", ("docs/SECURITY.md","docs/ROADMAP.md","docs/INSTALLATION_DEMO_PLAN.md",
                                 "docs/ACHADOS_TESTES.md","docs/AVALIACAO_JURADOS.md"))
def test_required_project_documentation_is_present(doc):
    assert (ROOT/doc).is_file()


@pytest.mark.parametrize("field", ("name","description","city","country","email","registration_number"))
def test_entity_model_exposes_expected_profile_fields(field):
    source = (ROOT/"app"/"models.py").read_text(encoding="utf-8")
    assert re.search(rf"\b{field}\s*:", source)


@pytest.mark.parametrize("locale", LANGS)
def test_language_names_are_supported(locale):
    source = (ROOT/"app"/"i18n.py").read_text(encoding="utf-8")
    assert f'"{locale}"' in source

@pytest.mark.xfail(strict=True, reason="FALHA-003: códigos e nomes de países estão hardcoded em módulos Python")
def test_country_specific_codes_live_only_in_country_rules_json():
    for source in ("app/main.py", "app/demo.py"):
        text = (ROOT/source).read_text(encoding="utf-8")
        assert not re.search(r'["\\'](?:BR|US|PT|MX|FR|DE|CA)["\\']', text)
