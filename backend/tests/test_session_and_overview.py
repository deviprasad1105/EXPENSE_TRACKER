"""Someone using the app stays signed in (the server renews a token in use), and the Overview says how many bank
messages are waiting to be checked, since they don't count until added."""

from datetime import datetime, timedelta, timezone

import jwt

from app.config import Settings, settings
from app.deps import NEW_TOKEN_HEADER
from app.security import ALGORITHM, decode_access_token

from .conftest import PASSWORD, headers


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



def _days_left(token: str) -> float:
    claims = jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM])
    return (claims["exp"] - claims["iat"]) / 86400


def _login(client, username, extra: dict | None = None) -> str:
    r = client.post("/api/auth/login", data={"username": username, "password": PASSWORD}, headers=extra or {})
    assert r.status_code == 200
    return r.json()["access_token"]


def test_the_phone_app_stays_signed_in_like_other_apps(client, make_user):
    make_user("asha", expense=True)
    web = _login(client, "asha")
    app = _login(client, "asha", {"X-Client": "android-app/1.12"})
    iphone = _login(client, "asha", {"X-Client": "ios-app/1.12"})
    assert abs(_days_left(web) - settings.jwt_expire_minutes / 1440) < 0.01
    assert round(_days_left(app)) == round(_days_left(iphone)) == 365
    assert decode_access_token(app)[3] and not decode_access_token(web)[3]


def test_a_renewed_app_session_stays_an_app_session(client, make_user):
    asha = make_user("asha", expense=True)
    now = datetime.now(timezone.utc) - timedelta(hours=2)
    payload = {"sub": str(asha.id), "ver": asha.token_version, "iat": now, "exp": now + timedelta(days=365), "app": 1}
    old = jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)
    renewed = client.get("/api/auth/me", headers={"Authorization": f"Bearer {old}"}).headers[NEW_TOKEN_HEADER]
    assert decode_access_token(renewed)[3] and round(_days_left(renewed)) == 365


def test_logout_everywhere_still_ends_an_app_session(client, make_user):
    make_user("asha", expense=True)
    app = _login(client, "asha", {"X-Client": "android-app/1.12"})
    h = {"Authorization": f"Bearer {app}", "X-Client": "android-app/1.12"}
    fresh = client.post("/api/auth/logout-all", headers=h).json()["access_token"]
    assert client.get("/api/auth/me", headers=h).status_code == 401
    assert decode_access_token(fresh)[3]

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


def test_overview_brings_forward_what_was_left_last_month(client, make_user):
    u = make_user("ravi", expense=True)
    h = headers(u)
    client.post("/api/accounts", json={"name": "Bank", "kind": "SAVINGS", "opening_balance": 1000}, headers=h)
    client.post("/api/funds", json={"amount": 5000, "fund_date": "2026-10-01", "source": "Salary"}, headers=h)
    client.post("/api/expenses", json={"expense_date": "2026-10-15", "item_name": "Rent", "category": "Rent",
                                       "quantity": 1, "amount": 2500}, headers=h)
    client.post("/api/funds", json={"amount": 3000, "fund_date": "2026-11-01", "source": "Salary"}, headers=h)
    client.post("/api/expenses", json={"expense_date": "2026-11-05", "item_name": "Food", "category": "Food",
                                       "quantity": 1, "amount": 700}, headers=h)
    nov = client.get("/api/dashboard", params={"start": "2026-11-01", "end": "2026-11-30"}, headers=h).json()
    # October left 1000 + 5000 - 2500 = 3500, which November starts with
    assert nov["month_balance"] == {"brought_forward": 3500, "received": 3000, "spent": 700, "closing": 5800}
    dec = client.get("/api/dashboard", params={"start": "2026-12-01", "end": "2026-12-31"}, headers=h).json()
    assert dec["month_balance"]["brought_forward"] == 5800


def test_money_in_an_investment_is_not_brought_forward(client, make_user):
    u = make_user("ravi", expense=True)
    h = headers(u)
    bank = client.post("/api/accounts", json={"name": "Bank", "kind": "SAVINGS", "opening_balance": 10000}, headers=h).json()
    mf = client.post("/api/accounts", json={"name": "Mutual funds", "kind": "INVESTMENT", "opening_balance": 50000},
                     headers=h).json()
    # 4000 invested in October, 1000 of it sold back in November
    r = client.post("/api/accounts/transfers", json={"from_account_id": bank["id"], "to_account_id": mf["id"],
                                                     "amount": 4000, "transfer_date": "2026-10-10"}, headers=h)
    assert r.status_code in (200, 201), r.text
    client.post("/api/accounts/transfers", json={"from_account_id": mf["id"], "to_account_id": bank["id"],
                                                 "amount": 1000, "transfer_date": "2026-11-10"}, headers=h)
    nov = client.get("/api/dashboard", params={"start": "2026-11-01", "end": "2026-11-30"}, headers=h).json()
    # Only the bank's money: 10000 - 4000 invested; the 50000 in mutual funds isn't money to spend
    assert nov["month_balance"] == {"brought_forward": 6000, "received": 1000, "spent": 0, "closing": 7000}


def test_money_others_owe_counts_only_once_paid_back(client, make_user):
    u = make_user("ravi", expense=True)
    h = headers(u)
    bank = client.post("/api/accounts", json={"name": "Bank", "kind": "SAVINGS", "opening_balance": 10000}, headers=h).json()
    owed = client.post("/api/accounts", json={"name": "Lent to Sam", "kind": "RECEIVABLE", "opening_balance": 2000},
                       headers=h).json()
    # 3000 lent in October; 1500 of it paid back in November
    client.post("/api/accounts/transfers", json={"from_account_id": bank["id"], "to_account_id": owed["id"],
                                                 "amount": 3000, "transfer_date": "2026-10-10"}, headers=h)
    client.post("/api/accounts/transfers", json={"from_account_id": owed["id"], "to_account_id": bank["id"],
                                                 "amount": 1500, "transfer_date": "2026-11-10"}, headers=h)
    nov = client.get("/api/dashboard", params={"start": "2026-11-01", "end": "2026-11-30"}, headers=h).json()
    assert nov["month_balance"] == {"brought_forward": 7000, "received": 1500, "spent": 0, "closing": 8500}
