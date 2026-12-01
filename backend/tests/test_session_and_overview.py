"""Someone using the app stays signed in (the server renews a token in use), and the Overview says how many bank
messages are waiting to be checked, since they don't count until added."""

from datetime import datetime, timedelta, timezone

import jwt

from app.config import Settings, settings
from app.deps import NEW_TOKEN_HEADER
from app.security import ALGORITHM, decode_access_token

from .conftest import headers


def _token(user, issued_ago: timedelta) -> dict:
    now = datetime.now(timezone.utc) - issued_ago
    payload = {"sub": str(user.id), "ver": user.token_version, "iat": now, "exp": now + timedelta(days=30)}
    return {"Authorization": f"Bearer {jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)}"}


def test_a_token_in_use_is_renewed(client, make_user):
    asha = make_user("asha", expense=True)
    fresh = client.get("/api/auth/me", headers=headers(asha))
    assert fresh.status_code == 200 and NEW_TOKEN_HEADER not in fresh.headers

    old = client.get("/api/auth/me", headers=_token(asha, timedelta(hours=2)))
    assert old.status_code == 200
    renewed = old.headers[NEW_TOKEN_HEADER]
    assert decode_access_token(renewed)[:2] == (asha.id, asha.token_version)
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {renewed}"}).status_code == 200


def test_a_signed_out_token_is_not_renewed(client, db, make_user):
    asha = make_user("asha", expense=True)
    h = _token(asha, timedelta(hours=2))
    asha.token_version += 1  # signed out everywhere (password changed)
    db.commit()
    r = client.get("/api/auth/me", headers=h)
    assert r.status_code == 401 and NEW_TOKEN_HEADER not in r.headers


def test_sessions_last_thirty_days_by_default():
    # (JWT_EXPIRE_MINUTES in the environment overrides it: an old .env may still say 720, i.e. 12 hours)
    assert Settings.model_fields["jwt_expire_minutes"].default == 30 * 24 * 60


def test_overview_counts_messages_waiting_for_review(client, make_user):
    asha = make_user("asha", expense=True, upi=True)
    h = headers(asha)
    client.post("/api/accounts", json={"name": "Axis Bank", "kind": "SAVINGS", "last4": "1234"}, headers=h)
    assert client.get("/api/dashboard", headers=h).json()["autotrack_waiting"] == 0
    client.put("/api/autotrack/settings", json={"enabled": True, "mode": "REVIEW"}, headers=h)
    day = datetime.now().strftime("%d-%m-%y")
    r = client.post("/api/autotrack/messages", headers=h, json={"messages": [{"sender": "AX-AXISBK", "source": "SMS",
        "body": f"INR 250.00 debited from A/c no. XX1234 on {day} UPI/P2M/631234567890/SWIGGY LIMITED. - Axis Bank"}]})
    assert r.status_code == 201 and r.json()["results"][0]["status"] == "PENDING", r.text
    assert client.get("/api/dashboard", headers=h).json()["autotrack_waiting"] == 1
