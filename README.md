# FurFund Stories

**Sponsor the pets who wait longest.**

FurFund Stories is an open-source web application for the Kaggle PetFinder.my "AI Fur Good" competition. Animal welfare organizations tell the story of each animal, people choose how they want to help, and an experimental model gives the organization a hint about which animals may wait longer for adoption.

> **Status: release candidate for review, not a live service.** The web application described under "What exists today" is implemented and covered by automated tests. Supporter offers and ratings (non-monetary) are implemented. The adoption wait estimate is implemented as an experiment (see below). Real payments and a public hosted deployment are **not** implemented or configured. Nothing here receives, holds or processes money or card data.

## What exists today

Checked against the code and the automated tests in this repository:

- **Organizations:** registration with legal name, country, public registry link and direct-help description; status `pending`, `approved`, `rejected` or `suspended`; review by an operator at `/operator`; every decision recorded in the `audit_event` table (the application only adds records; it never edits or deletes them). Approval records a platform decision and is **not** a legal certification or independent verification.
- **Animals and stories:** animals belong to one organization; one story per animal; edit, unpublish and append-only story updates; only approved organizations' published stories are public. Story text is always shown exactly as the organization wrote it.
- **Photos:** upload validated by real image content (Pillow), format allow-list, 5 MB and pixel limits, random file names.
- **Five interface languages:** English, Português, Español, Français, Deutsch. A language bar on every page; choice stored in the `lang` cookie (one year), otherwise the browser's `Accept-Language`, otherwise English. Only fixed interface text is translated; organizations' content is not.
- **Accessibility and branding:** skip link, labelled forms, alt text, visible focus, themes checked against WCAG AA contrast; optional site name, tagline, theme and logo.
- **Error pages** in the five languages that never show stack traces; **local help links** (links to map searches for pet stores and veterinarians near the organization's city; the link only contains the organization's public city and country, nothing about the visitor, and the rest of the page works if the map service is unavailable).
- **Security controls:** see [docs/SECURITY.md](docs/SECURITY.md).
- **Operations:** Alembic migrations (SQLite), Dockerfile (non-root, health check), `compose.yaml`, GitHub Actions (tests, static checks, dependency audit, migrations, Docker build).

## Uso real

> **AVISO: hospedagem gratuita é somente para demonstração. Nunca armazene dados reais de entidades, pessoas, animais ou pagamentos em uma hospedagem gratuita.** Ambientes gratuitos podem não oferecer disco persistente, backups confiáveis ou garantias adequadas de disponibilidade e privacidade. O site nunca recebe, guarda ou processa dinheiro.

## What does not exist yet

- A public removal record and accountability reports.
- Real payments (by design the platform will only ever show the organization's own help method), translation of organizations' own content, hosting at shelters.
- A public deployment: it needs a host, domain, HTTPS and secrets that are not configured here.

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

Open http://127.0.0.1:8000. Behind HTTPS, set `COOKIE_SECURE=true`. Set `OPERATOR_EMAILS` to a comma-separated list of organization account email addresses allowed to access `/operator`. `AUTO_APPROVE` defaults to `false`; set it to `true` only when new organizations should be approved automatically with the `informed` verification level. `DEMO_MODE` defaults to `false`; set it to `true` to display a fictional-data notice on every HTML page. `DEMO_SEED` defaults to `false`; only when both flags are `true` are fictional demo entities and animals created automatically. `CONTACT_EMAIL` is optional: when set, every page's footer shows a "Suggestions" link that opens an e-mail to that address (it is then visible to anyone); set it in your hosting panel and never commit it.

With Docker (copy `.env.example` to `.env` and set a unique `SECRET_KEY` first): `docker compose up --build`. The container runs as a non-root user, applies `alembic upgrade head`, stores the database and uploads in the `furfund_data` volume and exposes a health check at `/health`.

### Environments

| | Local development | Tests | Production |
|---|---|---|---|
| `SECRET_KEY` | your own random value in `.env` | set by the test suite | unique, secret, at least 32 characters |
| `COOKIE_SECURE` | `false` (plain HTTP) | n/a | **`true`** (HTTPS required) |
| Database | `data/furfund.db` or your `DATABASE_URL` | in-memory SQLite | a persistent volume, backed up by you |
| `OPERATOR_EMAILS` | optional | n/a | the operator account(s); create them with `BOOTSTRAP_EMAIL`/`BOOTSTRAP_PASSWORD` (public registration refuses these addresses) |
| `AUTO_APPROVE` | optional | n/a | `false` |

Run a single process or put the application behind one reverse proxy: login throttling is kept in process memory (see [docs/SECURITY.md](docs/SECURITY.md)).

## Tests

```powershell
pytest -q
```

The suite (1217 tests at the time of writing) covers authentication, CSRF, organization isolation, uploads, migrations, the five languages, error pages, branding/contrast and basic accessibility. GitHub Actions runs it on every push to the development branches and on pull requests to `main`.

## Product principles

- Each organization manages and answers for its own records.
- The user's interface language is independent from the organization's country.
- Original text and any translation must be clearly distinguishable.
- Model output is an estimate, never a fact, and never decides an animal's fate.
- Simulated sponsorship must never be presented as a real donation.
- Photos and stories require appropriate authorization.
- Any AI-generated image used in a demonstration must carry the caption "illustrative AI-generated image".

## Licenses

- **Code:** [MIT](LICENSE).
- **Documents** in `docs/` and the explanatory texts of this README: [CC BY 4.0](LICENSE-DOCS.md).
- **Name and logo:** see [TRADEMARK.md](TRADEMARK.md). The MIT License covers the code, not the brand.
- **Data:** the data of the PetFinder.my competition is **not** part of this repository and is not redistributed here. The demonstration data are fictional.


## Product rules: free access and direct help

FurFund Stories must be free for animal-protection entities and as inexpensive as possible to operate, preferably at zero cost. The current product decision (see [docs/ROADMAP.md](docs/ROADMAP.md)) is one hosted website used by all entities; the software is MIT-licensed, so anyone may still run their own copy at no software cost.

The platform is only a bridge. It never receives, holds, stores or processes money or card data. A supporter chooses vaccination, food or neutering; the site then displays the help method registered by the entity for its country, such as PIX in Brazil, the entity's own payment link or a bank transfer elsewhere. FurFund records the sponsorship connection only and charges no fee. In the competition demonstration, the help/payment method is fictional and simulated.

### Donor protection and accountability

Security cannot be absolute. Before appearing publicly, every entity must be approved by a person and provide a public reference proving its existence (a page, social profile or document). Each help page must state that FurFund does not receive money, that help goes directly to the entity, and that supporters should verify the entity and check that the recipient name shown at payment matches it.

Entity profiles must show verification levels: **approved**, **public proof checked**, and **no recent update**. Entities must provide a simple accountability record distinguishing what was requested from what was actually completed. A visible report button is required; a reported entity may be suspended while reviewed. Removed entities must remain listed in a public removal record.

### AI estimate and waiting time

The site must show the animal's actual waiting time beside the AI risk estimate. The estimate is a clue, not a certainty: the model learns from Malaysian data and must not be treated as ground truth for an animal in another country. The entity remains free to highlight whichever animal it considers a priority.

These are product rules and roadmap commitments, not claims that the corresponding features are already implemented.


## Organization registration and approval

Organizations provide their legal name, country registration details, public registry link, bank recipient display name and direct-help instructions. Country reference cards live in `app/data/country_rules.json`; maintainers can edit this data file without changing application code. The generic `XX` entry is used when no country card is available. Only Brazilian CNPJ check digits are validated locally; other registration identifiers are accepted as entered.

New organizations are pending by default and can continue managing animals and stories in their private dashboard. Only approved organizations and their published stories are shown publicly. An operator account must be an organization account whose email is listed in `OPERATOR_EMAILS`. Operators review organizations at `/operator`; approval, rejection, suspension and reactivation decisions are recorded in the append-only `audit_event` table.

The platform never receives or holds money. Payment information is descriptive and tells supporters how to contact or pay the organization directly. An approved status records a platform decision; it does not claim that the platform has independently confirmed the legal existence of an organization. Country registry links are reference resources only and do not certify any individual organization.

Environment variables:
- `OPERATOR_EMAILS`: comma-separated allowlist of organization account emails for the operator area.
- `AUTO_APPROVE`: optional automatic approval for new organizations; defaults to `false`.
- `DEMO_MODE`: optional fictional-data banner on all HTML pages; defaults to `false`.
- `FORWARDED_ALLOW_IPS`: trusted proxy IPs for Uvicorn proxy headers; defaults to `127.0.0.1`. If the site is reachable only through your hosting proxy, set it to `*` so Uvicorn can read the real visitor IP from `X-Forwarded-For`. **Only use `*` when direct access to the application is blocked and traffic can reach it exclusively through that trusted proxy.** Without correct proxy configuration, all visitors may appear to have the same IP, affecting report limits and distinct-reporter checks.


## Branding this site

Set `SITE_NAME` (default `FurFund Stories`, trimmed and limited to 60 characters), optional `SITE_TAGLINE` (up to 120 characters), and `THEME` (`default`, `ocean`, `plum`, `petroleum`, or `indigo`). Optional `logo.svg` or `logo.png` and `favicon.ico` or `favicon.png` files belong in `app/static/brand/`. The software project's origin remains visible in the footer. Please preserve this attribution in deployments and derivatives.


## Donor protection

Every public story displays a donor warning, the organisation's legal name and registration number, and one of two human-review labels: **informed** (details supplied by the organisation) or **checked** (a person checked the public registry on the displayed date). A checked label records a human review; it is not a guarantee.

Supporters can report a name mismatch, suspicious activity or another concern. Reports are visible only to the installation operator. No email or authority notification is sent; the platform cannot recover money or reverse a payment. Reports from distinct visitors raise a public yellow or red notice on the organisation's page; payment details stay visible and the page stays online. Reporter identity is stored only as an HMAC-SHA256 keyed hash of the visitor IP address; raw IP addresses are not stored.


## Demo installation and backups

The Render blueprint in `render.yaml` is configured for a free demonstration deployment, with generated `SECRET_KEY`, fictional demo data, secure cookies, manual organization approval, and operator credentials requested during setup. **Whether Render's free plan supports this Dockerfile/runtime configuration is NOT CONFIRMED.** Treat free deployments as disposable demonstrations only.

For a paid deployment, use a plan with a persistent disk mounted at `/app/data`, keep the SQLite database and uploads on that disk, and schedule encrypted off-platform backups. Configure `BOOTSTRAP_EMAIL`, `BOOTSTRAP_PASSWORD`, and `OPERATOR_EMAILS` as deployment secrets; never commit credentials.

Create and restore a ZIP backup with:

```bash
python -m app.backup export furfund-backup.zip
python -m app.backup import furfund-backup.zip
```

The archive contains the SQLite database and uploaded photos. Stop application writes during restore.

## Two trust levels

Registration offers two kinds of entity. An **organization with a registration** gives a registration number and a public register link, and the document check of its country runs. An **independent protector, no formal registration** gives instead an https reference link that a donor can check (for example a veterinary clinic that knows the work, or a public page with the rescue history) and a short text about how they work with the animals (at least 40 characters). Independent protectors always wait for an operator, even with `AUTO_APPROVE=true`, which only applies to organizations with a registration. Public pages show the badge "No formal registration" and an extra sentence in the donor notice. The badge is information for the donor, not a defect and not a certification.

## Credibility area and map links

In the dashboard each entity can add up to 8 positive proofs: a type (fixed list, the same everywhere), a short label, an https link and an optional sentence. Only links are accepted, never documents; known link shorteners are refused. Proofs appear in the "Who cares" card under the notice "Informed by the organization. The project does not confirm this data.", with no seal. Next to them, "History on this site" shows facts the site computes itself (time approved, updates published, helps confirmed); zero values are hidden, and the average rating still follows the existing rule (at least 3 ratings over 14 days). Country particularities (which proof types to show first) live only in `app/data/country_rules.json` (`proof_kinds_first`). When an address is public, two external links ("View on map") are shown; nothing is embedded and the content security policy is unchanged.

## Experimental adoption wait estimate

Animals have optional facts (age, sex, size, fur, vaccination, deworming, neutering, health, mixed breed, short description). When all are informed and the species is a dog or a cat, the site computes a logistic regression from `app/ml/model.json` (pure Python) and shows a band (lower below 0.40, medium, higher above 0.60) **only** in the dashboard of the organization caring for the animal, never on public pages. The model was trained only on pet profiles from Malaysia (PetFinder.my), holdout AUC 0.65: it describes association, not cause, and is not a decision about any animal. Only the model aggregates are in this repository, no competition data. Each calculation is stored in `adoption_estimate`, apart from the animal's data.

### How the site feeds the model

Training used the number of animals in the listing, the number of videos, the adoption fee and the number of photos. The site has no such fields, so it assumes 1 animal, 0 videos, no fee and 0 or 1 photo; the calculated effect is at most about 2 percentage points downwards. In training, "mixed breed" comes from a second breed being registered; on the site, the organization states it directly.
