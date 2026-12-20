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
| Uploads | Real content checked with Pillow; JPEG/PNG/WebP only; 5 MB, 25 MP; declared type must match; random 128-bit file names; decompression bombs rejected | test_security_regressions, test_finalization |
| Injection | SQLModel/SQLAlchemy parameterized queries; Jinja2 auto-escaping (no `|safe`); registry links must be `https` | test_finalization |
| Redirects | The language route only redirects to internal paths | test_i18n |
| Traversal | Static/upload paths with `..` return 400/404 | test_finalization |
| Errors | Unexpected errors show a generic message, never a stack trace | test_app |
| Headers | `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy` on every response | test_finalization |
| Configuration | Application refuses to start without a strong `SECRET_KEY`; no default credentials; `.env` is git-ignored | test_app, review |
| Database | SQLite foreign keys enforced on every connection; unique constraints on slugs, e-mails, one story per animal | test_security_hardening, test_migrations |
| Dependencies | Audited with `pip-audit` in CI; versions pinned | CI |

## Known limits (residual risks)

1. **Sessions are stateless.** Logging out deletes the cookie in the browser, but a copied cookie stays valid until it expires (12 hours). Fixing it needs server-side session storage (a schema change), which was out of scope. Use HTTPS and `COOKIE_SECURE=true` so cookies are hard to copy.
2. **Login throttling lives in process memory.** It resets when the process restarts, is not shared between several workers or containers, and, behind a proxy, "address" is the proxy's address unless the proxy is configured to pass the real client address to uvicorn. It slows guessing; it is not distributed protection. Run one process, or move the counters to a shared store in a separate change.
3. **Operator accounts are ordinary organization accounts** whose e-mail is in `OPERATOR_EMAILS`. E-mail addresses are not verified (the application sends no e-mail), so protect the operator password and keep the list short.
4. **Uploaded photos are public by URL.** The names are unguessable, but anyone with the link can open the file, including photos of organizations that are not yet approved. Old photos are not deleted when replaced.
5. **No Content-Security-Policy.** Two pages use small inline scripts. Adding a strict policy needs moving them to files or nonces.
6. **Approval is not certification.** "Approved" means an operator accepted the organization; the platform does not independently verify legal existence or bank details. The platform never handles money.
7. **No account recovery and no e-mail verification.**
8. **SQLite** is single-writer. It is appropriate for a small hosted site; back up the `furfund_data` volume.
9. **Report review can be forced by many IP addresses.** A person or group controlling enough distinct IPs can still reach the name-mismatch threshold and force an organization into review. This effect is reversible: the operator can restore the organization with one click after checking the reports.

## Checklist for a deployment

- Unique `SECRET_KEY`; `COOKIE_SECURE=true`; HTTPS in front of the application.
- `AUTO_APPROVE=false`; create the operator through `BOOTSTRAP_EMAIL` / `BOOTSTRAP_PASSWORD`, then set `OPERATOR_EMAILS` and clear the bootstrap password from the environment.
- One application process; back up the data volume.
- Never commit `.env`. If a secret is ever committed, treat it as exposed and replace it.
