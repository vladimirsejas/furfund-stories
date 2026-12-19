# Sponsorship and Trust Design

> **Status: PROPOSAL ONLY — NOT IMPLEMENTED.** This document describes future design only. It adds no tables, models, migrations, routes, payment processing or moderation behavior.

## Product boundaries

- FurFund Stories is one hosted website. Entities do not install or operate their own copy.
- The platform is free, lightweight and open source under the MIT license.
- The platform never receives, holds, stores or processes money or card data. Supporters help the entity directly using its registered method. Demonstration payment details are fictional and must be clearly labeled.
- One animal may have multiple supporters. Each support connection has exactly one help type: vaccination, food or neutering. Hosting is outside this first implementation.
- An entity must receive human approval before its profile, stories or help options become public.
- AI may estimate the risk of a long wait as an advisory clue. It must not invent, edit, translate or rewrite an entity's story.

## Proposed data model

All names and fields below are suggestions for a later, separately reviewed database change. They are not existing schema.

### sponsorship

One row represents one supporter-to-animal support relationship. Multiple rows may reference the same animal.

- id
- animal_id — foreign key to the animal
- organization_id — owning entity, retained for tenant-scoped authorization
- supporter_display_name — optional public name or pseudonym
- supporter_contact — optional private contact; never public by default
- help_type — constrained to vaccination, food or neutering
- status — for example simulated, offered, confirmed or completed
- created_at, updated_at

Do not add payment amount, card number, bank credentials, PIX credentials or payment transaction fields. The platform records the support relationship, not a payment.

### entity_help_method

Stores the way an entity wants supporters to contact or pay it directly.

- id
- organization_id
- country_code
- method_type — pix, payment_link, bank_transfer or other
- public_label — short label shown to the supporter
- instructions — entity-authored directions
- destination_url — optional entity-owned payment link; validate HTTPS and allowed URL schemes
- recipient_name — the name the supporter should expect to see at the destination
- is_demo — marks fictional demonstration details
- is_active, created_at, updated_at

The public page should show the entity name, selected help type and active help method. It must state prominently: FurFund does not receive money; payment goes directly to the entity; verify the entity and confirm that the recipient name matches before paying. If is_demo is true, label the method as fictional/simulated and do not present it as a live payment destination.

### entity_review

Tracks human approval independently from public profile content.

- id
- organization_id
- status — pending, approved, rejected or suspended
- proof_reference_url — public website, social profile or other proof supplied by the entity
- reviewed_by — identifier of the human reviewer
- reviewed_at
- decision_reason
- created_at

Only approved entities may publish publicly. Registration alone never grants public visibility.

### story_translation

The entity-authored original remains canonical and is never overwritten by a translation.

- id
- story_id — reference to the original story
- language_code — en, pt, es, fr or de
- title, body
- origin — entity_written or automatic_translation
- source_language_code
- source_revision — identifies which original revision this translation corresponds to
- created_at, updated_at

Label entity-authored language versions “Written by the organization” (localized) and machine translations “Automatic translation” (localized). Always retain and offer the original. If the entity edits the original, older translations must not silently appear current; mark them as needing review or regenerate only through an explicit action. AI must not author or rewrite the original story.

### entity_report and entity_status_history

Proposed entity_report fields:

- id, organization_id
- reporter_contact — optional and private
- category, description
- status — open, reviewing, resolved or dismissed
- created_at, reviewed_at, resolution_note

Proposed entity_status_history fields:

- id, organization_id
- previous_status, new_status
- reason, actor_id, created_at

A visible report action creates a report. An authorized human moderator may suspend an entity while reviewing it. Suspension should immediately hide public stories and help methods, prevent new sponsorship connections, and preserve records for review. A public removal record should show the entity name, removal date and a neutral status/reason category without exposing reporter details or private evidence.

## Verification freshness

> **Proposal only — not implemented.**

Show a clear verification state for each entity, separately from the date of the last review:

- **Verified:** a valid, recorded human verification date exists. Display “verified N days ago” (localized).
- **Not confirmed:** a review explicitly recorded that the entity could not be confirmed.
- **Pending:** the entity has not yet completed human verification, or the verification record is missing or invalid.

After a configurable freshness limit (proposed default: 90 days), keep the historical date visible but replace any implication of current verification with **“no recent update”** (localized). An empty, malformed, impossible or future date must never produce a “verified” label. Missing or invalid dates resolve to **pending**, unless an explicit review decision records **not confirmed**. A recent date alone does not approve an entity; human approval remains a separate requirement.

## Small implementation sequence

1. Review the proposal and threat model. Confirm privacy, retention, moderation roles, public labels and the exact meaning of each sponsorship status. Do not start with a migration.
2. Human approval first. Add the minimum review status and a restricted moderator action. Default new entities to pending; test that pending, rejected and suspended entities cannot publish or appear publicly.
3. Entity help method. Let an approved entity register one active method at a time. Validate fields and render the direct-to-entity warning. Verify that no platform payment endpoint or payment credentials are introduced.
4. Multiple sponsorship records. Add the relationship table and a simple form for one of the three help types. Start with simulated records only; enforce organization ownership and allow multiple supporters for one animal.
5. Story language versions. Preserve the existing original as canonical. Add entity-written language versions and then optional automatic translations, with source revision and visible labels. Test that translation never replaces the original.
6. Reports and suspension. Add reporting, moderator review, temporary suspension and a public removal record. Test that suspension blocks public access and private report data remains private.
7. Operational review. Add audit events, backup/restore checks, abuse controls, accessibility checks and documentation before enabling features on the hosted site.

Each step should be a separate pull request with tests and a reviewed migration. Do not combine sponsorship, translation and moderation into one large schema change.

## Main risks and mitigations

- Payment confusion or fraud: never collect funds; identify the recipient and direct-payment boundary; label demo methods as fictional; ask supporters to verify the recipient.
- Fake or impersonated entities: require human approval and public proof; support reports, suspension and a transparent removal record.
- Privacy exposure: keep supporter contact and report details private; collect only what is necessary; do not expose reporter identity.
- Cross-organization access: scope every read and write by the owning entity; test attempts to access another entity's animals and sponsorships.
- Stale or misleading translations: retain the original, show language provenance and source revision, and flag translations when the source changes.
- Unfair interpretation of AI risk: display the estimate as uncertain advice alongside actual waiting time; never let the model write stories or make decisions.
- Abuse and operational burden: define moderation response expectations, rate limits, audit events and a safe suspension/reinstatement process before public launch.
- Schema and migration risk: introduce tables incrementally, back up data, test upgrades against existing records, and plan rollback before deployment.

## Explicit non-goals

No real payment processing, money custody, card data, hosting sponsorship type, automatic story rewriting, automatic entity approval, new dependencies, or database changes are included in this proposal.
