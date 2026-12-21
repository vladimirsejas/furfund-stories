# Sponsorship and feedback

## Scope

Sponsorship records practical, non-monetary support commitments for one animal cared for by one organization. It does not process, receive, store, or transfer money. A story can have multiple supporters.

Supported help types are vaccination, food and castration (neutering). The supporter chooses a short public display name. The feature does not request an email address, payment amount, bank details, or a legal name.

## Lifecycle

- `declared`: a supporter has recorded an offer.
- `confirmed`: the organization has confirmed receipt.
- `not_received`: the organization has marked the offer as not received.
- `no_response`: an offer remains unconfirmed for 30 days.
- `withdrawn`: the supporter has withdrawn the offer using the private management link.

The organization can confirm or mark an offer as not received only while it is declared. A rating is accepted only after confirmation. Each sponsorship can have one rating, with one to five stars and an optional comment. An organization can post one public reply to that rating. Organization users and operators have no route to edit a rating or its stars.

## Private management link

A cryptographically random token is created when the offer is recorded. Only its SHA-256 hash is stored. The raw token is shown once on the creation response and is required to view, rate, or withdraw the offer. Losing the link means the supporter cannot manage that offer. Withdrawing the support invalidates the link, replaces the public name with "Withdrawn", sets `withdrawn_at` on the offer, hides its rating and clears the comment. The offer row stays in the database with its status and withdrawal date; no separate audit entry is written for it.

## Privacy and abuse controls

- No email address, payment amount, bank account, or raw IP address is stored for this feature.
- The daily creation limit uses a keyed HMAC of the client address; only the digest is stored.
- Public names are supporter-provided display names, not organization account identities.
- Public feedback is shown only when the supporter opted into public visibility and the organization confirmed receipt.
- Records are scoped to the organization and animal referenced by the public story.
- Database uniqueness enforces one rating per sponsorship and one reply per rating.
- Foreign keys bind every record to its organization, animal, sponsorship, and rating.
- CSRF validation is required for all state-changing browser requests.

## Operational limitations

The application does not prove that an offer physically arrived. The status is a record of what the supporter or organization reported. A 30-day timeout records the absence of a confirmation; it does not establish that the offer was not received.

The feature is translated through the five existing interface catalogs (English, Portuguese, Spanish, French, and German). The catalogs must keep identical keys. Language remains independent of country and organization data.

## Final rules for help types and ratings (migration 0007)

- **Help types** are `vaccination`, `food` and `castration`. Hosting is not offered yet (see `ROADMAP.md`). Offers recorded earlier with a former type keep their value and are shown as "earlier type of help".
- **Stars are permanent.** Nobody (entity, operator or visitor) can change, delete or discount a star. The only exception is the **author**, who owns the private link: "Withdraw my rating" sets `withdrawn_at` on the rating and erases its text. It is definitive, the rating no longer counts, and it is separate from withdrawing the support itself (`sponsorship.withdrawn_at`).
- **Database protection (SQLite).** Triggers abort any `DELETE` on `sponsorship_rating` and any `UPDATE` of its `stars` or `sponsorship_id` columns. They are created by migration `0007_ratings_protection` and by `create_all` in tests (`tests/test_rating_protection.py` tries raw SQL). **Other databases need an equivalent rule** (for example PostgreSQL triggers or revoking `DELETE`/column `UPDATE` rights); the application code alone must not be the only guard.
- **Comments can be hidden, never the stars.** `comment_visibility` is `visible`, `hidden_by_entity` or `hidden_by_operator`. The organization can hide the comment of a rating about it from its dashboard; the operator can do the same with a written reason. Each action is written to `audit_event`. A hidden comment shows as "Comment hidden by the organization/operator" and the stars still count in the average shown on the story page.

## Trust levels (organization with a registration, independent protector)

Limits, reports, help types and direct payment to the entity are identical for both. The only differences are public information: an independent protector shows "No formal registration" and a reference link instead of a registration number, and donors see one extra sentence asking them to open the reference and request photos and news before helping again. "No formal registration" is not a defect and not a certification; it is information for the donor.
