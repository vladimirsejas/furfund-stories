import json
import math
import re
from pathlib import Path

import pytest
from sqlmodel import select

from app.config import settings
from app.database import get_session
from app.i18n import LANGUAGES, TRANSLATIONS
from app.main import app
from app.ml import estimate
from app.models import AdoptionEstimate, Animal, Organization, Story
from app.security import make_session_token

ROOT = Path(__file__).resolve().parents[1]
FACTS = {"age_months": "24", "sex": "1", "size": "2", "fur_length": "1", "vaccinated": "1", "dewormed": "1",
         "sterilized": "2", "health": "1", "mixed_breed": "1", "description": "Calm dog who likes people and short walks."}


def make_animal(**values):
    base = dict(organization_id=1, slug="a", name="A", species="Dog", age_months=24, sex=1, size=2, fur_length=1,
                vaccinated=1, dewormed=1, sterilized=2, health=1, mixed_breed=True, description="one two three four")
    return Animal(**{**base, **values})


def test_probability_matches_a_reference_calculated_by_hand():
    features = estimate.animal_features(make_animal())
    z = (0.006008201894120381
         + 0.299965485482032 * (math.log(25) - 1.7816826838899267) / 1.0103477278063415
         + 0.12917857773863542 * (1 - 1.5487002567394095) / 1.3344826511039756
         + 0.036409298936221114 * (0 - 3.9097400513478817) / 3.3226845282311794
         + 0.006343485039592513 * (0 - 0.05768613607188704) / 0.3353292966267823
         - 0.10403464951763153 * (math.log(5) - 3.684516542894597) / 1.053357741887497
         + 0.03358596060213354 * (0 - 0.15620988446726572) / 0.36305420595551463
         - 0.03595246355711087 * (1 - 0.28698652118100126) / 0.45235523412626505
         + 0.10316438506309136 - 0.19154740521772 + 0.3736376642699268 + 0.394502890152881
         + 0.11000215144456331 - 0.05235834985296544 - 0.31142683161350004 - 0.3913449475230069)
    score = estimate.probability(features, estimate.load_model())
    assert score == pytest.approx(1 / (1 + math.exp(-z)), abs=1e-12)
    assert score == pytest.approx(0.62342, abs=1e-5)


def test_limits_on_age_and_photo_count():
    assert estimate.animal_features(make_animal(age_months=999))["numeric"]["log_age"] == math.log1p(180)
    assert estimate.animal_features(make_animal(photo_path="/uploads/x.jpg"))["numeric"]["photo_amt"] == 1
    assert [estimate.band(x) for x in (0.39, 0.4, 0.6, 0.61)] == ["low", "medium", "medium", "high"]


@pytest.mark.parametrize("missing", ["age_months", "sex", "size", "fur_length", "vaccinated", "dewormed", "sterilized",
                                     "health", "mixed_breed"])
def test_any_missing_fact_means_no_estimate(missing):
    assert estimate.animal_features(make_animal(**{missing: None})) is None


def test_missing_description_or_unknown_species_means_no_estimate():
    assert estimate.animal_features(make_animal(description="  ")) is None
    assert estimate.animal_features(make_animal(species="Rabbit")) is None
    assert estimate.animal_features(make_animal(species="Gata"))["categorical"]["Type"] == "2"


def db():
    return next(app.dependency_overrides[get_session]())


def owner(client, email="a@example.org", slug="alpha"):
    s = db()
    org = Organization(slug=slug, name=slug, city="c", country="c", email=email, password_hash="x", status="approved")
    s.add(org)
    s.commit()
    s.refresh(org)
    s.close()
    client.cookies.set("furfund_session", make_session_token(org.id))
    return org.id


def rows():
    s = db()
    try:
        return s.exec(select(AdoptionEstimate)).all()
    finally:
        s.close()


def test_dashboard_shows_estimate_and_public_pages_never_do(client):
    owner(client)
    assert client.post("/admin/animals", data={"name": "Rex", "species": "Dog", **FACTS}).status_code == 303
    [row] = rows()
    assert row.model_version == "furfund-slow-adoption-risk-1" and 0 < row.score < 1 and row.created_at
    assert json.loads(row.inputs)["categorical"]["Type"] == "1"
    en = TRANSLATIONS["en"]
    page = client.get("/admin", cookies={"lang": "en"}).text
    assert en[f"estimate.{estimate.band(row.score)}"] in page and en["estimate.notice"] in page
    s = db()
    animal = s.exec(select(Animal)).one()
    s.add(Story(organization_id=animal.organization_id, animal_id=animal.id, slug="rex-story", title="Rex", body="B", published=True))
    s.commit()
    s.close()
    client.cookies.clear()
    for path in ("/", "/stories/rex-story"):
        public = client.get(path, cookies={"lang": "en"}).text
        assert en["estimate.title"] not in public and en["estimate.notice"] not in public
        assert all(en[f"estimate.{b}"] not in public for b in ("low", "medium", "high", "unavailable"))


def test_missing_data_is_unavailable_and_editing_recalculates(client):
    owner(client)
    en = TRANSLATIONS["en"]
    client.post("/admin/animals", data={"name": "Rex", "species": "Dog"})
    assert rows() == [] and en["estimate.unavailable"] in client.get("/admin", cookies={"lang": "en"}).text
    s = db()
    animal_id = s.exec(select(Animal)).one().id
    s.close()
    assert client.post(f"/admin/animals/{animal_id}/details", data=FACTS).status_code == 303
    assert len(rows()) == 1 and en["estimate.unavailable"] not in client.get("/admin", cookies={"lang": "en"}).text
    client.post(f"/admin/animals/{animal_id}/details", data={**FACTS, "age_months": ""})
    assert len(rows()) == 1 and en["estimate.unavailable"] in client.get("/admin", cookies={"lang": "en"}).text


def test_without_the_model_file_the_site_still_works(client, monkeypatch, tmp_path):
    monkeypatch.setattr(estimate, "MODEL_PATH", tmp_path / "missing.json")
    owner(client)
    assert client.post("/admin/animals", data={"name": "Rex", "species": "Dog", **FACTS}).status_code == 303
    page = client.get("/admin", cookies={"lang": "en"})
    assert page.status_code == 200 and TRANSLATIONS["en"]["estimate.unavailable"] in page.text and rows() == []
    (tmp_path / "missing.json").write_text("{broken", encoding="utf-8")
    assert client.get("/admin").status_code == 200


@pytest.mark.parametrize("field,value", [("age_months", "-1"), ("age_months", "601"), ("age_months", "abc"),
                                         ("sex", "4"), ("mixed_breed", "3"), ("description", "x" * 1001)])
def test_invalid_values_are_refused(client, field, value):
    owner(client)
    assert client.post("/admin/animals", data={"name": "Rex", "species": "Dog", field: value}).status_code == 400


def test_another_organization_cannot_edit_or_see(client):
    owner(client)
    client.post("/admin/animals", data={"name": "Rex", "species": "Dog", **FACTS})
    s = db()
    animal_id = s.exec(select(Animal)).one().id
    s.close()
    client.cookies.clear()
    owner(client, "b@example.org", "bravo")
    assert client.post(f"/admin/animals/{animal_id}/details", data=FACTS).status_code == 404
    assert "Rex" not in client.get("/admin").text


def test_five_languages_have_the_same_keys():
    keys = {code: set(json.loads((ROOT / "app/locales" / f"{code}.json").read_text(encoding="utf-8"))) for code in LANGUAGES}
    assert all(value == keys["en"] for value in keys.values())
    assert {"estimate.notice", "animal.health_3", "err.animal_age"} <= keys["en"]


@pytest.mark.parametrize("code", sorted(LANGUAGES))
def test_dashboard_has_no_raw_keys(client, code):
    owner(client)
    client.post("/admin/animals", data={"name": "Rex", "species": "Dog", **FACTS})
    text = re.sub(r"<[^>]+>", " ", client.get("/admin", cookies={"lang": code}).text)
    assert not re.search(r"\b(animal|estimate|err)\.[a-z_0-9]+\b", text)


def test_migration_up_and_down_keeps_animals():
    import sqlite3
    import tempfile
    from alembic import command
    from alembic.config import Config
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "m.db"
        url = f"sqlite:///{path.as_posix()}"
        cfg = Config(str(ROOT / "alembic.ini"))
        cfg.set_main_option("script_location", str(ROOT / "migrations"))
        cfg.set_main_option("sqlalchemy.url", url)
        old = settings.database_url
        settings.database_url = url

        def query(sql):
            conn = sqlite3.connect(path)
            try:
                result = conn.execute(sql).fetchall()
                conn.commit()
                return result
            finally:
                conn.close()

        try:
            command.upgrade(cfg, "0011_organization_proof")
            query("INSERT INTO animal (organization_id,slug,name,species,photo_path,created_at) VALUES (1,'o','Old','Dog','p','2026-01-01')")
            command.upgrade(cfg, "head")
            assert query("SELECT name, age_months, description FROM animal") == [("Old", None, "")]
            command.downgrade(cfg, "0011_organization_proof")
            assert "age_months" not in {r[1] for r in query("PRAGMA table_info(animal)")}
            assert query("SELECT name FROM animal") == [("Old",)]
            assert not query("SELECT name FROM sqlite_master WHERE name='adoption_estimate'")
            command.upgrade(cfg, "head")
        finally:
            settings.database_url = old
