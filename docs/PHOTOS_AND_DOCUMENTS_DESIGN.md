# Photos and documents — storage and security design

**Status:** design proposal only. This stage adds no application code, database tables, Alembic revisions, or upload routes. Existing animal-photo behavior remains unchanged until a separately reviewed implementation.

## Goals and visibility

Each organization manages media belonging to its own animals and stories. Cross-organization access, unsafe content delivery, path traversal, and accidental publication of private records must be prevented.

Animal photos may be public only when an organization intentionally attaches them to a published story and confirms it has permission to publish them. Documents are private by default. Registration evidence, receipts, identity material, and other supporting documents must never be exposed through a public uploads directory. A public URL is not an authorization mechanism for private documents.

The feature must not introduce payment collection or require supporters to upload financial documents.

## Proposed file types and limits

### Public animal photos

Keep the existing accepted formats: JPEG, PNG, and WebP. Reject SVG, GIF, TIFF, HEIC, and files whose decoded format does not match the accepted set.

- Maximum upload size: 5 MiB.
- Maximum decoded pixel count: 25 million.
- Width and height must both be positive.
- Reject empty, truncated, malformed, and decompression-bomb images.
- Do not trust the browser-supplied MIME type or filename extension.

### Private documents

For the first implementation, accept PDF only. Do not accept office macro formats, HTML, SVG, executable files, archives, or arbitrary binary content.

- Proposed maximum upload size: 10 MiB.
- Proposed maximum: 20 pages.
- Reject encrypted/password-protected PDFs until a supported workflow exists.
- Validate the PDF signature and parse the complete document with a maintained parser; a filename or MIME header alone is insufficient.
- Reject malformed, truncated, oversized, or structurally suspicious files.

The 10 MiB and 20-page limits are proposals to validate against real organization needs before implementation.

## Validation and processing

Validation must happen server-side and fail closed.

1. Stream the request into a bounded buffer or quarantine location; stop reading once the configured limit is exceeded.
2. Validate the actual file structure, not only the extension or declared MIME type.
3. Generate a random storage key. Never use a user-supplied path as a filesystem path.
4. For images, decode and re-encode to an allowed format. Strip EXIF, GPS, comments, embedded thumbnails, and other unnecessary metadata. Apply safe orientation before removing metadata.
5. For PDFs, do not execute embedded scripts, launch actions, attachments, or external references. Reject unsupported active content where the parser can identify it.
6. Compute a SHA-256 digest for integrity and duplicate diagnostics. Do not expose the digest as a public identifier.
7. Keep uploads quarantined until validation succeeds. Failed uploads must not be served and must be cleaned up.
8. Add malware scanning at the deployment boundary before documents become available to operators. If scanning is unavailable or errors, private documents remain unavailable rather than being silently approved.

Parsing alone must not be described as proof that a document is harmless.

## Storage layout

Use separate storage roots:

- Public, processed images: a dedicated public media directory served through a controlled media route or static mount.
- Private documents and unprocessed/quarantined uploads: a directory outside every static mount and outside the web root.

Use random opaque storage keys, not organization names, animal names, emails, original filenames, or sequential IDs. Resolve paths from a trusted configured root and verify the resolved path remains inside that root.

Production must use persistent storage with access controls and backups. Ephemeral container filesystems are not suitable for user documents. The storage adapter should allow a later move to private object storage without changing authorization rules.

## Ownership and access control

Every file must have a server-side owner organization.

- An organization can upload, list, replace, or remove only files owned by that organization.
- An animal attachment must match both the animal ID and authenticated organization ID.
- A story attachment must match the story's organization ID and the animal's organization ID.
- Operators may access private documents only through an explicitly authorized operator workflow, with an audit event.
- Public visitors may receive only processed images explicitly marked public and attached to a published record.
- Private documents must be delivered by an authenticated endpoint that checks ownership on every request. Never return a raw storage path.
- Guessing an ID, changing a URL, or supplying another organization's ID must not bypass authorization.

All mutations require CSRF protection. File reads must validate the session and resource ownership.

## Metadata model proposal (not implemented)

A future file record should contain only operational metadata: opaque record ID; organization ID; optional animal and story IDs; media category (animal photo or private document); visibility (public or private); generated storage key; validated media type and byte size; SHA-256 digest; sanitized display filename only when needed; uploader account ID; creation and removal timestamps; validation/scanning state.

Do not store raw client IP addresses, unnecessary EXIF/GPS data, or extracted document text. Original filenames must not be part of storage paths.

The exact SQLModel fields, retention policy, and Alembic revision require a separate implementation review. No schema change is made here.

## Display and download behavior

Public animal photos should be resized to practical display variants and served with the validated media type, X-Content-Type-Options: nosniff, and safe cache headers. Do not inline private documents in public pages.

Private document downloads should use an authenticated response with Content-Disposition: attachment, a sanitized display filename, X-Content-Type-Options: nosniff, restrictive cache policy such as private/no-store, validated media type, and no filesystem path in the response.

Avoid rendering user-provided HTML or SVG. A private document must not become public merely because its record is linked from a public story.

## Privacy, consent, retention, and audit

Organizations must confirm they have the right to publish each public photo. Incidental identifying details such as a person, address, vehicle plate, or document number should be removed or obscured when not needed for the animal's story.

Private documents need a documented purpose, access history, and retention period. The default should be deletion when the purpose ends or the organization account is removed, subject to applicable legal retention requirements. Deletion must remove the database reference and stored object; backup expiry must be documented.

Record audit events for private document access, upload, replacement, and deletion. Audit entries should identify the acting account, organization, file record, action, and timestamp, but must not copy document contents or secrets.

## Required test matrix before implementation

### Validation
- Valid JPEG, PNG, WebP, and valid PDF.
- Extension/MIME/signature mismatches.
- Empty, truncated, malformed, and oversized files.
- Image pixel limit and decompression-bomb cases.
- Encrypted and malformed PDFs.
- SVG, HTML, executable, archive, and macro-enabled file rejection.
- EXIF/GPS removal and image re-encoding.
- Random storage key generation and path traversal attempts.

### Authorization and privacy
- Organization A cannot list, replace, delete, or download Organization B's files.
- Animal and story ownership must match the authenticated organization.
- Anonymous users cannot download private documents.
- Public pages expose only explicitly public processed images.
- Changing a record ID or storage key does not grant access.
- CSRF is required for upload, replacement, and deletion.
- Private responses have attachment and no-store headers.
- Logs and errors do not disclose paths, tokens, or document contents.

### Reliability
- Failed validation leaves no publicly served object.
- Interrupted uploads do not create active records.
- Storage errors fail safely.
- File deletion and database state remain consistent.
- Backup restoration preserves private/public separation and ownership.

## Decisions required before implementation

The proposed private-document formats and limits must be confirmed against actual organization workflows. The deployment must select persistent private storage and a malware-scanning approach. Retention periods and operator access policy must be approved before adding the metadata model or migration.

Until those decisions are reviewed, the existing photo implementation is the only supported upload flow.
