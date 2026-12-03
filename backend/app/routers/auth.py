import hashlib
import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import ORG_LOCKED_MESSAGE, accessible_users, can_write, get_current_user
from ..models import (
    OTP_LOGIN,
    OTP_SIGNUP,
    ROLE_ADMIN,
    STATUS_APPROVED,
    STATUS_PENDING,
    STATUS_REJECTED,
    EmailOtp,
    Notification,
    PasswordReset,
    User,
)
from ..ratelimit import RateLimiter
from ..schemas import (
    AccessibleUser,
    EmailCodeLoginIn,
    EmailCodeResendIn,
    ForgotPasswordIn,
    LoginOut,
    MfaLoginIn,
    OtpSentOut,
    RegisterIn,
    ResendSignupOtpIn,
    SecurityPolicy,
    NewPasswordIn,
    TokenOut,
    UserOut,
    VerifyEmailIn,
)
from ..security import (
    EMAIL_CODE_TICKET, MFA_TICKET, NEW_PASSWORD_TICKET, create_access_token, create_ticket, decode_ticket, hash_password, is_app_request, verify_password,
)
from ..services import mfa, otp
from ..services import security_policy as policy
from ..services.mailer import send_email
from ..timeutil import now_local
from .profile import account_exists

router = APIRouter(prefix="/api/auth", tags=["auth"])

login_limiter = RateLimiter(settings.login_ip_max_attempts, 60)
# Registration and forgot-password send notifications and emails, so they get a tighter per-IP limit
public_form_limiter = RateLimiter(5, 60)


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def find_by_login(db: Session, identifier: str) -> User | None:
    """The account a sign-in name refers to: its username, or its email address (any letter case).

    Usernames can't contain '@', so a name with '@' is always an email.
    """
    name = (identifier or "").strip()
    if not name:
        return None
    if "@" in name:
        return db.scalar(select(User).where(func.lower(User.email) == name.lower()).order_by(User.id).limit(1))
    return db.scalar(select(User).where(User.username == name))


VERIFY_EMAIL_MESSAGE = "Confirm your email first: enter the code we emailed you. You can ask for a new code."


def _drop_stale_unverified(db: Session, username: str, email: str) -> None:
    """A sign-up whose email was never confirmed doesn't hold its username or email forever: once its code has
    expired, registering again with that username or email replaces it."""
    stale = db.scalars(
        select(User).where(
            User.status == STATUS_PENDING,
            User.email_verified.is_(False),
            or_(func.lower(User.username) == username.lower(), func.lower(User.email) == email.strip().lower()),
        )
    ).all()
    for u in stale:
        if not _has_live_code(db, u.id):
            db.execute(delete(EmailOtp).where(EmailOtp.user_id == u.id))
            db.delete(u)
    db.flush()


def _has_live_code(db: Session, user_id: int) -> bool:
    stmt = select(EmailOtp.id).where(
        EmailOtp.user_id == user_id, EmailOtp.used_at.is_(None), EmailOtp.expires_at > now_local()
    )
    return db.scalar(stmt.limit(1)) is not None


@router.post("/register", status_code=201, response_model=OtpSentOut)
def register(data: RegisterIn, request: Request, db: Session = Depends(get_db)):
    """Create a PENDING, unverified account and email it a code. Admins hear about it only once the code is entered."""
    if not public_form_limiter.hit(f"register:{_client_ip(request)}"):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests. Wait a minute and try again.")
    _drop_stale_unverified(db, data.username, data.email)
    if account_exists(db, data.username, data.email):
        raise HTTPException(status.HTTP_409_CONFLICT, "Username or email already registered")

    manager_id = None
    if data.manager_username:
        manager = db.scalar(select(User).where(User.username == data.manager_username))
        if not manager or manager.status != STATUS_APPROVED:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Manager user not found")
        manager_id = manager.id

    user = User(
        username=data.username,
        email=data.email,
        full_name=data.full_name,
        password_hash=hash_password(data.password),
        status=STATUS_PENDING,
        email_verified=False,
        manager_id=manager_id,
    )
    db.add(user)
    db.flush()
    expires, sent = otp.issue(db, user, OTP_SIGNUP)
    message = (
        f"We emailed a code to {user.email}. Enter it to confirm your email."
        if sent
        else "Your account was created, but we couldn't send the code email. Use 'Send a new code'."
    )
    return OtpSentOut(message=message, expires_at=expires, expires_in_seconds=otp.seconds_left(expires), email_sent=sent)


def _unverified_signup(db: Session, username: str) -> User:
    user = find_by_login(db, username)
    if not user or user.status != STATUS_PENDING or user.email_verified:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "There is no sign-up waiting for an email code under that username or email")
    return user


@router.post("/verify-email")
def verify_email(data: VerifyEmailIn, request: Request, db: Session = Depends(get_db)):
    if not login_limiter.hit(f"verify:{_client_ip(request)}"):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts. Wait a minute and try again.")
    user = _unverified_signup(db, data.username)
    otp.consume(db, user, OTP_SIGNUP, data.code)
    user.email_verified = True
    for admin_id in db.scalars(select(User.id).where(User.role == ROLE_ADMIN)):
        db.add(Notification(user_id=admin_id, kind="APPROVAL", message=approval_message(user.username)))
    db.commit()
    from .recover import offer_for_new_signup  # recover imports this module

    # The code proved this person reads the email, so they may hear that a deleted account used it, and choose
    # whether to bring it back or erase it
    return {
        "message": "Email confirmed. An admin must now approve your account before you can sign in.",
        "deleted_account": offer_for_new_signup(db, user),
    }


def approval_message(username: str) -> str:
    return f"New user '{username}' is waiting for approval"


@router.post("/resend-email-code", response_model=OtpSentOut)
def resend_email_code(data: ResendSignupOtpIn, request: Request, db: Session = Depends(get_db)):
    if not public_form_limiter.hit(f"resend:{_client_ip(request)}"):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests. Wait a minute and try again.")
    user = _unverified_signup(db, data.username)
    wait = otp.resend_wait_seconds(db, user.id, OTP_SIGNUP)
    if wait:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, f"Wait {wait} second(s) before asking for another code.")
    expires, sent = otp.issue(db, user, OTP_SIGNUP)
    otp.require_sent(sent)
    return OtpSentOut(message=f"We emailed a new code to {user.email}.", expires_at=expires, expires_in_seconds=otp.seconds_left(expires))


def _check_not_blocked(user: User | None) -> None:
    now = now_local()
    if user and user.login_blocked_until and user.login_blocked_until > now:
        minutes = max(1, -(-int((user.login_blocked_until - now).total_seconds()) // 60))
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"Too many wrong passwords or codes for this account. Try again in {minutes} minute(s) or reset your password.",
        )


def _check_can_sign_in(user: User) -> None:
    """Refuse accounts that can't sign in right now (checked after the password, so it reveals nothing to others)."""
    if user.status == STATUS_PENDING and not user.email_verified:
        raise HTTPException(status.HTTP_403_FORBIDDEN, VERIFY_EMAIL_MESSAGE)
    if user.status == STATUS_PENDING:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your account is waiting for admin approval")
    if user.status == STATUS_REJECTED:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your registration was rejected by the admin")
    if user.is_locked:
        reason = f" Reason: {user.lock_reason}" if user.lock_reason else ""
        raise HTTPException(status.HTTP_403_FORBIDDEN, f"Your account has been locked by an administrator.{reason}")
    if user.org_locked:
        raise HTTPException(status.HTTP_403_FORBIDDEN, ORG_LOCKED_MESSAGE)


def _signed_in(db: Session, user: User, request: Request | None, how: str = "Password") -> LoginOut:
    if user.failed_logins or user.login_blocked_until:
        user.failed_logins, user.login_blocked_until = 0, None
    # Signing in with the password also clears wrong passcodes (that is how a forgotten passcode is got past)
    user.passcode_failures = 0
    policy.record_login(db, user, request, ok=True, detail=how)
    db.commit()
    return LoginOut(access_token=create_access_token(user.id, user.token_version, app=is_app_request(request)))


def _active_temp_password(db: Session, user: User) -> PasswordReset | None:
    """The temporary password from 'Forgot password?' that still works (only the newest one does)."""
    return db.scalar(
        select(PasswordReset)
        .where(PasswordReset.user_id == user.id, PasswordReset.used_at.is_(None), PasswordReset.expires_at > now_local())
        .order_by(PasswordReset.created_at.desc(), PasswordReset.id.desc())
        .limit(1)
    )


def _expire_temp_passwords(db: Session, user: User) -> None:
    now = now_local()
    db.execute(
        update(PasswordReset)
        .where(PasswordReset.user_id == user.id, PasswordReset.used_at.is_(None), PasswordReset.expires_at > now)
        .values(expires_at=now)
    )


def _after_password(db: Session, user: User, request: Request, reset: PasswordReset | None = None) -> LoginOut:
    """The password step passed. Next comes the authenticator code (two-step sign-in on), then a new password (when
    a temporary password was used) or the emailed code (when the admin turned that on), else a session."""
    rid = {"rid": reset.id} if reset else {}
    if user.mfa_enabled:
        db.commit()
        return LoginOut(mfa_required=True, mfa_token=create_ticket(MFA_TICKET, user.id, user.token_version, settings.mfa_login_minutes, **rid))
    return _after_code(db, user, reset, request)


def _email_code_step(db: Session, user: User) -> LoginOut:
    """Email a sign-in code (older ones stop working) and return the ticket to send back with it."""
    expires, sent = otp.issue(db, user, OTP_LOGIN)
    otp.require_sent(sent)
    minutes = otp.minutes_for(db, OTP_LOGIN) + 1
    return LoginOut(
        email_code_required=True, email_hint=policy.mask_email(user.email), expires_in_seconds=otp.seconds_left(expires),
        email_token=create_ticket(EMAIL_CODE_TICKET, user.id, user.token_version, minutes),
    )


def _after_code(db: Session, user: User, reset: PasswordReset | None, request: Request | None,
                how: str = "Password") -> LoginOut:
    if reset:
        # The temporary password came by email, so it already proves the address: no emailed code on top
        db.commit()
        return LoginOut(
            password_change_required=True,
            password_token=create_ticket(NEW_PASSWORD_TICKET, user.id, user.token_version, NEW_PASSWORD_MINUTES, rid=reset.id),
        )
    if policy.login_email_otp(db):
        return _email_code_step(db, user)
    return _signed_in(db, user, request, how)


def _reset_from_ticket(db: Session, user: User, ticket: dict) -> PasswordReset | None:
    """The temporary password a ticket was issued for, if it still works."""
    reset = db.get(PasswordReset, ticket.get("rid")) if ticket.get("rid") else None
    if not reset or reset.user_id != user.id or reset.used_at or reset.expires_at <= now_local():
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Your temporary password has expired. Use 'Forgot password?' to get a new one.")
    return reset


@router.post("/login", response_model=LoginOut)
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """Sign in with the password, or with a temporary password from 'Forgot password?'.

    - Two-step sign-in on: the response has only `mfa_token`; send it with the code to /login/mfa.
    - Temporary password: the response (after the code, if two-step is on) has only `password_token`; send it with
      the new password to /login/new-password. Signing in with the old password instead makes the temporary one expire.
    """
    if not login_limiter.hit(_client_ip(request)):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many sign-in attempts. Wait a minute and try again.")
    # The form field is called 'username' (OAuth2), but it takes the username or the email address
    user = find_by_login(db, form.username)
    _check_not_blocked(user)
    if verify_password(form.password, user.password_hash if user else None):
        _check_can_sign_in(user)
        # They remembered it: a temporary password sent meanwhile stops working
        _expire_temp_passwords(db, user)
        return _after_password(db, user, request)
    reset = _active_temp_password(db, user) if user else None
    if reset and verify_password(form.password, reset.temp_password_hash):
        _check_can_sign_in(user)
        return _after_password(db, user, request, reset)
    if user:
        _record_failed_login(db, user, request, "Wrong password")
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid username/email or password")


@router.post("/login/mfa", response_model=LoginOut)
def login_mfa(data: MfaLoginIn, request: Request, db: Session = Depends(get_db)):
    """Second step: the code from the authenticator app (or a recovery code). Wrong codes count like wrong passwords."""
    if not login_limiter.hit(f"mfa:{_client_ip(request)}"):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts. Wait a minute and try again.")
    ticket = decode_ticket(data.mfa_token, MFA_TICKET)
    user = db.get(User, ticket["sub"]) if ticket else None
    if not user or user.token_version != ticket["ver"] or not user.mfa_enabled:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "This sign-in has expired. Enter your password again.")
    _check_not_blocked(user)
    _check_can_sign_in(user)
    reset = _reset_from_ticket(db, user, ticket) if ticket.get("rid") else None
    used = mfa.verify(user, data.code)
    if not used:
        _record_failed_login(db, user, request, "Wrong authenticator code")
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "The code is incorrect. Check that your phone's time is set automatically.")
    if used == "RECOVERY":
        left = mfa.recovery_left(user)
        db.add(Notification(user_id=user.id, kind="SECURITY", message=(
            f"A recovery code was used to sign in (from {_client_ip(request)}). {left} recovery code(s) left. "
            "If this wasn't you, change your password and make new recovery codes in Settings → Security.")))
    return _after_code(db, user, reset, request, "Password + authenticator")


def _email_ticket_user(db: Session, token: str) -> User:
    ticket = decode_ticket(token, EMAIL_CODE_TICKET)
    user = db.get(User, ticket["sub"]) if ticket else None
    if not user or user.token_version != ticket["ver"]:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "This sign-in has expired. Enter your password again.")
    _check_not_blocked(user)
    _check_can_sign_in(user)
    return user


@router.post("/login/email-code", response_model=LoginOut)
def login_email_code(data: EmailCodeLoginIn, request: Request, db: Session = Depends(get_db)):
    """Last step while the admin has "email code at sign-in" on: the code emailed after the password."""
    if not login_limiter.hit(f"mail:{_client_ip(request)}"):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts. Wait a minute and try again.")
    user = _email_ticket_user(db, data.email_token)
    try:
        otp.consume(db, user, OTP_LOGIN, data.code)
    except HTTPException:
        _record_failed_login(db, user, request, "Wrong email code")
        raise
    return _signed_in(db, user, request, "Password + email code")


@router.post("/login/email-code/resend", response_model=LoginOut)
def resend_login_email_code(data: EmailCodeResendIn, request: Request, db: Session = Depends(get_db)):
    if not public_form_limiter.hit(f"mail-resend:{_client_ip(request)}"):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests. Wait a minute and try again.")
    user = _email_ticket_user(db, data.email_token)
    wait = otp.resend_wait_seconds(db, user.id, OTP_LOGIN)
    if wait:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, f"Wait {wait} second(s) before asking for another code.")
    return _email_code_step(db, user)


@router.get("/security-policy", response_model=SecurityPolicy)
def security_policy(db: Session = Depends(get_db)):
    """The sign-in rules the admin has turned on (the app needs to know whether to ask for a passcode)."""
    return SecurityPolicy(**policy.policy(db))


@router.post("/login/new-password", response_model=LoginOut)
def login_new_password(data: NewPasswordIn, request: Request, db: Session = Depends(get_db)):
    """Last step after signing in with a temporary password: choose a new password. Signs out every other device."""
    ticket = decode_ticket(data.password_token, NEW_PASSWORD_TICKET)
    user = db.get(User, ticket["sub"]) if ticket else None
    if not user or user.token_version != ticket["ver"]:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "This sign-in has expired. Sign in again with your temporary password.")
    reset = _reset_from_ticket(db, user, ticket)
    _check_can_sign_in(user)
    if verify_password(data.new_password, reset.temp_password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Choose a new password, not the temporary one")
    user.password_hash = hash_password(data.new_password)
    user.token_version += 1
    reset.used_at = now_local()
    _expire_temp_passwords(db, user)
    db.add(Notification(user_id=user.id, kind="SECURITY", message="Your password was changed after signing in with a temporary password."))
    out = _signed_in(db, user, request, "Temporary password")
    send_email(
        user.email,
        "Expense Tracker: your password was changed",
        f"Hi {user.full_name},\n\nThe password for '{user.username}' was just changed after signing in with a temporary "
        "password. You've been signed out on your other devices.\n"
        "If this wasn't you, contact your administrator immediately.\n",
    )
    return out


def _record_failed_login(db: Session, user: User, request: Request, detail: str):
    policy.record_login(db, user, request, ok=False, detail=detail)
    user.failed_logins += 1
    if user.failed_logins >= settings.login_max_failures:
        user.failed_logins = 0
        user.login_blocked_until = now_local() + timedelta(minutes=settings.login_lock_minutes)
        db.add(
            Notification(
                user_id=user.id,
                kind="SECURITY",
                message=f"Sign-in was blocked for {settings.login_lock_minutes} minutes after "
                f"{settings.login_max_failures} wrong passwords or codes (from {_client_ip(request)}). "
                "If this wasn't you, change your password.",
            )
        )
    db.commit()


@router.post("/logout-all", response_model=TokenOut)
def logout_everywhere(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Revoke every token of the caller (all devices). Returns a fresh token for the current device."""
    user.token_version += 1
    db.commit()
    return TokenOut(access_token=create_access_token(user.id, user.token_version, app=is_app_request(request)))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.get("/accessible-users", response_model=list[AccessibleUser])
def list_accessible_users(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Users whose data the caller can view (self, their whole team, users who shared with them; everyone for admin)."""
    return [
        AccessibleUser(
            id=u.id,
            username=u.username,
            full_name=u.full_name,
            access=level,
            writable=can_write(level),
            avatar_updated_at=u.avatar_updated_at,
        )
        for u, level in accessible_users(db, user)
    ]


# ---------- forgot password ----------
FORGOT_MESSAGE = (
    "If an account matches that username or email, we've emailed its owner a temporary password. "
    "Sign in with it within 1 hour, then choose a new password."
)
_TEMP_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"
# How long the "choose a new password" step may take after signing in with a temporary password
NEW_PASSWORD_MINUTES = 15


@router.post("/forgot-password")
def forgot_password(data: ForgotPasswordIn, request: Request, db: Session = Depends(get_db)):
    """Email a temporary password (no link). It signs in once, within RESET_TOKEN_MINUTES, and then a new password must
    be chosen. Signing in with the old password instead makes it expire.

    `username` takes the username or the account's email address.
    The response is the same whether or not the account exists, so it can't be used to discover accounts.
    At most RESET_MAX_PER_WINDOW resets are issued per RESET_WINDOW_DAYS. Past that, the owner is told by email.
    """
    if not public_form_limiter.hit(f"forgot:{_client_ip(request)}"):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests. Wait a minute and try again.")
    user = find_by_login(db, data.username)
    if not user or user.status != STATUS_APPROVED or user.is_locked or user.org_locked:
        return {"message": FORGOT_MESSAGE}

    now = now_local()
    window_start = now - timedelta(days=settings.reset_window_days)
    recent = db.scalars(
        select(PasswordReset.created_at)
        .where(PasswordReset.user_id == user.id, PasswordReset.created_at >= window_start)
        .order_by(PasswordReset.created_at)
    ).all()
    if len(recent) >= settings.reset_max_per_window:
        next_allowed = recent[0] + timedelta(days=settings.reset_window_days)
        send_email(
            user.email,
            "Expense Tracker: password reset limit reached",
            f"Hi {user.full_name},\n\nSomeone asked to reset the password for '{user.username}', but the limit of "
            f"{settings.reset_max_per_window} password resets in {settings.reset_window_days} days has been reached.\n"
            f"You can request another reset after {next_allowed:%d %b %Y %H:%M}, or ask an administrator to reset it.\n\n"
            "If this wasn't you, you can ignore this email. Your password has not changed.\n",
        )
        return {"message": FORGOT_MESSAGE}

    # Only the newest temporary password works
    _expire_temp_passwords(db, user)
    temp_password = "".join(secrets.choice(_TEMP_ALPHABET) for _ in range(10))
    expires = now + timedelta(minutes=settings.reset_token_minutes)
    db.add(
        PasswordReset(
            user_id=user.id,
            # Kept for the table's unique key; links are no longer sent
            token_hash=hashlib.sha256(secrets.token_bytes(32)).hexdigest(),
            temp_password_hash=hash_password(temp_password),
            created_at=now,
            expires_at=expires,
            requested_ip=request.client.host if request.client else None,
        )
    )
    db.commit()

    left = settings.reset_max_per_window - len(recent) - 1
    send_email(
        user.email,
        "Expense Tracker: your temporary password",
        f"Hi {user.full_name},\n\n"
        f"We received a request to reset the password for '{user.username}'.\n\n"
        f"Temporary password: {temp_password}\n\n"
        "Sign in to Expense Tracker (on the website or in the app) with your username or email and this temporary "
        "password. You'll then choose a new password.\n\n"
        f"It works once, until {expires:%d %b %Y %H:%M}.\n"
        "Remembered your password? Just sign in with it as usual: the temporary password then stops working.\n"
        f"You can request {left} more reset(s) in the next {settings.reset_window_days} days.\n\n"
        "If you didn't ask for this, ignore this email. Your current password still works.\n",
    )
    return {"message": FORGOT_MESSAGE}
