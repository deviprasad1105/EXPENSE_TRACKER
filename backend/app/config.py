import os
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic_settings import BaseSettings, SettingsConfigDict


DEFAULT_JWT_SECRET = "change-me"
DEFAULT_ADMIN_PASSWORD = "admin123"
# Query parameters some providers add to connection URLs that libpq does not understand
_NON_LIBPQ_PARAMS = {"supa", "pgbouncer"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # "production" refuses to start with default secrets, hides the API docs and sends HSTS
    environment: str = "development"

    database_url: str = "postgresql+psycopg://dev_dr_expense:YOUR_PASSWORD@localhost:5445/dev_dr_expense"

    jwt_secret: str = DEFAULT_JWT_SECRET
    # Encrypts authenticator-app secrets (two-step sign-in). Empty: derived from JWT_SECRET. Changing it (or
    # JWT_SECRET while this is empty) turns two-step sign-in off for everyone, who then set it up again.
    mfa_key: str = ""
    # How long after the password the authenticator code may be entered
    mfa_login_minutes: int = 5
    # A session ends after this long without use (30 days). While it is used, the server sends a renewed token
    # (X-New-Token header) at most once every JWT_RENEW_AFTER_MINUTES, so someone using the app stays signed in.
    jwt_expire_minutes: int = 43200
    # Signed in on the phone app (Android or iPhone): like other phone apps, it stays signed in until Logout, a
    # password change or "log out everywhere"; only a year without opening it ends the session
    jwt_app_expire_minutes: int = 525600
    jwt_renew_after_minutes: int = 60

    admin_username: str = "admin"
    admin_password: str = DEFAULT_ADMIN_PASSWORD
    admin_email: str = "admin@example.com"

    # Sign-in protection: after LOGIN_MAX_FAILURES wrong passwords the account is blocked for LOGIN_LOCK_MINUTES
    login_max_failures: int = 5
    login_lock_minutes: int = 15
    # And at most LOGIN_IP_MAX_ATTEMPTS sign-in attempts per IP address per minute
    login_ip_max_attempts: int = 20

    username_lock_days: int = 15
    max_avatar_bytes: int = 2_000_000
    max_background_bytes: int = 5_000_000
    # Importing past records (Import page). On Vercel a request body can't exceed 4.5 MB whatever this says.
    import_max_bytes: int = 5_000_000
    import_max_records: int = 5_000

    # Forgot password: at most RESET_MAX_PER_WINDOW reset emails per RESET_WINDOW_DAYS
    reset_max_per_window: int = 2
    reset_window_days: int = 15
    reset_token_minutes: int = 60
    frontend_url: str = "http://localhost:5173"

    # One-time email codes. These are the starting values; the admin can change both in Admin → Settings.
    otp_signup_minutes: int = 5
    otp_account_minutes: int = 5
    otp_max_attempts: int = 5
    otp_resend_seconds: int = 30

    reminder_hour: int = 21
    reminder_minute: int = 0
    timezone: str = "Asia/Kolkata"

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    # Used when SMTP_HOST is empty: emails are written here as .eml files instead of being sent
    mail_outbox_dir: str = "mail_outbox"

    # Subscriptions: charges and "renews tomorrow" reminders are processed every hour at this minute
    subscription_job_minute: int = 5

    # Longest date range a dashboard or report request may cover (reports build one entry per day)
    max_report_days: int = 3660

    cors_origins: str = "http://localhost:5173"

    # Vercel Cron sends "Authorization: Bearer <CRON_SECRET>" to /api/cron/*; empty disables those endpoints
    cron_secret: str = ""

    @property
    def serverless(self) -> bool:
        """True on Vercel: no background scheduler (Vercel Cron calls /api/cron/*) and no connection pool."""
        return bool(os.environ.get("VERCEL"))

    @property
    def sqlalchemy_url(self) -> str:
        """Hosted Postgres providers hand out postgres:// or postgresql:// URLs; SQLAlchemy needs the psycopg driver.

        Supabase/Prisma-style URLs also carry query parameters libpq rejects (supa=..., pgbouncer=true); drop them.
        """
        url = self.database_url
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                url = "postgresql+psycopg://" + url[len(prefix):]
                break
        parts = urlsplit(url)
        if parts.query:
            query = [(k, v) for k, v in parse_qsl(parts.query) if k not in _NON_LIBPQ_PARAMS]
            url = urlunsplit(parts._replace(query=urlencode(query)))
        return url

    @property
    def is_production(self) -> bool:
        return self.environment.lower() in ("prod", "production")

    def insecure_defaults(self) -> list[str]:
        """Settings that must be changed before the app is exposed to anyone."""
        problems = []
        if self.jwt_secret == DEFAULT_JWT_SECRET or len(self.jwt_secret) < 32:
            problems.append("JWT_SECRET is the default or shorter than 32 characters")
        if self.admin_password == DEFAULT_ADMIN_PASSWORD:
            problems.append("ADMIN_PASSWORD is the default 'admin123'")
        return problems


settings = Settings()
