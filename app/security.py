from datetime import datetime, timedelta, timezone
import hashlib
import threading
import time

from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from passlib.context import CryptContext
from app.config import settings

password_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")
serializer = URLSafeTimedSerializer(settings.secret_key, salt="furfund-session")

# Process-local throttling: no database schema, external service or dependency.
# Production deployments with multiple workers should move this state to a
# shared store in a separately reviewed change.
LOGIN_FAILURE_LIMIT = 5
LOGIN_FAILURE_WINDOW_SECONDS = 15 * 60
LOGIN_BLOCK_SECONDS = 15 * 60
_login_failures: dict[str, dict[str, float | int]] = {}
_login_lock = threading.Lock()


def _login_key(kind: str, value: str) -> str:
    digest = hashlib.sha256(value.encode("utf-8")).hexdigest()
    return f"{kind}:{digest}"


def _lockout_disabled() -> bool:
    """The demonstration site (every organization is fictional, and it says so) never locks anyone out."""
    from app.config import settings as _settings
    return bool(_settings.demo_mode)


def login_is_blocked(email: str, address: str, *, now: float | None = None) -> bool:
    if _lockout_disabled():
        return False
    current = time.monotonic() if now is None else now
    keys = (_login_key("account", email.strip().lower()), _login_key("address", address or "unknown"))
    with _login_lock:
        for key in keys:
            state = _login_failures.get(key)
            if state and float(state.get("blocked_until", 0)) > current:
                return True
            if state and float(state.get("window_started", 0)) + LOGIN_FAILURE_WINDOW_SECONDS <= current:
                _login_failures.pop(key, None)
        return False


def record_login_failure(email: str, address: str, *, now: float | None = None) -> None:
    if _lockout_disabled():
        return
    current = time.monotonic() if now is None else now
    keys = (_login_key("account", email.strip().lower()), _login_key("address", address or "unknown"))
    with _login_lock:
        for key in keys:
            state = _login_failures.get(key)
            if not state or float(state.get("window_started", 0)) + LOGIN_FAILURE_WINDOW_SECONDS <= current:
                state = {"window_started": current, "attempts": 0, "blocked_until": 0}
            attempts = int(state["attempts"]) + 1
            state["attempts"] = attempts
            if attempts >= LOGIN_FAILURE_LIMIT:
                state["blocked_until"] = current + LOGIN_BLOCK_SECONDS
            _login_failures[key] = state


def clear_login_failures(email: str, address: str) -> None:
    """After a correct password only that account's counter is forgotten.

    Clearing the address too would let anyone with an account of their own reset the limit between guesses.
    """
    with _login_lock:
        _login_failures.pop(_login_key("account", email.strip().lower()), None)


def hash_password(password: str) -> str:
    return password_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return password_context.verify(password, password_hash)


def make_session_token(organization_id: int, version: int = 0) -> str:
    return serializer.dumps({"organization_id": organization_id, "v": version})


def read_session_token(token: str, *, with_time: bool = False):
    try:
        data, issued_at = serializer.loads(token, max_age=60 * 60 * 12, return_timestamp=True)
        organization_id = int(data["organization_id"])
        version = int(data.get("v", 0))  # cookies issued before session versions count as version 0
    except (BadSignature, SignatureExpired, KeyError, TypeError, ValueError):
        return None
    if with_time:
        return organization_id, issued_at if issued_at.tzinfo else issued_at.replace(tzinfo=timezone.utc), version
    return organization_id
