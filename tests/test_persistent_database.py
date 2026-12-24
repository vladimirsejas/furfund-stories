"""Accounts and photos must survive a host that erases its disk and restarts."""
import importlib
import io
import shutil
from PIL import Image
from app.config import settings
from app.models import StoredFile
from app.database import get_session
from app.main import app


def _photo():
    buffer = io.BytesIO(); Image.new("RGB", (50, 40), "orange").save(buffer, "JPEG"); return buffer.getvalue()


def test_database_url_from_hosting_panels_names_the_postgres_driver(monkeypatch):
    import app.config as config
    for given in ("postgres://u:p@h/db", "postgresql://u:p@h/db"):
        monkeypatch.setenv("DATABASE_URL", given)
        assert importlib.reload(config).settings.database_url == "postgresql+psycopg://u:p@h/db"
    monkeypatch.setenv("DATABASE_URL", "sqlite:///x.db")
    assert importlib.reload(config).settings.database_url == "sqlite:///x.db"
    monkeypatch.delenv("DATABASE_URL"); importlib.reload(config)


def test_photo_is_served_from_the_database_after_the_disk_is_erased(client, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", tmp_path / "up")
    from app.main import app as application
    for mount in application.routes:
        if getattr(mount, "path", "") == "/uploads":
            monkeypatch.setattr(mount.app, "all_directories", [str(tmp_path / "up")], raising=False)
    client.post("/admin/organizations", data={
        "name": "Patinhas", "city": "Rio Claro", "country_code": "BR", "registration_kind": "independent",
        "reference_url": "https://example.org/p", "reference_note": "Cuido de gatos de rua ha anos; o perfil publico mostra as fotos.",
        "email": "p@example.org", "password": "senha-bem-longa-123"})
    made = client.post("/admin/animals", data={"name": "Zeus", "species": "dog"}, files={"photo": ("z.jpg", _photo(), "image/jpeg")})
    assert made.status_code == 303
    files = sorted(p.name for p in (tmp_path / "up").glob("*.jpg"))
    assert len(files) == 2
    shutil.rmtree(tmp_path / "up")                       # the host erased the disk
    name = [f for f in files if "_thumb" not in f][0]
    served = client.get(f"/uploads/{name}")
    assert served.status_code == 200 and served.content[:2] == b"\xff\xd8"
    assert client.get("/uploads/" + "0" * 32 + ".jpg").status_code == 404
    assert client.get("/uploads/not-a-stored-name.jpg").status_code == 404
    with next(app.dependency_overrides[get_session]()) as s:
        assert s.get(StoredFile, name) is not None
