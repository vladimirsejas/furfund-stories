"""Demo translations replace only the untouched seeded texts, never text written by someone."""
from types import SimpleNamespace

from app import main
from app.demo import seed_org_description, seed_story_body, seed_story_title
from app.i18n import TRANSLATIONS


def _records(title, body, description):
    organization = SimpleNamespace(slug="fictional-demo-shelter", city="Porto", description=description)
    return SimpleNamespace(title=title, body=body), organization, SimpleNamespace(name="Luna")


def test_text_written_by_someone_is_kept_even_with_a_demo_like_slug():
    story, organization, animal = _records("Our Luna", "She likes the garden.", "We care for dogs.")
    assert main.story_title(story, organization, animal) == "Our Luna"
    assert main.story_body(story, organization, animal) == "She likes the garden."
    assert main.organization_description(organization) == "We care for dogs."


def test_untouched_seed_texts_use_the_translation(monkeypatch):
    monkeypatch.setattr(main, "t", lambda key, **values: TRANSLATIONS["pt"][key].format(**values))
    story, organization, animal = _records(seed_story_title("Luna"), seed_story_body("Luna"), seed_org_description("Porto"))
    assert main.story_title(story, organization, animal) == TRANSLATIONS["pt"]["demo.story_title"].format(name="Luna")
    assert main.story_body(story, organization, animal) == TRANSLATIONS["pt"]["demo.story_body"].format(name="Luna")
    assert main.organization_description(organization) == TRANSLATIONS["pt"]["demo.org_description"].format(city="Porto")
