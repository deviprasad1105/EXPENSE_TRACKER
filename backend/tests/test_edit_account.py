"""An expense or money received can be moved to another account when it is edited, and the account balances follow."""

from datetime import date

from .conftest import headers

TODAY = str(date.today())


def _balances(client, h) -> dict:
    return {a["name"]: float(a["balance"]) for a in client.get("/api/accounts", headers=h).json()}


def test_an_expense_moves_to_another_account(client, make_user):
    me = make_user("asha", expense=True)
    h = headers(me)
    bank = client.post("/api/accounts", json={"name": "Bank", "opening_balance": 1000}, headers=h).json()
    card = client.post("/api/accounts", json={"name": "Card", "kind": "CREDIT_CARD"}, headers=h).json()
    e = client.post("/api/expenses", json={"expense_date": TODAY, "item_name": "Lunch", "amount": "200", "account_id": bank["id"]}, headers=h).json()
    assert _balances(client, h)["Bank"] == 800

    r = client.put(f"/api/expenses/{e['id']}", json={"account_id": card["id"]}, headers=h)
    assert r.status_code == 200 and r.json()["account_id"] == card["id"]
    assert _balances(client, h)["Bank"] == 1000


def test_money_received_moves_to_another_account(client, make_user):
    me = make_user("asha", expense=True)
    h = headers(me)
    bank = client.post("/api/accounts", json={"name": "Bank"}, headers=h).json()
    wallet = client.post("/api/accounts", json={"name": "Wallet", "kind": "WALLET"}, headers=h).json()
    f = client.post("/api/funds", json={"fund_date": TODAY, "amount": "500", "source": "Refund", "account_id": bank["id"]}, headers=h).json()

    r = client.put(f"/api/funds/{f['id']}", json={"account_id": wallet["id"]}, headers=h)
    assert r.status_code == 200 and r.json()["account_id"] == wallet["id"]
    assert _balances(client, h) == {"Bank": 0, "Wallet": 500}
    # Leaving the account out of an edit keeps it where it is
    assert client.put(f"/api/funds/{f['id']}", json={"note": "from shop"}, headers=h).json()["account_id"] == wallet["id"]


def test_someone_elses_account_is_refused(client, make_user):
    me, other = make_user("asha", expense=True), make_user("ravi", expense=True)
    theirs = client.post("/api/accounts", json={"name": "Theirs"}, headers=headers(other)).json()
    f = client.post("/api/funds", json={"fund_date": TODAY, "amount": "500", "source": "Refund"}, headers=headers(me)).json()
    assert client.put(f"/api/funds/{f['id']}", json={"account_id": theirs["id"]}, headers=headers(me)).status_code == 400
