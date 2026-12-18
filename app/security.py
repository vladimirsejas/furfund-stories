from datetime import datetime, timedelta, timezone
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from passlib.context import CryptContext
from app.config import settings

password_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")
serializer = URLSafeTimedSerializer(settings.secret_key, salt="furfund-session")


def hash_password(password: str) -> str:
    return password_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return password_context.verify(password, password_hash)


def make_session_token(organization_id: int) -> str:
    return serializer.dumps({"organization_id": organization_id})


def read_session_token(token: str) -> int | None:
    try:
        data = serializer.loads(token, max_age=60 * 60 * 12)
        return int(data["organization_id"])
    except (BadSignature, SignatureExpired, KeyError, TypeError, ValueError):
        return None
