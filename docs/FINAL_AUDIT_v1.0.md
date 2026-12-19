# Final audit — release candidate

Date: 2026-12-19. Branch: `finalizacao/v1.0`. This is an engineering record of what was inspected, changed and left open. It does not claim the product is "100% complete".

## 1. Branch and pull-request inventory

The GitHub CLI is not installed in the audit environment, so pull requests were identified through their branches. Ancestry was computed with `git merge-base --is-ancestor`.

| PR (per brief) | Branch | Finding |
|---|---|---|
| #2 Foundation and security | `architecture/foundation-review` | Ancestor of every other branch below. |
| #9 Stabilization | `chatgpt/estabilizacao` | **Not** contained in the others: it branched from `feature/idiomas` and adds login throttling, SQLite foreign keys, non-root Docker, extra CI and a sponsorship design note. |
| #10 Reuse and documentation | `chatgpt/reaproveitamento-mism3` | Linear chain, ancestor of #11–#16. |
| #11 Navigation, texts, accessibility | `chatgpt/ajustes-teste-sintetico` | Linear chain. |
| #12 Error pages | `chatgpt/paginas-de-erro` | Linear chain. |
| #13 Useful error messages | `chatgpt/mensagens-de-erro-uteis` | Linear chain. |
| #14 Map help links | `chatgpt/links-de-ajuda-no-mapa` | Linear chain. |
| #15 Organization registration and approval | `chatgpt/aprovacao-de-entidades` | Linear chain. |
| #16 Branding and palettes | `chatgpt/marca-e-cores` | Tip of the chain; contains `docs/organizacao` and `feature/idiomas`. |

Integration order used: start from `marca-e-cores` (contains everything except #9), then merge `estabilizacao`. Conflicts: the CI workflow (union of branch filters), the import block in `app/main.py` (kept both the audit-event model and the throttling functions) and `docs/DESIGN-sponsorship.md` (kept the newer, hosted-site wording). No functionality was dropped. `main` was not touched; `fix/furfund-stories-0.1.0` and `feature/furfund-stories-0.1.0` are older and are contained in the chain.

Documentation conflict found: the README said each entity installs its own copy, while ROADMAP and the sponsorship design say one hosted website. The later decision (hosted) was kept and the README aligned.

## 2. Problems found and fixed

| # | Problem | Fix |
|---|---|---|
| 1 | Dependencies with known vulnerabilities (Pillow, Starlette, python-multipart, pytest) | Upgraded and pinned: FastAPI 0.168.3, Starlette 1.11.2, Pillow 13.0.0, python-multipart 0.0.37, pytest 9.0.3; `pip-audit` reports none; full test suite passes |
| 2 | Rejected/suspended organizations could still edit data | Write routes require an active organization (403) |
| 3 | Anyone knowing an operator's e-mail could register it and become operator | Public registration refuses addresses in `OPERATOR_EMAILS` |
| 4 | No security headers | Added `nosniff`, frame deny, referrer and permissions policies |
| 5 | Login timing differed for unknown accounts | A dummy password hash is always verified |
| 6 | Oversized-image attack answered 500 | Decompression-bomb errors now return 400 |
| 7 | "Other country" shown in English in every language | Translated in five languages |
| 8 | A stale `app/main.py.bak-…` backup was tracked by Git | Removed from the index (it contained code only, no secrets) and ignored |
| 9 | Docker image had no health check | Added to Dockerfile and compose |
| 10 | CI did not run static checks, dependency audit or migrations | Added a `quality` job; CI also runs on `finalizacao/**` |
| 11 | AI-image caption inconsistent between documents | Aligned to "illustrative AI-generated image" |
| 12 | README/ROADMAP outdated (19 tests, "no translations") | Rewritten to match the code |

## 3. Verification performed

- Local test run: 159 tests, all passing (warnings are third-party deprecation notices and test-client cookie notices).
- Clean-database migration (`alembic upgrade head` on a temporary SQLite file) reaches `0003_organization_approval`; upgrade from the legacy schema is covered by `tests/test_migrations.py`.
- Application started with uvicorn from a clean shell: `/health` answers, headers present, language by `Accept-Language` works, start-up refuses a missing `SECRET_KEY`.
- Security, language (five languages × seven page types), accessibility structure and WCAG contrast checks are automated (see `tests/`).
- No databases or uploads of the developer were touched; all runs used temporary files and synthetic data.

## 4. Not verified / open

- **Docker:** not installed on the audit machine, so it was not run locally. GitHub Actions run for commit `2bc3be4` succeeded in all three jobs (tests, Docker build with non-root/writable-storage check, quality: static checks, `pip-audit`, migrations, compose validation). A full `docker compose up` with a persistent volume has not been exercised by a person.
- **GitHub Actions on later commits:** re-check after any further push.
- **Translation quality** was written and reviewed by the assistant, not by native speakers; keep the "Help improve this translation" link.
- **Real-device and screen-reader testing** was not done; structure is checked automatically.
- **Hosting:** no host, domain or HTTPS is configured. Nothing is published.
- **Residual security risks:** see `docs/SECURITY.md` (stateless sessions, in-memory throttling, public upload URLs, no CSP, no e-mail verification).
- **Out of scope by design:** sponsorship, report button, removal register, accountability reports, AI model, content translation, real payments.

## 5. Verdict

APPROVED WITH DOCUMENTED PENDING ITEMS: suitable for final human review and for a pull request into `main` after the GitHub Actions run is green; not suitable to announce as a live service.
