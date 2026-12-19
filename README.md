# FurFund Stories

**Sponsor the pets who wait longest.**

FurFund Stories is an early-stage, open-source prototype for the Kaggle PetFinder.my "AI Fur Good" competition. The idea: animal welfare organizations tell the story of each animal, people choose how they want to help, and an AI model estimates which animals are at higher risk of waiting a long time for adoption.

> **Status:** prototype. Sponsorship, the AI model and translation are **not implemented yet**. Nothing here processes real payments or donations.

## What exists today

Verified against the code in this repository:

- Organization accounts with sign-up and login (signed sessions, CSRF protection).
- Animal records that belong to an organization.
- Photo upload for animals (validated with Pillow).
- Public story pages (`/stories/{slug}`), publish/unpublish and edit from an admin area.
- Story updates: new updates are added without overwriting earlier ones.
- Organization scoping: one organization cannot edit or delete another's records (covered by regression tests).
- Database schema managed with Alembic migrations (SQLite by default).
- Dockerfile, `compose.yaml` and a GitHub Actions workflow that runs the tests.
- A test suite of 19 tests.

## What does not exist yet

- Sponsorship, including simulated sponsorship with several sponsors per animal.
- Any AI/ML model, and any risk estimate shown on the site. No model code is in this repository.
- Translation or multiple interface languages.
- Real payments, audit history, rate limiting and production hardening.

See [docs/ROADMAP.md](docs/ROADMAP.md) for the plan and [docs/IDEA.pt-BR.md](docs/IDEA.pt-BR.md) for the original idea (Portuguese). Engineering notes are in [docs/ARCHITECTURE_AND_ENGINEERING_PRINCIPLES.md](docs/ARCHITECTURE_AND_ENGINEERING_PRINCIPLES.md) and [docs/PRODUCT_AND_ENGINEERING_HANDOFF.md](docs/PRODUCT_AND_ENGINEERING_HANDOFF.md).

## Run locally

Requirements: Python 3.12 and Git.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Paste the generated value into `SECRET_KEY` in `.env` (never commit `.env`). The app refuses to start if `SECRET_KEY` is missing, too short or still the placeholder. For local runs outside Docker, also point `DATABASE_URL` and `UPLOAD_DIR` in `.env` to writable local paths, since the example values target `/app/data` inside the container.

Then apply the migrations and start the server:

```powershell
alembic upgrade head
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000. Behind HTTPS, set `COOKIE_SECURE=true`. Set `OPERATOR_EMAILS` to a comma-separated list of organization account email addresses allowed to access `/operator`. `AUTO_APPROVE` defaults to `false`; set it to `true` only when new organizations should be approved automatically with the `informed` verification level. `DEMO_MODE` defaults to `false`; set it to `true` to display a fictional-data notice on every HTML page.

With Docker: `docker compose up` (the container runs `alembic upgrade head` before starting).

## Tests

```powershell
pytest -q
```

## Product principles

- Each organization manages and answers for its own records.
- The user's interface language is independent from the organization's country.
- Original text and any translation must be clearly distinguishable.
- Model output is an estimate, never a fact, and never decides an animal's fate.
- Simulated sponsorship must never be presented as a real donation.
- Photos and stories require appropriate authorization.
- Any AI-generated image used in a demonstration must carry the caption "illustrative AI-generated image".

## License

[MIT](LICENSE).


## Product rules: free access and direct help

FurFund Stories must be free for animal-protection entities. The project must remain as inexpensive as possible to operate, preferably at zero cost, and each entity must be able to install its own copy without paying a software fee.

The platform is only a bridge. It never receives, holds, stores or processes money or card data. A supporter chooses vaccination, food or neutering; the site then displays the help method registered by the entity for its country, such as PIX in Brazil, the entity's own payment link or a bank transfer elsewhere. FurFund records the sponsorship connection only and charges no fee. In the competition demonstration, the help/payment method is fictional and simulated.

### Donor protection and accountability

Security cannot be absolute. Before appearing publicly, every entity must be approved by a person and provide a public reference proving its existence (a page, social profile or document). Each help page must state that FurFund does not receive money, that help goes directly to the entity, and that supporters should verify the entity and check that the recipient name shown at payment matches it.

Entity profiles must show verification levels: **approved**, **public proof checked**, and **no recent update**. Entities must provide a simple accountability record distinguishing what was requested from what was actually completed. A visible report button is required; a reported entity may be suspended while reviewed. Removed entities must remain listed in a public removal record.

### AI estimate and waiting time

The site must show the animal's actual waiting time beside the AI risk estimate. The estimate is a clue, not a certainty: the model learns from Malaysian data and must not be treated as ground truth for an animal in another country. The entity remains free to highlight whichever animal it considers a priority.

These are product rules and roadmap commitments, not claims that the corresponding features are already implemented.


## Organization registration and approval

Organizations provide their official name, country registration details, public registry link, bank recipient display name and direct-help instructions. Country reference cards live in `app/data/country_rules.json`; maintainers can edit this data file without changing application code. The generic `XX` entry is used when no country card is available. Only Brazilian CNPJ check digits are validated locally; other registration identifiers are accepted as entered.

New organizations are pending by default and can continue managing animals and stories in their private dashboard. Only approved organizations and their published stories are shown publicly. An operator account must be an organization account whose email is listed in `OPERATOR_EMAILS`. Operators review organizations at `/operator`; approval, rejection, suspension and reactivation decisions are recorded in the append-only `audit_event` table.

The platform never receives or holds money. Payment information is descriptive and tells supporters how to contact or pay the organization directly. An approved status records a platform decision; it does not claim that the platform has independently confirmed the legal existence of an organization. Country registry links are reference resources only and do not certify any individual organization.

Environment variables:
- `OPERATOR_EMAILS`: comma-separated allowlist of organization account emails for the operator area.
- `AUTO_APPROVE`: optional automatic approval for new organizations; defaults to `false`.
- `DEMO_MODE`: optional fictional-data banner on all HTML pages; defaults to `false`.


## Branding this site

Set `SITE_NAME` (default `FurFund Stories`, trimmed and limited to 60 characters), optional `SITE_TAGLINE` (up to 120 characters), and `THEME` (`default`, `ocean`, `plum`, `petroleum`, or `indigo`). Optional `logo.svg` or `logo.png` and `favicon.ico` or `favicon.png` files belong in `app/static/brand/`. The software project's origin remains visible in the footer. Please preserve this attribution in deployments and derivatives.
