# Roadmap

Last updated: 2026-12-18. Competition deadline: **2027-02-28**.

## 1. Required for the competition (by 2027-02-28)

- [ ] Public Kaggle Notebook using real data, with a comparison of models.
- [ ] Working website with **simulated** sponsorship (several sponsors per animal; help type: vaccination, feeding or neutering).
- [ ] Connect the model's risk estimate to the website (shown as an estimate, never as certainty).
- [ ] Publish the site and write a cost estimate per 1,000 users.
- [ ] Video of up to 3 minutes.
- [ ] Written description of up to 1,500 words.

### Rule for demonstration images

Any AI-generated image used in the demonstration must carry the caption **"illustrative AI-generated image"**.

### GitHub issues

`gh` (GitHub CLI) was not available in the environment where this roadmap was written, so the issues were not created. Open one issue for each step:

1. Kaggle Notebook with real data and model comparison.
2. Simulated sponsorship with several sponsors per animal.
3. Connect the model to the website.
4. Publication and cost estimate per 1,000 users.
5. Video and written text.

## 2. Already in the repository

- Organization accounts, login, signed sessions, CSRF protection.
- Animals, photo upload, public stories, publish/unpublish/edit.
- Story updates that preserve earlier content.
- Organization-scoped access, covered by regression tests.
- Alembic migrations; Dockerfile, compose file and CI running 19 tests.
- MIT license and project documentation.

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
- [ ] Display a clear warning on every help page: FurFund does not receive money; help goes directly to the entity; supporters must check the entity before helping and verify that the recipient name shown at payment matches the entity.
- [ ] Display verification levels for each entity: **approved**, **public proof checked**, and **no recent update**.
- [ ] Provide a simple accountability record separating what was requested from what was actually completed.
- [ ] Add a visible report button.
- [ ] Allow a reported entity to be suspended while the report is reviewed.
- [ ] Maintain a public record of entities removed from the platform.

### Animal waiting time and AI limitations

- [ ] Show the animal's actual elapsed waiting time beside the AI risk estimate.
- [ ] Explain that the estimate is a clue, not a certainty.
- [ ] Disclose that the model learns from Malaysian data and must not be treated as ground truth for animals in other countries.
- [ ] Preserve the entity's freedom to highlight whichever animal it considers a priority.

### Other future work

- [ ] Preserve the entity-authored original story and clearly label entity-written versions and automatic translations in English, Portuguese, Spanish, French and German.
- [ ] Hosting at shelters and centers as a help type.
- [ ] Audit history.
- [ ] Rate limiting and further production hardening.
