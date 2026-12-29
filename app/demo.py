"""Deterministic, explicitly fictional demonstration records."""
from pathlib import Path
import json
import secrets
from app.config import BASE_DIR
from sqlmodel import Session, select
from app.config import settings
from app.models import Organization, Animal, Story, DonorReport
from app.security import hash_password, verify_password

COUNTRIES = [
    item for item in json.loads((BASE_DIR / "app" / "data" / "country_rules.json").read_text(encoding="utf-8"))
    if item["code"] != "XX"
] 
# Fictional demo organisations also in other regions, to show the platform is not tied to any language or region.
_WORLD = {c["code"]: c for c in json.loads((BASE_DIR / "app" / "data" / "countries.json").read_text(encoding="utf-8"))}
COUNTRIES += [{"code": code, "name": _WORLD[code]["en"], "name_en": _WORLD[code]["en"]} for code in ("AR", "JP", "IN", "NG", "AU", "ZA")]
NAMES = ["Luna", "Milo", "Nina", "Toby", "Amora", "Sol", "Pipoca", "Max"]
SPECIES = ["dog", "cat"]


# Earlier versions gave every seeded account this password, which anyone can read in the public source code.
_FORMER_PUBLIC_PASSWORD = "fictional-demo-account-disabled"


def _unusable_password_hash() -> str:
    """Seeded organizations are showcase content: nobody is meant to log in as them."""
    return hash_password(secrets.token_urlsafe(32))


def retire_public_demo_password(session: Session) -> int:
    """Databases seeded by an earlier version keep the public password until it is replaced here."""
    replaced = 0
    for organization in session.exec(select(Organization).where(Organization.slug.like("fictional-demo-%"))):
        if verify_password(_FORMER_PUBLIC_PASSWORD, organization.password_hash):
            organization.password_hash = _unusable_password_hash()
            organization.session_version += 1  # whoever was inside with the public password is signed out
            session.add(organization)
            replaced += 1
    session.commit()
    return replaced


# The seeded English texts. A page is shown translated only while the stored text is still exactly one of these.
def seed_story_title(animal_name: str) -> str:
    return f"Fictional story: {animal_name} needs a little care"


def seed_story_body(animal_name: str) -> str:
    return (f"This is a fictional demonstration story about {animal_name}. "
            f"The organization is fictional and this text is sample content only.")


def seed_org_description(city: str) -> str:
    return f"Fictional demonstration organization in {city}. Not a real entity."


def _illustration(path: Path, index: int) -> None:
    """Create a tiny local SVG illustration; no external image or dataset."""
    path.parent.mkdir(parents=True, exist_ok=True)
    colors = ["#d9b48f", "#a9c6b9", "#c3b3cf", "#d8aaaa"]
    color = colors[index % len(colors)]
    path.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 240">'
        f'<rect width="320" height="240" fill="#edefea"/>'
        f'<g fill="{color}"><path d="M160 112c-22 0-46 30-46 50 0 15 12 20 24 18 9-2 14-5 22-5s13 3 22 5c12 2 24-3 24-18 0-20-24-50-46-50z"/>'
        f'<ellipse cx="108" cy="110" rx="15" ry="20" transform="rotate(-24 108 110)"/><ellipse cx="138" cy="79" rx="16" ry="22" transform="rotate(-8 138 79)"/>'
        f'<ellipse cx="182" cy="79" rx="16" ry="22" transform="rotate(8 182 79)"/><ellipse cx="212" cy="110" rx="15" ry="20" transform="rotate(24 212 110)"/></g>'
        f'<text x="160" y="215" text-anchor="middle" font-size="13" fill="#5f6672">Fictional demo illustration</text>'
        f'</svg>', encoding="utf-8"
    )


def seed_demo(session: Session, upload_dir: Path) -> int:
    """Seed once, only when explicitly enabled by DEMO_SEED."""
    if session.exec(select(Organization).where(Organization.slug == f"fictional-demo-{COUNTRIES[0]['code'].lower()}")).first():
        return 0
    created = 0
    for org_index, rule in enumerate(COUNTRIES):
        code, city = rule["code"], f"Demo city {org_index + 1}"
        country = rule.get("name_en") or rule["name"]
        organization = Organization(
            slug=f"fictional-demo-{code.lower()}", name=f"Fictional {country} Animal Friends",
            legal_name=f"Fictional {country} Animal Friends Association",
            description=seed_org_description(city),
            city=city, country=country, country_code=code,
            email=f"demo-{code.lower()}@example.invalid",
            password_hash=_unusable_password_hash(),
            status="approved",
            verification_level="checked" if org_index % 2 else "informed",
        )
        session.add(organization)
        session.flush()
        count = 40 if org_index == 0 else (0 if org_index == 1 else 3)
        for i in range(count):
            name = NAMES[(i + org_index) % len(NAMES)]
            animal = Animal(
                organization_id=organization.id, slug=f"fictional-{code.lower()}-{i+1}",
                name=f"{name} {i+1}" if count > 8 else name,
                species=SPECIES[i % 2],
            )
            image_name = f"fictional-{code.lower()}-{i+1}.svg"
            _illustration(upload_dir / image_name, i + org_index)
            animal.photo_path = f"/uploads/{image_name}"
            session.add(animal)
            session.flush()
            story = Story(
                organization_id=organization.id, animal_id=animal.id,
                slug=f"fictional-story-{code.lower()}-{i+1}",
                title=seed_story_title(animal.name),
                body=seed_story_body(animal.name),
                published=True,
            )
            session.add(story)
            session.flush()
            if i == 0 and org_index in (2, 3):
                # Demonstrates the public warnings: yellow at the threshold, red at twice the threshold.
                reporters = settings.report_threshold * (2 if org_index == 3 else 1)
                for number in range(reporters):
                    session.add(DonorReport(
                        organization_id=organization.id, story_id=story.id, reason="suspicious",
                        note="Fictional demonstration report.", client_hash=f"fictional-demo-reporter-{code.lower()}-{number}",
                    ))
            created += 1
    session.commit()
    return created


def ensure_demo_images(session: Session, upload_dir: Path) -> int:
    """With a database that survives restarts the seeded animals stay, but the disk may be new: draw the missing pictures again."""
    restored = 0
    for animal in session.exec(select(Animal).where(Animal.slug.like("fictional-%"))):
        path = animal.photo_path or ""
        if path.startswith("/uploads/fictional-") and path.endswith(".svg") and not (upload_dir / path[len("/uploads/"):]).exists():
            _illustration(upload_dir / path[len("/uploads/"):], restored)
            restored += 1
    return restored
