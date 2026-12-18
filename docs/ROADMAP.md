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

## 3. Future vision (not required for the competition)

- Multiple interface languages, with original and translated text clearly labeled.
- Hosting at shelters and centers as a help type.
- Real payments.
- Audit history.
- Rate limiting and further production hardening.
