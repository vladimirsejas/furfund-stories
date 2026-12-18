# FurFund Stories

**Sponsor the pets who wait longest.**

FurFund Stories is an early-stage platform prototype for animal welfare organizations. It is designed to help local organizations publish animal profiles and stories that supporters can discover and share.

The product is intended for organizations managing their own animals and stories. It is not a global catalogue that mixes unrelated organizations' records.

## Project status

This repository is an evolving prototype, not a production-ready fundraising or payment system.

Current foundations include organization accounts, animal records, public stories, signed sessions, and a basic test suite. Payments are simulated in the competition prototype. Do not use this version to collect, hold, or process real donations.

The application includes organization-scoped story updates and Alembic-managed schema evolution. Media consent, animal lifecycle management, full audit history, internationalization, and deployment hardening are still being developed.

## Local development

Requirements: Python 3.12 and Git.

1. Clone the repository and enter its directory.
2. Create and activate a virtual environment.
3. Install dependencies.
4. Create a local `.env` file from `.env.example`.
5. Generate a unique secret key and place it in `SECRET_KEY`.
6. Start the application with Uvicorn.

PowerShell example:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Copy the generated value into `SECRET_KEY` in `.env`. Do not commit `.env` or share its contents.

Run the database migrations before starting the application:

```powershell
alembic upgrade head
uvicorn app.main:app --reload
```

For an existing database created before Alembic was introduced, first mark the original schema as the baseline, then apply the additive updates migration:

```powershell
alembic stamp 0001_baseline
alembic upgrade head
```

Do not run `alembic stamp` against a new, empty database. The normal `alembic upgrade head` command creates its schema. The baseline migration never drops existing tables; its downgrade is deliberately blocked. The story-update migration is also append-only and blocks automatic downgrade to avoid silently deleting update history. Docker runs `alembic upgrade head` before starting Uvicorn.

Open http://127.0.0.1:8000.

The application refuses to start when `SECRET_KEY` is missing, too short, or set to the example placeholder. For production, use HTTPS and set `COOKIE_SECURE=true`.

## Tests

```powershell
python -m pip install -r requirements.txt
pytest -q
```

GitHub Actions runs the test suite on pushes to the development branches and on pull requests targeting `main`.

## Product principles

- Each organization manages its own records.
- A user's interface language is independent from an organization's country and an animal's location.
- Public stories must belong to the organization that manages the animal.
- Original stories and any future translations must remain distinguishable.
- Animal photos and stories require appropriate authorization.
- Model predictions must be communicated as estimates, never as facts or causal explanations.
- The platform must not imply that simulated payments are real donations.

## License

The project license has not yet been finalized.
