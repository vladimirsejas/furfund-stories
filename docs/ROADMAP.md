# Roadmap

Last updated: 2026-12-19. Competition deadline: **2027-02-28**.

## 1. Required for the competition (by 2027-02-28)

- [ ] Public Kaggle Notebook using real data, with a comparison of models.
- [ ] Working website with **simulated** sponsorship (several sponsors per animal; help type: vaccination, feeding or neutering).
- [x] Connect the model's risk estimate to the website (experimental, shown only to the responsible organization, never as certainty).
- [ ] Publish the site and write a cost estimate per 1,000 users.
- [ ] Video of up to 3 minutes.
- [ ] Written description of up to 1,500 words.

### Rule for demonstration images

Any AI-generated image used in the demonstration must carry the caption **"illustrative AI-generated image"**.

### GitHub issues

`gh` (GitHub CLI) was not available in the environment where this roadmap was written, so the issues were not created. Open one issue for each step:

1. Kaggle Notebook with real data and model comparison.
2. Simulated sponsorship with several sponsors per animal.
3. Connect the model to the website (done).
4. Publication and cost estimate per 1,000 users.
5. Video and written text.

## 2. Already in the repository

- Organization accounts, login (with throttling), signed sessions, CSRF protection, security headers.
- Organization registration and operator approval with audit trail; suspended or rejected organizations cannot change data.
- Animals, photo upload, public stories, publish/unpublish/edit, append-only story updates.
- Organization-scoped access, covered by regression tests.
- Interface in English, Portuguese, Spanish, French and German with a language bar; localized error pages.
- Site name, tagline, themes and logo configuration; local help map links.
- Alembic migrations; Dockerfile (non-root, health check), compose file and CI (tests, static checks, dependency audit, migrations, Docker build); 1217 tests.
- Experimental adoption wait estimate (`app/ml/`), shown only in the dashboard of the responsible organization.
- MIT license and project documentation ([SECURITY](SECURITY.md), [final audit](FINAL_AUDIT_v1.0.md)).

## 3. Product rules and future roadmap

The following are binding product principles. Their implementation is future work unless already present in the code; this document does not claim that these protections exist today.

### Free access and hosted website

- [ ] Keep the single hosted website free for animal-protection entities.
- [ ] Design for the lowest possible operating cost, preferably zero, including organizations with no budget.
- [ ] Entities use the hosted site and do not install or operate their own copy. A future add-to-home-screen experience is optional.
- [ ] Keep the interface available in English, Portuguese, Spanish, French and German, using one text file per language and a visible language selector.

### The platform never handles money

- [ ] Keep the platform as a bridge only: it must never receive, hold, store or process money or card data.
- [ ] Let the supporter choose vaccination, food or neutering, then display the help method registered by the entity for its country (for example, PIX in Brazil, the entity's own payment link, or bank transfer elsewhere).
- [ ] Record the sponsorship connection only; charge no platform fee.
- [ ] In the competition demonstration, clearly label the payment/help method as fictional and simulated.

### Donor protection, entity verification and accountability

- [ ] Require human approval before an entity can appear publicly.
- [ ] Require a public proof-of-existence reference from each entity (website/page, social profile or document).
- [x] Display a clear donor warning on every public story, including direct payment and recipient-name checks.
- [x] Display the **informed** and **checked** labels, including the date of human review.
- [ ] Provide a simple accountability record separating what was requested from what was actually completed.
- [x] Add a visible report button with three report reasons.
- [x] Automatically place an entity under review after the configured number of distinct name-mismatch reports in 30 days; the operator can restore or suspend it.
- [ ] Maintain a public record of entities removed from the platform.

### Animal waiting time and AI limitations

- [ ] Show the animal's actual elapsed waiting time beside the AI risk estimate.
- [ ] Explain that the estimate is a clue, not a certainty.
- [ ] Disclose that the model learns from Malaysian data and must not be treated as ground truth for animals in other countries.
- [ ] Preserve the entity's freedom to highlight whichever animal it considers a priority.

### Home-page help filter

- [ ] Rebuild the home-page help-type filter only after the real animal-need data model exists (the animal sponsorship batch). Do not infer needs from story text.

### Optional infrastructure in the future

- [ ] Optional external database for deployments that outgrow the single-instance SQLite setup.
- [ ] Optional external photo/object storage for deployments that need durable shared media storage.

### Other future work

- [ ] Preserve the entity-authored original story and clearly label entity-written versions and automatic translations in English, Portuguese, Spanish, French and German.
- [ ] Hosting at shelters and centers as a help type.
- [ ] Audit history.
- [ ] Rate limiting and further production hardening.


### Implemented donor safeguards

- Public donor warning and legal registration details on each published story.
- Human-review label can be marked or cleared by the operator; the checked date is stored.
- Append-only donor reports are visible in the operator area. Reporter identity is stored only as an HMAC-SHA256 keyed hash of the visitor IP address, never as a raw IP address or browser identifier.
- Reports never hide payment details or take a page offline. Three distinct reporter hashes in 30 days (minimum two) show a yellow "recent reports" notice; twice that shows a red one. No numbers are public. The operator can archive the reports, which clears the notice.
- Optional complaint links are read only from country data and remain empty unless a destination has been confirmed.
