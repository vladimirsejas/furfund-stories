# Security notes

Last reviewed: 2026-12-19, on the finalization branch. Every control below is covered by an automated test unless marked otherwise. No system is completely secure; this page lists what is protected, what is not, and what an operator must do.

## Controls in place

| Area | Control | Tests |
|---|---|---|
| Passwords | PBKDF2-SHA256 (passlib); 12–128 characters; never stored or logged in clear text | test_app, test_finalization |
| Login | Same response for unknown account and wrong password; a dummy hash is verified for unknown accounts to reduce timing differences; throttling by account and by address (5 failures / 15 min block) | test_security_hardening, test_finalization |
| Sessions | Signed, 12-hour cookie; `HttpOnly`, `SameSite=Lax`, `Secure` when `COOKIE_SECURE=true`; forged cookies rejected; private routes return 401 | test_finalization |
| CSRF | Double-submit token (`SameSite=Strict` cookie + form field, constant-time compare) on every state-changing POST | test_security_hardening |
| Tenant isolation | Every query and write is filtered by the logged-in organization; other organizations' records return 404 | test_app, test_security_regressions, test_story_updates |
| Organization states | `pending` organizations may prepare content (hidden from the public); `rejected` and `suspended` ones cannot change anything (403); only `approved` organizations' stories are public | test_organization_approval, test_finalization |
| Operators | Allow-list by e-mail (`OPERATOR_EMAILS`); that e-mail cannot be registered publicly (create the operator with `BOOTSTRAP_EMAIL`); every decision is written to `audit_event` | test_organization_approval, test_finalization |
| Uploads | Real content checked with Pillow; JPEG/PNG/WebP only; 5 MB, 25 MP; declared type must match its content (`application/octet-stream` is also accepted, because the real content is decided by Pillow and not by the declared type); random 128-bit file names; decompression bombs rejected | test_security_regressions, test_finalization |
| Injection | SQLModel/SQLAlchemy parameterized queries; Jinja2 auto-escaping (no `|safe`); registry links must be `https` | test_finalization |
| Redirects | The language route only redirects to internal paths | test_i18n |
| Traversal | Static/upload paths with `..` return 400/404 | test_finalization |
| Errors | Unexpected errors show a generic message, never a stack trace | test_app |
| Headers | `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy` on every response | test_finalization |
| Configuration | Application refuses to start without a strong `SECRET_KEY`; no default credentials; `.env` is git-ignored | test_app, review |
| Database | SQLite foreign keys enforced on every connection; unique constraints on slugs, e-mails, one story per animal | test_security_hardening, test_migrations |
| Dependencies | Audited with `pip-audit` in CI; versions pinned | CI |

## Client address, proxies and server header

- The address used for the login throttle, the sponsorship rate limit and the report counter comes from `client_ip()` in `app/main.py`.
- `TRUSTED_PROXY_HOPS` (default `0`) says how many proxies sit in front of the app. With `0` the connection address is used and `X-Forwarded-For` is ignored. With `N > 0` the entry `N` places from the **right** of `X-Forwarded-For` is used (the one added by your own proxy); entries on the left can be forged and are never trusted. If the header has fewer than `N` entries the connection address is used.
- The Docker image no longer starts Uvicorn with `--proxy-headers` or `FORWARDED_ALLOW_IPS`. `render.yaml` sets `TRUSTED_PROXY_HOPS=1` (one proxy, the host's).
- Uvicorn starts with `--no-server-header`, so responses do not announce the server software.
- Covered by `tests/test_proxy_csp_page.py` (forged headers) and `tests/test_donor_protection.py`.

## Public contact, visit address and supporters' data

- An organization may add an optional contact link (HTTPS only; a wa.me link is accepted) and an optional address for adoption visits. There is **no phone field**.
- The address is **hidden by default**. It appears on the public story page only when the organization ticks "I want to show this address publicly" and the address is not empty. The form shows a warning next to the box (only publish the address of a headquarters open to the public; if animals live in a home, arrange visits by message; animals rescued from abuse may be sought by their former owner). A test checks that an unticked address is in no public page and not in the HTML.
- Only the organization's address exists. Individual animals have no address field. The location shown for everything else stays city and country.
- Shown contact details carry the label "Provided by the organization" and the text that checking them is up to the reader; the project does not confirm them.
- **The project collects no contact data from supporters.** A supporter gives only a short public nickname: no e-mail, phone or address. Rate limiting uses a keyed hash of the connection address, never the address itself.

## Known limits (residual risks)

1. **Sessions are stateless.** Logging out deletes the cookie in the browser, but a copied cookie stays valid until it expires (12 hours). Fixing it needs server-side session storage (a schema change), which was out of scope. Use HTTPS and `COOKIE_SECURE=true` so cookies are hard to copy.
2. **Login throttling lives in process memory.** It resets when the process restarts, is not shared between several workers or containers, and, behind a proxy, "address" is the proxy's address unless the proxy is configured to pass the real client address to uvicorn. It slows guessing; it is not distributed protection. Run one process, or move the counters to a shared store in a separate change.
3. **Operator accounts are ordinary organization accounts** whose e-mail is in `OPERATOR_EMAILS`. E-mail addresses are not verified (the application sends no e-mail), so protect the operator password and keep the list short.
4. **Uploaded photos are public by URL.** The names are unguessable, but anyone with the link can open the file, including photos of organizations that are not yet approved. Old photos are not deleted when replaced.
5. **Content-Security-Policy is strict** (`default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'`). The former inline scripts live in `app/static/js/`. Any new inline script or style would be blocked by the browser, and a test fails if one is added to a template.
6. **Approval is not certification.** "Approved" means an operator accepted the organization; the platform does not independently verify legal existence or bank details. The platform never handles money.
7. **No account recovery and no e-mail verification.**
8. **SQLite** is single-writer. It is appropriate for a small hosted site; back up the `furfund_data` volume.
9. **Warnings can be provoked by many IP addresses.** A person or group controlling enough distinct IPs can still raise a yellow or red notice on an organization. The notice never hides payment details or takes a page offline, and the operator can archive the reports.

## Checklist for a deployment

- Unique `SECRET_KEY`; `COOKIE_SECURE=true`; HTTPS in front of the application.
- `AUTO_APPROVE=false`; create the operator through `BOOTSTRAP_EMAIL` / `BOOTSTRAP_PASSWORD`, then set `OPERATOR_EMAILS` and clear the bootstrap password from the environment.
- One application process; back up the data volume.
- Never commit `.env`. If a secret is ever committed, treat it as exposed and replace it.

## Two trust levels

`registration_kind` is `registered` (default for every existing organization) or `independent`. An independent protector has no registration number to check, so the site requires an https reference link and a description of the work, always needs operator approval (`AUTO_APPROVE` never applies to it), and is shown with the badge "No formal registration" plus an extra donor-notice sentence that cannot be turned off. The reference link is shown as informed by the person and is never confirmed by the project. Money rules are unchanged: help goes directly to the entity.

## Credibility proofs and map links

Proofs are links only (https, up to 300 characters, no spaces, no known shorteners); there is no upload. Labels and sentences are always escaped. Adding, editing and removing are CSRF-protected, limited to the entity's own proofs, and written to the audit record; removal deletes the row. The map links are plain external links built from a public address, opened with `rel="noopener noreferrer"`. The site embeds no map, loads no third-party script and sends no data to third parties; the content security policy is not loosened. A hidden address never produces a link.
