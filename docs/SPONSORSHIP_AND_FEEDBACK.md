# Sponsorship and feedback

## Scope

Sponsorship records practical, non-monetary support commitments for one animal cared for by one organization. It does not process, receive, store, or transfer money. A story can have multiple supporters.

Supported help types are supplies, care, transport, volunteer time, and other practical help. The supporter chooses a short public display name. The feature does not request an email address, payment amount, bank details, or a legal name.

## Lifecycle

- `declared`: a supporter has recorded an offer.
- `confirmed`: the organization has confirmed receipt.
- `not_received`: the organization has marked the offer as not received.
- `no_response`: an offer remains unconfirmed for 30 days.
- `withdrawn`: the supporter has withdrawn the offer using the private management link.

The organization can confirm or mark an offer as not received only while it is declared. A rating is accepted only after confirmation. Each sponsorship can have one rating, with one to five stars and an optional comment. An organization can post one public reply to that rating. Organization users and operators have no route to edit a rating or its stars.

## Private management link

A cryptographically random token is created when the offer is recorded. Only its SHA-256 hash is stored. The raw token is shown once on the creation response and is required to view, rate, or withdraw the offer. Losing the link means the supporter cannot manage that offer. Withdrawal invalidates the link, hides the rating and reply, clears the comment, and retains a non-public audit record.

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
