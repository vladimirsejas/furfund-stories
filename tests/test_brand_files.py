from pathlib import Path

from PIL import Image

from app import main
from app.i18n import LANGUAGES, TRANSLATIONS

ROOT = Path(__file__).resolve().parents[1]
BRAND = ROOT / "app" / "static" / "brand"


def test_icon_and_favicon_are_in_the_repo_and_served_without_404(client):
    for name in ("logo-icone.png", "favicon.png"):
        assert (BRAND / name).is_file()
        assert client.get(f"/static/brand/{name}").status_code == 200
    page = client.get("/").text
    assert 'rel="icon" href="/static/brand/favicon.png"' in page
    assert 'class="brand-icon" src="/static/brand/logo-icone.png" alt="" width="56" height="56"' in page


def test_illustration_in_hero_only_when_file_exists_with_size_alt_and_og(client, monkeypatch, tmp_path):
    folder = tmp_path / "app" / "static" / "brand"
    folder.mkdir(parents=True)
    Image.new("RGB", (800, 600), (200, 100, 50)).save(folder / "logo-ilustracao.png")
    real = main.brand_assets
    monkeypatch.setattr(main, "BASE_DIR", tmp_path)
    assets = main.brand_assets()
    monkeypatch.setattr(main, "BASE_DIR", ROOT)
    assert assets["illustration_size"] == (220, 165)
    monkeypatch.setattr(main, "brand_assets", lambda: {**real(), **assets})
    for code in LANGUAGES:
        page = client.get("/", cookies={"lang": code}).text
        assert 'class="hero-art" src="/static/brand/logo-ilustracao.png" width="220" height="165"' in page
        assert f'alt="{TRANSLATIONS[code]["home.hero_alt"]}"' in page
        assert 'property="og:image" content="http://testserver/static/brand/logo-ilustracao.png"' in page
    assert TRANSLATIONS["pt"]["home.hero_alt"] == "Cachorrinho dormindo dentro de uma concha"


def test_home_works_without_the_illustration(client):
    if not (BRAND / "logo-ilustracao.png").exists():
        page = client.get("/").text
        assert "hero-art" not in page and client.get("/").status_code == 200


def test_real_brand_files_are_light_and_the_hero_uses_the_illustration(client):
    for name, limit in (("logo-icone.png", 60_000), ("favicon.png", 30_000), ("logo-ilustracao.png", 120_000)):
        assert (BRAND / name).is_file() and (BRAND / name).stat().st_size < limit, name
        assert client.get(f"/static/brand/{name}").status_code == 200
    page = client.get("/", cookies={"lang": "pt"}).text
    assert 'class="hero-art" src="/static/brand/logo-ilustracao.png" width="220" height="220"' in page
    assert 'alt="Cachorrinho dormindo dentro de uma concha"' in page
    assert 'property="og:image" content="http://testserver/static/brand/logo-ilustracao.png"' in page
