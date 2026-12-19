# Architecture and Engineering Principles — FurFund Stories

**Status:** working proposal; decisions must be reviewed before implementation.  
**Scope:** FurFund Stories only. This document borrows engineering practices learned in MISM2 and MISM3; it does not import their domain models, datasets, business rules, or application code.

## 1. Product boundary

FurFund Stories is an independent platform for animal-welfare organizations. Each organization manages the animals and stories for which it is responsible.

The platform may be used in different countries and languages. Internationalization does not mean creating one global catalogue that automatically mixes every country's animals. Language preference, organization location, and data ownership are separate concerns.

The MISM2, MISM3, and FurFund Stories repositories remain independent projects.

## 2. Engineering practices worth adopting

### 2.1 Separation of responsibilities (lesson from MISM3)

Keep distinct responsibilities for:
- persistence and data access;
- domain rules and application services;
- machine-learning preparation, training, evaluation, and inference;
- HTTP/API endpoints;
- presentation.

Do not duplicate business rules in route handlers, templates, model code, or reports. Routes should coordinate services; services should own reusable rules.

This is a design direction, not a mandate to copy MISM3's directory layout or technology choices.

### 2.2 Data provenance and freshness (lesson from MISM3)

Important animal and organization information should be traceable. As the data model evolves, consider recording:
- who created or changed a record;
- which organization is responsible for it;
- when it was last confirmed or updated;
- whether a value is unknown, pending confirmation, or confirmed;
- the source/authorization status of photographs and other media.

Never silently convert missing information into a factual value. Distinguish "not provided", "not applicable" (only when a rule supports it), and "not verified".

### 2.3 Regression protection (lesson from MISM3)

Tests should protect important product behavior, not only individual functions. Critical invariants include:
- one organization cannot read or modify another organization's private records;
- public pages show only intentionally published stories;
- a story remains associated with the correct animal and responsible organization;
- changes to one module do not silently remove existing capabilities;
- model outputs remain reproducible and are not confused with source facts.

A deliberate removal or change of behavior must be explicit and tested.

### 2.4 One authoritative implementation of each rule (lesson from MISM2)

Each business rule should have one authoritative implementation. Avoid parallel calculations or duplicated filters in different pages and endpoints. Shared services should be covered by focused tests.

### 2.5 Preserve source data; derive processing outputs separately (lesson from MISM2)

Keep user- and organization-provided facts distinct from normalized data, training datasets, model predictions, and presentation labels.

A new model version must not overwrite the original animal record or rewrite the organization's story. Store prediction metadata separately, including model/version and prediction time where appropriate.

### 2.6 Small, reviewable changes

Work in feature branches, make focused commits, inspect diffs, and run relevant tests before merging. Do not make broad rewrites while the architecture is still being established. Keep the default branch stable.

## 3. What the current FurFund code already contains

The initial code review of the main branch found:
- FastAPI application entry point in app/main.py;
- SQLModel persistence models in app/models.py;
- database engine/session setup in app/database.py;
- signed-cookie session helpers in app/security.py;
- three initial tables/models: Organization, Animal, and Story;
- a basic test that checks organization isolation for selected routes.

The current Organization model has name, description, city, country, email, and password hash. The current Animal model has organization ownership, slug, name, species, photo path, and creation time. The current Story model belongs to an organization and animal and has title, body, publication flag, and timestamps.

These are observations about the inspected code, not a claim that the platform is production-ready.

## 4. Gaps to evaluate before expanding the schema

The following are candidates for design and threat-model review, not authorization to implement all of them immediately:

1. **Organization identity and geography:** country codes, region/locality conventions, time zone, and organization verification status.
2. **Animal lifecycle:** status values and transition rules (for example, available, adopted, reunited, deceased, or temporarily unavailable), with an auditable history.
3. **Animal profile:** optional structured attributes, medical/care information with careful access rules, and clear distinction between unknown and not applicable.
4. **Media:** actual file-content validation, safe storage, authorization/consent records, and image metadata handling.
5. **Story history:** drafts, publication/unpublication, edits, and attribution.
6. **Access control:** organization roles and least-privilege permissions if multiple people work for one organization.
7. **Audit trail:** important changes to animal, story, organization, and sponsorship records.
8. **Sponsorship records:** initially simulated for the competition; never represent a simulation as a real payment.
9. **Internationalization:** language preference for the user/interface, separate from the organization's country and the animal's location. Store original story text separately from any translated versions; identify machine translations and allow review.
10. **Machine learning:** keep the competition's adoption-outcome target, feature definitions, validation, and model artifacts separate from production application records. Do not present model estimates as facts or causal explanations.

## 5. Tenant isolation and privacy principles

- Every organization-owned record must have an explicit ownership path.
- Every read, update, and delete operation must enforce organization scope on the server; hiding records in the interface is not security.
- Public access must be limited to records intentionally published.
- Do not expose private contact details, credentials, internal notes, or sensitive care information on public animal pages.
- Collect only data needed for the product's stated purpose.
- Define retention, export, and deletion behavior before operating with real organizations.
- A shared installation and a self-hosted installation must follow the same authorization rules.

The existing organization-isolation test is a useful start, but broader route-by-route and adversarial tests are required before claiming tenant isolation is complete.

## 6. International use: keep three concepts independent

- **Interface language:** the language a person chooses to use the application.
- **Organization location:** the country/region where an organization operates.
- **Animal location and responsibility:** the local context and organization responsible for that animal.

Do not infer one from another. A user may choose English while using an organization based in Brazil. A language selector is a later interface task, but data and service boundaries should not hard-code one language or country.

## 7. Suggested implementation sequence

1. Complete a code and security audit of the current application and tests.
2. Define domain invariants and organization-level authorization rules.
3. Design schema changes with migrations and backward-compatibility considerations.
4. Add service-layer boundaries and tests around existing behavior.
5. Strengthen organization isolation and public/private publication rules.
6. Add animal lifecycle, media, and audit capabilities incrementally.
7. Separate ML dataset preparation, model evaluation, and inference from web routes.
8. Add sponsorship records and clearly simulated competition flows.
9. Add internationalization infrastructure; implement the visible language selector when interface work begins.
10. Design and implement the user interface after the underlying workflows are stable.

## 8. Explicit non-goals

This project will not import MISM2/MISM3 health datasets, public-service catalogues, territorial indicators, or domain-specific logic. It will not become a branch, module, or renamed version of either project.

The only intended reuse is transferable engineering knowledge: separation of concerns, provenance, validation, regression protection, reproducibility, and disciplined change management.

## 9. Decision log

This document is a working proposal. Before schema migrations or broad implementation, review each proposed domain concept against the FurFund Stories competition requirements and the product's actual needs. Record accepted decisions and their rationale here or in a dedicated decision log.
