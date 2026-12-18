# FurFund Stories — Product, Engineering Status and Copilot Handoff

**Updated:** 2026-12-18  
**Repository:** https://github.com/vladimirsejas/furfund-stories  
**Active development branch:** `architecture/foundation-review`  
**Default branch:** `main`  
**Current review:** Pull request #2 — https://github.com/vladimirsejas/furfund-stories/pull/2

This document is the working handoff for GitHub Copilot and any coding assistant working in this repository. It explains what FurFund Stories is, what exists today, what remains incomplete, the intended destination, and the boundaries that must not be crossed.

---

## 1. Product identity and purpose

FurFund Stories is an independent platform for animal-welfare organizations, shelters and protectors to present animals through truthful, human stories and give supporters a clear way to discover animals who need attention.

The guiding idea is:

> **Apadrinhe quem mais espera.**  
> Sponsor the pets who wait longest.

The product should help an organization tell the story of an animal who is waiting for adoption, care, visibility or support. It should make the animal visible as an individual, not reduce the animal to a row in a generic catalogue.

### Product ownership model

- Each organization is responsible for its own animals, stories, photos, updates and any future sponsorship-interest records.
- Organizations must not see, change or delete another organization's private records.
- Public pages show only content intentionally published by the responsible organization.
- Do not build one undifferentiated global catalogue that mixes records without preserving organizational ownership and provenance.
- The interface language, the organization's country and the animal's location are separate concepts. Never infer one from another.

The platform must preserve the truth of the animal's story. Never generate fictional rescue histories, health facts, adoption histories, photos or outcomes and present them as real.

### What this product is not

- It is not currently a payment processor or financial custodian.
- It must not claim that a simulated sponsorship or donation is a real payment.
- It is not a veterinary-record system or a substitute for professional animal-care decisions.
- Its future AI estimates must not be presented as facts, guarantees or causal explanations.
- It is not a clone, branch or extension of MISM2 or MISM3. Only general engineering practices may be learned from those projects.

---

## 2. Current repository and verified state

The repository is public and the linked GitHub account has push/admin-level permissions.

### Branch and pull-request state (verified 2026-12-18)

- `main` is the default branch.
- `architecture/foundation-review` is the active development branch.
- Comparing `main...architecture/foundation-review`: **51 commits ahead, 0 behind**.
- Pull request #2 is open, **draft**, mergeable, and **not merged**:
  https://github.com/vladimirsejas/furfund-stories/pull/2
- PR #2 targets `main` from `architecture/foundation-review`.
- PR #2 currently reports 51 commits, 24 changed files, 1,039 additions and 104 deletions.
- Do not merge PR #2 or modify `main` unless Vladimir explicitly authorizes it.

### Current CI (verified against GitHub Actions)

The pull-request workflow run for head commit `0604f983aa7a059dbd760d7073fc0758eb9e41dd` completed successfully. Its pytest job and every listed step completed successfully. The PR's recorded result is **19 passed, 0 failed**, with 12 deprecation warnings in that run. This is CI evidence, not evidence that the user's local Windows environment or production Docker deployment has been tested.

The repository's latest visible commit history includes merge commit `4d19f1d` for PR #1. The current PR #2 head is `0604f983`.

---

## 3. Technology and architecture

Current stack:

- Python 3.12
- FastAPI
- SQLModel / SQLAlchemy
- SQLite
- Jinja2 server-rendered HTML
- HTML/CSS responsive interface
- Pytest
- Alembic migrations
- Docker / Docker Compose
- GitHub Actions

The current architecture is intentionally modest. Do not introduce React, microservices, Kubernetes, Redis, a message broker, a cloud database, or paid infrastructure without a clear, approved need. Prefer a simple, reproducible installation that a small animal-welfare organization can operate.

Maintain clear boundaries between:
- persistence and data access;
- domain rules and application services;
- HTTP routes;
- templates and presentation;
- future ML dataset preparation, model training/evaluation and inference.

Avoid putting business logic in templates or duplicating authorization rules across routes. Consider extracting reusable application services as workflows grow, but do not perform a sweeping rewrite.

---

## 4. What is implemented now

### Existing domain models

- `Organization`: slug, name, description, city, country, email, password hash, creation time.
- `Animal`: owning organization, slug, name, species, photo path and creation time.
- `Story`: owning organization, animal, slug, title, body, publication status and timestamps.
- `StoryUpdate`: append-only, timestamped update associated with a story and its organization.

### Current product workflows

- Organization registration and login.
- Signed-cookie session handling.
- Organization dashboard.
- Organization creates animal records.
- Organization uploads an animal photo.
- Organization creates and publishes an animal story.
- Organization edits or unpublishes its own story.
- Organization appends dated updates to its own story.
- Public home page lists published stories.
- Public story page displays the original story separately from later updates.
- Health endpoint at `/health`.

### Security foundation already implemented

- Application refuses to start without a sufficiently long, non-placeholder `SECRET_KEY`.
- No default demo credentials; bootstrap is opt-in through environment configuration.
- CSRF validation on state-changing HTML form routes.
- Upload validation examines actual image bytes with Pillow, limits file size, checks dimensions and image format, and rejects MIME mismatch.
- Animal and story operations are scoped to the authenticated organization.
- Public story queries enforce organization/animal ownership consistency.
- Tests cover CSRF, invalid uploads, MIME mismatch, cross-organization access, story editing/unpublishing and story updates.
- Static and upload mounts are separated; upload directory creation occurs during application lifespan.

### Database evolution

Alembic manages the schema. Current migrations:
- `0001_existing_schema.py`: guarded baseline for original Organization, Animal and Story tables/indexes. It preserves existing tables and rows.
- `0002_story_updates.py`: additive `story_update` table and indexes.

The baseline migration and story-update migration intentionally block downgrade operations that could destroy existing data/history. `init_db()` no longer calls `SQLModel.metadata.create_all()`. Local setup uses `alembic upgrade head`; Docker runs migrations before Uvicorn.

### Tests

The branch contains:
- application tests;
- security regression tests;
- migration tests for fresh and pre-existing unversioned databases, preservation of existing records and repeatable upgrades;
- story-update tests, including tenant isolation and attempts to edit/delete append-only updates.

CI currently runs Python 3.12 and `python -m pytest -q`.

---

## 5. Important limitations — do not overstate readiness

The current code is a **prototype foundation**, not production-ready software.

Still incomplete or requiring additional verification:

1. Animal lifecycle/status: no formal workflow for available, adopted, reunited, deceased, temporarily unavailable, etc.
2. Media authorization: no complete consent/authorization record model and workflow for photos and stories.
3. Story version history: StoryUpdate is an append-only timeline of updates, not a full revision/snapshot history of edits to the original story.
4. Sponsorship/interest workflow: no complete supporter expression-of-interest process yet.
5. Real donations/payments: not implemented and not authorized for implementation in this phase.
6. Organization roles/RBAC: no multi-user roles and permission matrix.
7. Login abuse controls: rate limiting and lockout policy need design and tests.
8. Audit history: no comprehensive audit log for all significant record changes.
9. Internationalization: no translation tables or complete interface language workflow.
10. ML integration: no production model inference workflow in the web app.
11. Deployment hardening: Docker currently needs non-root execution, persistent-storage/security review and deployment verification. Do not claim production readiness.
12. Local verification: the user's actual Windows environment, existing database migration and full Docker build/start have not been confirmed by this CI result.
13. Deprecation warnings: CI had 12 warnings; inspect and resolve appropriately without destabilizing the app.
14. Licensing: README says the license has not yet been finalized. Do not assume AGPL or add a license without a decision.

---

## 6. Long-term destination

The intended platform should evolve into a trustworthy, multilingual, organization-centered animal storytelling and sponsorship-interest platform.

### Stage A — reliable MVP for small organizations

- Each organization manages its own animal profiles and stories.
- Profiles show truthful, current information, including whether the animal is still waiting.
- Photos and stories have documented authorization/consent.
- Organizations can publish the original story and dated follow-up updates.
- Supporters can discover animals and, later, express interest in helping or sponsoring.
- The system communicates clearly what the organization can and cannot offer.
- The platform remains affordable and simple to install and maintain.

### Stage B — responsible supporter and sponsorship-interest workflow

- Supporter can express interest in helping a particular animal.
- The organization receives and manages that expression of interest.
- Define privacy, data minimization, contact consent, retention and deletion before collecting supporter information.
- Sponsorship records must distinguish interest, commitment, confirmation and any future payment status.
- No payment processing or transfer of funds until separately designed, authorized and reviewed. A simulated workflow must be visibly labeled as a simulation.

### Stage C — international platform

- Interface language preference separate from organization country and animal location.
- Store original story text as the authoritative source.
- Store translations separately, identify machine-generated translations, support review/approval and never overwrite the original.
- Country-specific address/contact conventions should be modeled explicitly where needed.
- Keep organization ownership and tenant isolation invariant across a shared installation and self-hosted installations.

### Stage D — responsible AI research and decision support

The competition/research direction may explore estimates related to the likelihood that an animal remains without adoption after a defined period (the research target discussed is 100 days). This is an estimate, not a causal claim and not a promise about donations or sponsorship.

- Keep training datasets, feature definitions, evaluation reports, model artifacts and inference metadata separate from the source animal/story records.
- Preserve the original source data.
- Record model version, prediction timestamp, input provenance and evaluation context.
- Communicate uncertainty and limitations.
- Do not let an AI prediction determine an animal's worth, visibility, eligibility for care or access to support.
- Never represent a prediction as a verified fact.

---

## 7. Non-negotiable engineering and product rules

1. **Preserve data.** All schema evolution must use reviewed, additive migrations. No destructive migration, table drop, data rewrite or downgrade that erases history without an explicit, informed decision.
2. **Tenant isolation is server-side.** Every read/write/delete for organization-owned records must include ownership scope in the database query or service-level authorization.
3. **Truth and provenance.** Do not invent animal facts, rescue histories, outcomes, permissions or media rights. Unknown data must remain unknown.
4. **Consent matters.** Do not publish real photographs or personal details without an appropriate authorization process.
5. **Privacy by design.** Collect only necessary personal data. Define access, retention, export and deletion before collecting supporter data.
6. **No real payments in this phase.** No payment gateway, financial custody, donation transfers or claims of real donations.
7. **Keep the app simple.** No unnecessary frameworks or infrastructure. Do not introduce paid services without explicit authorization.
8. **Keep projects separate.** No importing MISM2/MISM3 domain code, data or business logic.
9. **Small changes.** Use focused branches/commits, review diffs and run tests.
10. **No unverified claims.** Distinguish local tests, CI tests, migrations tested on temporary databases and real deployment verification.
11. **Do not merge automatically.** Keep PR #2 and `main` unchanged unless Vladimir explicitly approves the action.

---

## 8. Recommended next engineering sequence

Continue on `architecture/foundation-review` or a new feature branch from it. Do not start implementation on `main`.

Priority order:

### 0. Close the current foundation verification gaps
- Inspect and address the 12 deprecation warnings.
- Review login/session security and propose a tested rate-limit design.
- Review Docker hardening and non-root execution.
- Add an explicit operational checklist for backup/restore and local migration.
- Do not run migrations against the user's real data without a verified backup and explicit instruction.

### 1. Animal lifecycle domain
- Define status vocabulary and allowed transitions with the product owner before coding.
- Track status history rather than silently overwriting important transitions.
- Define which status changes affect public visibility.
- Add an additive Alembic migration and route/service tests.
- Do not invent status or adoption outcomes.

### 2. Media authorization and consent
- Define who can authorize a photo/story, the scope, date, revocation and evidence/reference.
- Store authorization separately from the media file and public story.
- Ensure public publishing checks authorization.
- Do not treat upload permission as proof of publication consent.

### 3. Story audit/revision model
- Keep StoryUpdate as a separate append-only timeline.
- Design snapshots/revisions for edits to the original story, preserving author, time and prior version.
- Establish who may edit, unpublish, restore or archive.

### 4. Supporter interest workflow
- Design a minimal privacy-conscious expression of interest, with explicit contact consent and organization-scoped access.
- No payment handling.
- Specify retention and deletion rules before data collection.

### 5. Roles and access control
- Introduce multiple organization users only when workflows require it.
- Define role matrix and least privilege.
- Test every permission boundary.

### 6. Internationalization and ML integration
- Add translation infrastructure only after source-story/revision semantics are clear.
- Keep ML research and inference isolated from core story truth and sponsorship decisions.

Each step requires a short design note, focused implementation, migration (when schema changes), regression tests, CI inspection and a human-readable summary.

---

## 9. Instructions to GitHub Copilot / coding assistants

You are an engineering assistant working inside the FurFund Stories repository. Treat this document, the current code and the current PR as the project context.

Before editing:
- Inspect the current branch and working tree.
- Read README, this document, models, routes, migrations and relevant tests.
- Check the open PR and recent commits so you do not overwrite ongoing work.
- State the exact scope of the change in a short implementation plan.

While editing:
- Work only in the FurFund Stories repository.
- Use `architecture/foundation-review` or a feature branch based on it; never commit directly to `main`.
- Make one coherent feature at a time.
- Preserve existing data and API behavior unless a documented decision explicitly changes it.
- Add an Alembic migration for every schema change; migrations must be additive and data-preserving.
- Add tests for success, invalid input, authorization failure, cross-tenant attempts and regressions.
- Do not add paid services or new infrastructure without approval.
- Do not create simulated animal facts or photos and do not claim that simulated donations are real.

Before reporting completion:
- Run the relevant tests and the full test suite when practical.
- Inspect GitHub Actions logs; report the actual commit and actual CI result.
- State what was not tested (local Windows, existing user database, Docker deployment, external services).
- Summarize changed files and migrations.
- Leave merge decisions to Vladimir.

### Immediate next task

Do not start a broad redesign. First produce a focused gap review of the foundation branch and propose the smallest safe next increment. The preferred next increment is a design-and-implementation slice for **animal lifecycle/status**, but first inspect the current competition requirements and confirm the status vocabulary and transitions. If those requirements are not present in the repository, identify the missing source rather than inventing requirements. No schema migration should be written until the domain decision is documented.

---

## 10. Current operational links

- Repository: https://github.com/vladimirsejas/furfund-stories
- Development branch: https://github.com/vladimirsejas/furfund-stories/tree/architecture/foundation-review
- PR #2: https://github.com/vladimirsejas/furfund-stories/pull/2
- README: https://github.com/vladimirsejas/furfund-stories/blob/architecture/foundation-review/README.md
- Engineering principles: https://github.com/vladimirsejas/furfund-stories/blob/architecture/foundation-review/docs/ARCHITECTURE_AND_ENGINEERING_PRINCIPLES.md

**Handoff complete:** This document records the verified GitHub state as of 2026-12-18. Recheck branch heads, PR state and Actions before making any new change.
