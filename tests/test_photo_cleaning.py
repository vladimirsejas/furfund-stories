import io

from PIL import Image

from app import main
from tests.test_sponsorship import _login_org, _story
from app.database import get_session
from app.models import Animal
from sqlmodel import select


def _setup(client, monkeypatch, tmp_path):
    monkeypatch.setattr(main.settings, "upload_dir", tmp_path)
    org_id, animal_id, _ = _story(client)
    _login_org(client, org_id)
    return animal_id


def _jpeg(size=(40, 20), exif=None, color=(200, 30, 30)):
    out = io.BytesIO()
    image = Image.new("RGB", size, color)
    kwargs = {"exif": exif} if exif is not None else {}
    image.save(out, "JPEG", **kwargs)
    return out.getvalue()


def _upload(client, animal_id, data, name="p.jpg", mime="image/jpeg"):
    return client.post(f"/admin/animals/{animal_id}/photo", files={"photo": (name, data, mime)})


def _saved(tmp_path):
    files = list(tmp_path.iterdir())
    assert len(files) == 1 and files[0].suffix == ".jpg"
    return Image.open(files[0])


def test_gps_and_all_exif_are_removed(client, monkeypatch, tmp_path):
    animal_id = _setup(client, monkeypatch, tmp_path)
    exif = Image.Exif()
    exif[0x010F] = "SecretCam"
    exif[0x8825] = {1: "N", 2: (10.0, 20.0, 30.0), 3: "W", 4: (1.0, 2.0, 3.0)}  # GPS IFD
    data = _jpeg(exif=exif.tobytes())
    assert b"SecretCam" in data and Image.open(io.BytesIO(data)).getexif().get_ifd(0x8825)
    assert _upload(client, animal_id, data).status_code == 303
    with _saved(tmp_path) as image:
        assert len(image.getexif()) == 0 and not image.getexif().get_ifd(0x8825)
        assert "exif" not in image.info
    assert b"SecretCam" not in next(tmp_path.iterdir()).read_bytes()


def test_large_image_is_reduced_to_1600_and_small_one_is_kept(client, monkeypatch, tmp_path):
    animal_id = _setup(client, monkeypatch, tmp_path)
    assert _upload(client, animal_id, _jpeg((4000, 2000))).status_code == 303
    with _saved(tmp_path) as image:
        assert image.size == (1600, 800) and image.format == "JPEG"
    for f in tmp_path.iterdir():
        f.unlink()
    assert _upload(client, animal_id, _jpeg((300, 200))).status_code == 303
    with _saved(tmp_path) as image:
        assert image.size == (300, 200)


def test_orientation_is_applied(client, monkeypatch, tmp_path):
    animal_id = _setup(client, monkeypatch, tmp_path)
    exif = Image.Exif()
    exif[0x0112] = 6  # rotate 90 degrees clockwise when displayed
    assert _upload(client, animal_id, _jpeg((60, 20), exif=exif.tobytes())).status_code == 303
    with _saved(tmp_path) as image:
        assert image.size == (20, 60)
        assert image.getexif().get(0x0112) is None


def test_png_with_alpha_becomes_rgb_jpeg(client, monkeypatch, tmp_path):
    animal_id = _setup(client, monkeypatch, tmp_path)
    out = io.BytesIO()
    Image.new("RGBA", (30, 30), (0, 255, 0, 10)).save(out, "PNG")
    assert _upload(client, animal_id, out.getvalue(), "p.png", "image/png").status_code == 303
    with _saved(tmp_path) as image:
        assert image.mode == "RGB" and image.format == "JPEG"
    session = next(main.app.dependency_overrides[get_session]())
    try:
        assert session.exec(select(Animal)).first().photo_path.endswith(".jpg")
    finally:
        session.close()


def test_fake_and_oversized_files_are_still_refused(client, monkeypatch, tmp_path):
    animal_id = _setup(client, monkeypatch, tmp_path)
    assert _upload(client, animal_id, b"not an image at all").status_code == 400
    assert _upload(client, animal_id, b"").status_code == 400
    monkeypatch.setattr(main.settings, "max_upload_bytes", 100)
    assert _upload(client, animal_id, _jpeg((200, 200))).status_code == 413
    assert list(tmp_path.iterdir()) == []
