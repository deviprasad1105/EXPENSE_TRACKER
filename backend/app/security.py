from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from .config import settings

ALGORITHM = "HS256"
# Checked against when the username doesn't exist, so a wrong username takes as long as a wrong password
_DUMMY_HASH = bcrypt.hashpw(b"not-a-real-password", bcrypt.gensalt()).decode()


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str | None) -> bool:
    return bcrypt.checkpw(password.encode(), (password_hash or _DUMMY_HASH).encode()) and password_hash is not None


def is_app_request(request) -> bool:
    """Whether a request came from the phone app, which says so in X-Client ("android-app/1.11", "ios-app/1.11")."""
    client = (request.headers.get("x-client") or "") if request is not None else ""
    return client.startswith(("android-app/", "ios-app/"))


def create_access_token(user_id: int, token_version: int = 0, app: bool = False) -> str:
    """A session token. One for the phone app lasts much longer (JWT_APP_EXPIRE_MINUTES), like other phone apps."""
    now = datetime.now(timezone.utc)
    minutes = settings.jwt_app_expire_minutes if app else settings.jwt_expire_minutes
    payload = {"sub": str(user_id), "ver": token_version, "iat": now, "exp": now + timedelta(minutes=minutes)}
    if app:
        payload["app"] = 1
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


def decode_access_token(token: str) -> tuple[int, int, int, bool] | None:
    """(user id, token version, issued at as a Unix time, whether it is a phone-app session) of a valid token. A
    token whose version no longer matches the user's is revoked."""
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM])
        # A sign-in ticket (two-step code, new password after a temporary one) is never a session
        if payload.get("typ"):
            return None
        return int(payload["sub"]), int(payload.get("ver", 0)), int(payload.get("iat", 0)), bool(payload.get("app"))
    except (jwt.PyJWTError, KeyError, ValueError):
        return None


# Sign-in tickets: proof of one step of signing in, sent back with the next step
MFA_TICKET = "mfa"            # the password (or temporary password) was right; the authenticator code comes next
EMAIL_CODE_TICKET = "mail"     # the earlier steps passed; the code emailed for this sign-in comes next (admin setting)
NEW_PASSWORD_TICKET = "newpw"  # signed in with a temporary password: a new password must be chosen next


def create_ticket(kind: str, user_id: int, token_version: int, minutes: int, **extra) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user_id), "ver": token_version, "typ": kind, "iat": now, "exp": now + timedelta(minutes=minutes), **extra}
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


def decode_ticket(token: str, kind: str) -> dict | None:
    """The ticket's claims ("sub" and "ver" as ints), or None if it is invalid, expired or of another kind."""
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM])
        if payload.get("typ") != kind:
            return None
        payload["sub"], payload["ver"] = int(payload["sub"]), int(payload.get("ver", 0))
        return payload
    except (jwt.PyJWTError, KeyError, ValueError):
        return None
