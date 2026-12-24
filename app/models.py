from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import Column, DDL, LargeBinary, event
from sqlmodel import SQLModel, Field


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Organization(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    slug: str = Field(index=True, unique=True, max_length=80)
    name: str = Field(max_length=160)
    description: str = Field(default="", max_length=2000)
    city: str = Field(max_length=120)
    country: str = Field(max_length=120)
    email: str = Field(index=True, unique=True, max_length=254)
    password_hash: str
    legal_name: str = Field(default="", max_length=160)
    country_code: str = Field(default="XX", max_length=2)
    registration_number: str = Field(default="", max_length=64)
    registry_name: str = Field(default="", max_length=160)
    registry_url: str = Field(default="", max_length=300)
    bank_display_name: str = Field(default="", max_length=160)
    payment_info: str = Field(default="", max_length=1000)
    registration_kind: str = Field(default="registered", max_length=12)  # registered | independent
    reference_url: str = Field(default="", max_length=300)
    reference_note: str = Field(default="", max_length=500)
    contact_website: str = Field(default="", max_length=200)
    contact_address: str = Field(default="", max_length=300)
    contact_address_public: bool = Field(default=False)  # the address stays hidden unless the organization ticks the box
    status: str = Field(default="pending", max_length=20, index=True)
    verification_level: str = Field(default="informed", max_length=20)
    checked_at: Optional[datetime] = Field(default=None)
    created_at: datetime = Field(default_factory=utcnow)
    # Raised on logout and on password change: cookies carrying an older number are refused.
    session_version: int = Field(default=0, sa_column_kwargs={"server_default": "0"})


class AuditEvent(SQLModel, table=True):
    __tablename__ = "audit_event"

    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utcnow, index=True)
    organization_id: int = Field(foreign_key="organization.id", index=True)
    actor_email: str = Field(default="", max_length=254)
    action: str = Field(max_length=40)
    detail: str = Field(default="", max_length=2000)


class Animal(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    organization_id: int = Field(foreign_key="organization.id", index=True)
    slug: str = Field(index=True, unique=True, max_length=100)
    name: str = Field(max_length=100)
    species: str = Field(max_length=40)
    photo_path: str = Field(default="/static/images/mel.svg", max_length=500)
    # Optional facts, codes as used by the experimental estimate. None means not informed.
    age_months: Optional[int] = Field(default=None)
    sex: Optional[int] = Field(default=None)  # 1 male, 2 female, 3 mixed/group
    size: Optional[int] = Field(default=None)  # 1 small .. 4 extra large
    fur_length: Optional[int] = Field(default=None)  # 1 short, 2 medium, 3 long
    vaccinated: Optional[int] = Field(default=None)  # 1 yes, 2 no, 3 not sure
    dewormed: Optional[int] = Field(default=None)
    sterilized: Optional[int] = Field(default=None)
    health: Optional[int] = Field(default=None)  # 1 healthy, 2 minor injury, 3 serious injury
    mixed_breed: Optional[bool] = Field(default=None)
    description: str = Field(default="", max_length=1000)
    created_at: datetime = Field(default_factory=utcnow)


class Story(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    organization_id: int = Field(foreign_key="organization.id", index=True)
    animal_id: int = Field(foreign_key="animal.id", index=True, unique=True)
    slug: str = Field(index=True, unique=True, max_length=120)
    title: str = Field(max_length=180)
    body: str = Field(max_length=10000)
    published: bool = Field(default=False, index=True)
    published_at: Optional[datetime] = Field(default=None)
    created_at: datetime = Field(default_factory=utcnow)


class StoryUpdate(SQLModel, table=True):
    """Append-only organization update attached to an animal story."""

    __tablename__ = "story_update"

    id: Optional[int] = Field(default=None, primary_key=True)
    story_id: int = Field(foreign_key="story.id", index=True)
    organization_id: int = Field(foreign_key="organization.id", index=True)
    body: str = Field(min_length=1, max_length=5000)
    created_at: datetime = Field(default_factory=utcnow, index=True)


class DonorReport(SQLModel, table=True):
    __tablename__ = "donor_report"
    id: Optional[int] = Field(default=None, primary_key=True)
    organization_id: int = Field(foreign_key="organization.id", index=True)
    story_id: int = Field(foreign_key="story.id", index=True)
    reason: str = Field(max_length=30, index=True)
    note: str = Field(default="", max_length=500)
    client_hash: str = Field(max_length=64, index=True)
    created_at: datetime = Field(default_factory=utcnow, index=True)
    archived_at: Optional[datetime] = Field(default=None)


class Sponsorship(SQLModel, table=True):
    """A non-monetary support commitment. The management token is stored only as a hash."""

    __tablename__ = "sponsorship"

    id: Optional[int] = Field(default=None, primary_key=True)
    organization_id: int = Field(foreign_key="organization.id", index=True)
    animal_id: int = Field(foreign_key="animal.id", index=True)
    help_type: str = Field(max_length=30)
    public_name: str = Field(max_length=40)
    token_hash: str = Field(index=True, unique=True, max_length=64)
    requester_hash: str = Field(index=True, max_length=64)
    status: str = Field(default="declared", index=True, max_length=20)
    created_at: datetime = Field(default_factory=utcnow, index=True)
    confirmed_at: Optional[datetime] = Field(default=None)
    withdrawn_at: Optional[datetime] = Field(default=None)


class SponsorshipRating(SQLModel, table=True):
    """One immutable rating per sponsorship; the author may withdraw it with its support."""

    __tablename__ = "sponsorship_rating"

    id: Optional[int] = Field(default=None, primary_key=True)
    sponsorship_id: int = Field(foreign_key="sponsorship.id", unique=True, index=True)
    stars: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=1000)
    is_public: bool = Field(default=True)
    created_at: datetime = Field(default_factory=utcnow)
    withdrawn_at: Optional[datetime] = Field(default=None)
    # visible | hidden_by_entity | hidden_by_operator. Hiding a comment never touches the stars.
    comment_visibility: str = Field(default="visible", max_length=20)


class SponsorshipReply(SQLModel, table=True):
    """A single public organization reply to a rating."""

    __tablename__ = "sponsorship_reply"

    id: Optional[int] = Field(default=None, primary_key=True)
    rating_id: int = Field(foreign_key="sponsorship_rating.id", unique=True, index=True)
    organization_id: int = Field(foreign_key="organization.id", index=True)
    body: str = Field(max_length=1000)
    created_at: datetime = Field(default_factory=utcnow)



# Stars are a permanent record: nobody may delete a rating or change its stars or its sponsorship.
# The author may only withdraw their own rating (withdrawn_at) and a comment may be hidden (comment_visibility).
# SQLite enforces this in the database; other databases need an equivalent rule (see docs/SPONSORSHIP_AND_FEEDBACK.md).
RATING_PROTECTION_SQL = (
    "CREATE TRIGGER IF NOT EXISTS sponsorship_rating_no_delete BEFORE DELETE ON sponsorship_rating "
    "BEGIN SELECT RAISE(ABORT, 'ratings cannot be deleted'); END",
    "CREATE TRIGGER IF NOT EXISTS sponsorship_rating_no_star_change BEFORE UPDATE OF stars, sponsorship_id ON sponsorship_rating "
    "BEGIN SELECT RAISE(ABORT, 'stars and sponsorship of a rating cannot be changed'); END",
)
for _statement in RATING_PROTECTION_SQL:
    event.listen(SponsorshipRating.__table__, "after_create", DDL(_statement).execute_if(dialect="sqlite"))


class OrganizationProof(SQLModel, table=True):
    """A positive proof the entity informs about itself: only a link, never an uploaded document."""

    __tablename__ = "organization_proof"

    id: Optional[int] = Field(default=None, primary_key=True)
    organization_id: int = Field(foreign_key="organization.id", index=True)
    kind: str = Field(max_length=40)
    label: str = Field(max_length=80)
    url: str = Field(max_length=300)
    note: str = Field(default="", max_length=200)
    created_at: datetime = Field(default_factory=utcnow)


class AdoptionEstimate(SQLModel, table=True):
    """Kept apart from the animal's own data: one row per calculation."""

    __tablename__ = "adoption_estimate"

    id: Optional[int] = Field(default=None, primary_key=True)
    animal_id: int = Field(foreign_key="animal.id", index=True)
    model_version: str = Field(max_length=80)
    score: float
    inputs: str = Field(max_length=1000)
    created_at: datetime = Field(default_factory=utcnow)


class StoredFile(SQLModel, table=True):
    """Copy of every uploaded photo kept in the database, so photos survive hosts whose disk is erased on restart."""

    __tablename__ = "stored_file"

    name: str = Field(primary_key=True, max_length=120)
    content: bytes = Field(sa_column=Column(LargeBinary, nullable=False))
    created_at: datetime = Field(default_factory=utcnow)
