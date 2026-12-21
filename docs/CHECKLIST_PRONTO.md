# What is still missing for the demonstration to go live

Short list based on `render.yaml`, the `Dockerfile` and `docs/operator-guide.en.md`. Nothing here has been done on a real host: the repository only prepares it. Whether Render's free plan runs this Dockerfile is **not confirmed** (see README, "Demo installation and backups").

- [ ] **Create the service on Render from the blueprint** (`render.yaml`: Docker runtime, health check `/health`).
- [ ] **Fill the secrets that the blueprint leaves empty** (`sync: false`): `BOOTSTRAP_EMAIL`, `BOOTSTRAP_PASSWORD`, `OPERATOR_EMAILS`. Use the same address in `BOOTSTRAP_EMAIL` and `OPERATOR_EMAILS` so that account can open `/operator`. Never commit them.
- [ ] **Check the generated variables**: `SECRET_KEY` (generated), `COOKIE_SECURE=true`, `AUTO_APPROVE=false`, `DEMO_MODE=true`, `DEMO_SEED=true`, `TRUSTED_PROXY_HOPS=1`.
- [ ] **Wait for the first deploy**: the container runs `alembic upgrade head` and then starts Uvicorn. Open `/health` and then `/`.
- [ ] **Look at the live site once**: the home page shows the fictional demonstration stories, `/about` shows the notice, `/register` and `/login` open, and a story page shows the donor notice.
- [ ] **Sign in with the operator account** and open `/operator` to see the review and reports areas (guide: `docs/operator-guide.en.md`).
- [ ] **Add the brand files if you want them** in `app/static/brand/` (`logo-ilustracao.png`, `logo-icone.png`, `favicon.png`); without them the site shows text only.
- [ ] **Remember the free-plan limit**: no persistent disk, so the database and uploaded photos can disappear. Use fictional data only. For real use, a plan with a disk at `/app/data` and off-platform backups are needed (README).
- [ ] **Write the demo address into the competition submission** once the site answers.
