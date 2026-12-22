"""Auto-tracking: bank SMS / app notifications from the phone become expenses, money received, transfers and bills."""

from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.models import AccountTransfer, BankMessage, Expense, Fund, Notification
from app.routers import autotrack as autotrack_router
from app.services.bank_sms import CH_ATM, CH_CARD, CH_CARD_BILL, CH_UPI, CREDIT, DEBIT, KIND_BILL, NotATransaction, Unreadable, parse_bank_message
from app.timeutil import today_local

from .conftest import headers

R = date(2026, 11, 18)


@pytest.fixture(autouse=True)
def _reset_limiter():
    autotrack_router.device_limiter.reset()


# ---------- reading messages ----------
@pytest.mark.parametrize("sender,text,expect", [
    ("AX-AXISBK", "INR 250.00 debited from A/c no. XX1234 on 17-11-26 at 14:02:11 UPI/P2M/631234567890/SWIGGY LIMITED. "
     "Not you? SMS BLOCKUPI to 919951860002 - Axis Bank",
     dict(direction=DEBIT, amount=Decimal("250.00"), channel=CH_UPI, last4="1234", party="SWIGGY LIMITED", ref="631234567890",
          txn_date=date(2026, 11, 17), bank="Axis Bank")),
    ("VM-SBIUPI-S", "Dear UPI user A/C X5678 debited by 120.0 on date 17Nov26 trf to RAMESH KUMAR Refno 631299887766. "
     "If not u? call 1800111109. -SBI",
     dict(direction=DEBIT, amount=Decimal("120.0"), channel=CH_UPI, last4="5678", party="RAMESH KUMAR", bank="SBI")),
    ("JD-HDFCBK-S", "Spent Rs.1299 On HDFC Bank Card 9876 At AMAZON PAY INDIA On 2026-11-16:20:11:09.Not You? Call 18002586161",
     dict(direction=DEBIT, amount=Decimal("1299"), channel=CH_CARD, last4="9876", party="AMAZON PAY INDIA", txn_date=date(2026, 11, 16))),
    ("AD-HSBCIN", "Your HSBC Credit Card ending 4321 has been used for INR 455.00 at ZOMATO on 15NOV26. Avl limit: INR 1,20,000.00",
     dict(direction=DEBIT, amount=Decimal("455.00"), channel=CH_CARD, last4="4321", party="ZOMATO", is_credit_card=True)),
    ("VK-SBIINB", "Dear Customer, Rs.5,000.00 withdrawn at ATM S1AN000123 from A/c X5678 on 14Nov26. Avl Bal Rs.12,345.67",
     dict(direction=DEBIT, amount=Decimal("5000.00"), channel=CH_ATM, balance=Decimal("12345.67"))),
    ("AX-AXISBK", "INR 85,000.00 credited to A/c no. XX1234 on 01-11-26 by NEFT from ACME TECHNOLOGIES PVT LTD SALARY NOV. "
     "Avl bal INR 1,02,345.00",
     dict(direction=CREDIT, amount=Decimal("85000.00"), party="Salary", balance=Decimal("102345.00"))),
    ("AD-SCAPIA", "Payment of Rs 553.84 received towards your Scapia Credit Card. Thank you!",
     dict(direction=CREDIT, amount=Decimal("553.84"), channel=CH_CARD_BILL, bank="Scapia", is_credit_card=True)),
    ("AX-AXISBK", "INR 3,324.51 debited from A/c no. XX1234 on 05-11-26 towards Metal One credit card bill payment. Avl bal INR 4,726.91",
     dict(direction=DEBIT, amount=Decimal("3324.51"), channel=CH_CARD_BILL, last4="1234", card_name="Metal One", is_credit_card=False)),
    ("VM-ICICIB", "ICICI Bank Acct XX111 debited for Rs 49.00 on 16-Nov-26; JIO PREPAID credited. UPI:631200001111.",
     dict(direction=DEBIT, amount=Decimal("49.00"), party="JIO PREPAID", ref="631200001111")),
    ("AD-KOTAKB", "Rs 1200 refund credited to your Kotak A/c X9999 from FLIPKART on 12/11/26 Ref 99887766",
     dict(direction=CREDIT, amount=Decimal("1200"), party="FLIPKART", ref="99887766")),
])
def test_reads_transactions(sender, text, expect):
    got = parse_bank_message(text, sender, R)
    for key, value in expect.items():
        assert getattr(got, key) == value, (key, getattr(got, key))


def test_reads_a_card_bill():
    got = parse_bank_message("Your HSBC Credit Card XX4321 statement: Total amount due INR 343.79, Minimum due INR 100.00. "
                             "Payment due date 05-Dec-2026.", "AD-HSBCIN", R)
    assert got.kind == KIND_BILL and got.amount == Decimal("343.79") and got.min_due == Decimal("100.00")
    assert got.due_date == date(2026, 12, 5) and got.last4 == "4321"


@pytest.mark.parametrize("text,error", [
    ("123456 is your OTP for txn of INR 500 at AMAZON. Do not share.", NotATransaction),
    ("Get a pre-approved personal loan up to Rs 5,00,000! Apply now", NotATransaction),
    ("Your UPI payment of Rs 200 to abc@ybl has failed.", NotATransaction),
    ("Balance in your A/c XX1234 is INR 4,726.91 as on 18-11-26.", NotATransaction),
    ("RAMESH has requested Rs 500 from you on UPI", NotATransaction),
    ("Rs 500 on your account XX1234. Contact branch.", Unreadable),
    # Cashback earned, paid later: "statement" isn't a bill here
    ("Congrats! You've earned INR 1385.00 cashback on your Live+ Credit Card for Nov26 statement spends, which will "
     "reflect in Dec26 statement. Spend smart, earn big! T&C apply.", NotATransaction),
    ("Cashback of Rs 50 will be credited to your account within 3 days", NotATransaction),
    ("Effective 15-01-27, SMS alerts for electronic banking transactions upto INR 500 will be discontinued. Email "
     "alerts will continue for all txns - Axis Bank", NotATransaction),
])
def test_skips_what_isnt_a_transaction(text, error):
    with pytest.raises(error):
        parse_bank_message(text, "AX-AXISBK", R)


def test_cashback_paid_is_money_received():
    got = parse_bank_message("Cashback of Rs 50.00 has been credited to your A/c XX1234 on 18-12-26", "AX-AXISBK", R)
    assert got.direction == CREDIT and got.amount == Decimal("50.00")
    # A purchase that also earns cashback is still the purchase
    spent = parse_bank_message("Rs 500.00 spent on your credit card XX4321 at AMAZON on 18-12-26. You earned "
                               "cashback of Rs 25", "AX-HDFCBK", R)
    assert spent.direction == DEBIT and spent.amount == Decimal("500.00")


# ---------- recording ----------
DAY = today_local() - timedelta(days=1)
DMY = DAY.strftime("%d-%m-%y")


@pytest.fixture
def asha(client, make_user):
    user = make_user("asha", expense=True, upi=True)
    h = headers(user)
    ids = {}
    for name, kind, last4 in (("Axis Bank", "SAVINGS", "1234"), ("HSBC credit Card", "CREDIT_CARD", "4321"),
                              ("Metal one Credit card", "CREDIT_CARD", "5555"), ("Cash", "CASH", None)):
        r = client.post("/api/accounts", json={"name": name, "kind": kind, "last4": last4}, headers=h)
        assert r.status_code == 201, r.text
        ids[name] = r.json()["id"]
    user.ids = ids
    return user


def _settings(client, user, mode="REVIEW", enabled=True, since=None):
    body = {"enabled": enabled, "mode": mode, "since": (since or today_local() - timedelta(days=30)).isoformat()}
    r = client.put("/api/autotrack/settings", json=body, headers=headers(user))
    assert r.status_code == 200, r.text
    return r.json()


def _send(client, user, *messages):
    msgs = [m if isinstance(m, dict) else {"sender": "AX-AXISBK", "body": m, "source": "SMS"} for m in messages]
    r = client.post("/api/autotrack/messages", json={"messages": msgs}, headers=headers(user))
    assert r.status_code == 201, r.text
    return r.json()


UPI = f"INR 250.00 debited from A/c no. XX1234 on {DMY} UPI/P2M/631234567890/SWIGGY LIMITED. Not you? SMS BLOCKUPI - Axis Bank"


def test_review_mode_waits_then_accepting_records_it(client, db, asha):
    _settings(client, asha)
    out = _send(client, asha, UPI)
    msg = out["results"][0]
    assert msg["status"] == "PENDING" and msg["suggestion"] == "EXPENSE"
    assert msg["account_id"] == asha.ids["Axis Bank"] and msg["category"] == "Food" and msg["name"] == "SWIGGY LIMITED"
    assert not db.scalars(select(Expense)).all()

    r = client.post(f"/api/autotrack/messages/{msg['id']}/accept", json={"category": "Eating out"}, headers=headers(asha))
    assert r.status_code == 200 and r.json()["status"] == "CREATED"
    e = db.get(Expense, r.json()["expense_id"])
    assert (e.amount, e.category, e.account_id, e.origin, e.expense_date) == (Decimal("250.00"), "Eating out", asha.ids["Axis Bank"], "SMS", DAY)
    # Sent again (a rescan): not saved twice
    again = _send(client, asha, UPI)
    assert again["counts"] == {"SEEN": 1} and again["results"] == []


def test_auto_mode_records_card_spend_on_the_card(client, db, asha):
    _settings(client, asha, mode="AUTO")
    out = _send(client, asha, {"sender": "AD-HSBCIN", "source": "SMS",
                               "body": f"Your HSBC Credit Card ending 4321 has been used for INR 455.00 at ZOMATO on {DAY:%d%b%y}."})
    msg = out["results"][0]
    assert msg["status"] == "CREATED", msg
    assert db.get(Expense, msg["expense_id"]).account_id == asha.ids["HSBC credit Card"]


def test_sms_and_notification_of_one_payment_count_once(client, asha):
    _settings(client, asha, mode="AUTO")
    sms = f"Rs 99.00 spent on card XX4321 at UBER on {DMY}."
    note = {"sender": "com.hsbc.app", "source": "NOTIFICATION", "body": f"HSBC: INR 99.00 used at UBER, card ending 4321, {DMY}"}
    out = _send(client, asha, {"sender": "AD-HSBCIN", "body": sms, "source": "SMS"}, note)
    assert sorted(out["counts"]) == ["CREATED", "DUPLICATE"]


def test_same_reference_counts_once(client, asha):
    _settings(client, asha, mode="AUTO")
    out = _send(client, asha, UPI, UPI.replace("SMS BLOCKUPI", "Call 1800"))
    assert out["counts"] == {"CREATED": 1, "DUPLICATE": 1}


def test_card_bill_paid_from_bank_is_one_transfer(client, db, asha):
    _settings(client, asha, mode="AUTO")
    out = _send(client, asha,
                f"INR 3,324.51 debited from A/c no. XX1234 on {DMY} towards Metal One credit card bill payment.",
                {"sender": "AD-ONECRD", "source": "SMS", "body": "Payment of Rs 3324.51 received towards your credit card XX5555. Thanks"})
    assert out["counts"] == {"CREATED": 1, "DUPLICATE": 1}
    t = db.scalars(select(AccountTransfer)).one()
    assert (t.from_account_id, t.to_account_id, t.amount) == (asha.ids["Axis Bank"], asha.ids["Metal one Credit card"], Decimal("3324.51"))
    assert not db.scalars(select(Expense)).all()


SCAPIA_PAID = {"sender": "JD-SCAPIA-S", "source": "SMS",
               "body": "Yay! We've received your payment of ₹2,408.60 towards your Scapia Federal credit card. -Federal Bank"}
UPI_TO_CARD = f"Debit INR 2408.60 Axis Bank A/c XX1234 {DMY} 09:59:32 UPI/P2M/635512345678/Scapia Federal Credit Card"


def _scapia(client, user):
    r = client.post("/api/accounts", json={"name": "Scapia Credit card and UPI payment", "kind": "CREDIT_CARD"}, headers=headers(user))
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_a_card_payment_worded_received_your_payment_is_a_bill_payment(client, db, asha):
    scapia = _scapia(client, asha)
    _settings(client, asha, mode="AUTO")
    msg = _send(client, asha, SCAPIA_PAID)["results"][0]
    # Not money received on the card: a bill payment, waiting only for the bank it was paid from
    assert (msg["status"], msg["suggestion"], msg["to_account_id"]) == ("PENDING", "TRANSFER", scapia)
    assert not db.scalars(select(Fund)).all()


def test_scapia_sender_finds_the_card_and_review_again_reads_it_afresh(client, db, asha):
    scapia = _scapia(client, asha)
    _settings(client, asha)
    msg = _send(client, asha, {**SCAPIA_PAID, "sender": "FEDSCP-S"})["results"][0]
    assert (msg["suggestion"], msg["to_account_id"]) == ("TRANSFER", scapia)
    # A message read the old way (as money received) and skipped comes back as the transfer it is
    row = db.get(BankMessage, msg["id"])
    row.status, row.suggestion, row.channel, row.to_account_id = "DISMISSED", "INCOME", "CARD", None
    db.commit()
    back = client.post(f"/api/autotrack/messages/{msg['id']}/review", headers=headers(asha)).json()
    assert (back["status"], back["suggestion"], back["to_account_id"]) == ("PENDING", "TRANSFER", scapia)


def test_a_upi_payment_to_a_credit_card_pays_its_bill(client, db, asha):
    scapia = _scapia(client, asha)
    _settings(client, asha, mode="AUTO")
    out = _send(client, asha, UPI_TO_CARD, SCAPIA_PAID)
    assert out["counts"] == {"CREATED": 1, "DUPLICATE": 1}, out
    t = db.scalars(select(AccountTransfer)).one()
    assert (t.from_account_id, t.to_account_id, t.amount) == (asha.ids["Axis Bank"], scapia, Decimal("2408.60"))
    assert not db.scalars(select(Expense)).all() and not db.scalars(select(Fund)).all()


def test_atm_withdrawal_moves_money_to_cash(client, db, asha):
    _settings(client, asha, mode="AUTO")
    _send(client, asha, f"Rs.2,000.00 withdrawn at ATM S1AN0001 from A/c XX1234 on {DMY}. Avl Bal Rs.5,000")
    t = db.scalars(select(AccountTransfer)).one()
    assert (t.from_account_id, t.to_account_id) == (asha.ids["Axis Bank"], asha.ids["Cash"])


def test_unknown_account_waits_even_in_auto_mode(client, asha):
    _settings(client, asha, mode="AUTO")
    msg = _send(client, asha, f"INR 80.00 debited from A/c no. XX9999 on {DMY} UPI/P2M/631234560000/TEA STALL.")["results"][0]
    assert msg["status"] == "PENDING" and "Which account" in msg["reason"]


def test_possible_existing_record_waits_even_in_auto_mode(client, asha):
    """Records imported or typed in for the same day and amount: don't add it twice without asking."""
    _settings(client, asha, mode="AUTO")
    client.post("/api/expenses", json={"expense_date": DAY.isoformat(), "item_name": "Swiggy", "amount": "250"}, headers=headers(asha))
    msg = _send(client, asha, UPI)["results"][0]
    assert msg["status"] == "PENDING" and "may be the same" in msg["reason"]
    # Accept-all leaves it for the user to decide
    assert client.post("/api/autotrack/messages/accept-all", headers=headers(asha)).json() == {"recorded": 0, "left": 1}


def test_skipped_unreadable_and_before_start(client, db, asha):
    _settings(client, asha, since=DAY)
    out = _send(client, asha,
                "123456 is your OTP for txn of INR 500. Do not share.",
                "Rs 500 on your account XX1234. Contact branch.",
                "INR 70.00 debited from A/c no. XX1234 on 01-01-20 UPI/P2M/631234569999/OLD SHOP.")
    statuses = {r["body"][:6]: (r["status"], r["reason"]) for r in out["results"]}
    assert statuses["123456"][0] == "IGNORED"
    assert statuses["Rs 500"][0] == "FAILED"
    # The message's date is far from when it arrived, so the arrival day counts: today is after the start date
    assert statuses["INR 70"][0] == "PENDING"

    failed = next(r for r in out["results"] if r["status"] == "FAILED")
    r = client.post(f"/api/autotrack/messages/{failed['id']}/accept", headers=headers(asha), json={
        "suggestion": "EXPENSE", "name": "Branch charge", "amount": "500", "txn_date": DAY.isoformat(), "account_id": asha.ids["Axis Bank"]})
    assert r.status_code == 200 and r.json()["status"] == "CREATED"

    old = {"sender": "AX-AXISBK", "source": "SMS", "received_at": (datetime.combine(DAY, datetime.min.time()) - timedelta(days=3)).isoformat(),
           "body": "INR 75.00 debited from A/c no. XX1234 UPI/P2M/631234568888/BEFORE START."}
    msg = _send(client, asha, old)["results"][0]
    assert msg["status"] == "IGNORED" and "start date" in msg["reason"]


def test_bill_due_notifies_and_is_listed(client, db, asha):
    _settings(client, asha)
    due = today_local() + timedelta(days=10)
    body = f"Your HSBC Credit Card XX4321 statement: Total amount due INR 343.79, Minimum due INR 100.00. Payment due date {due:%d-%b-%Y}."
    out = _send(client, asha, {"sender": "AD-HSBCIN", "source": "SMS", "body": body},
                {"sender": "com.hsbc.app", "source": "NOTIFICATION", "body": "HSBC card: " + body})
    assert out["counts"] == {"BILL": 1, "DUPLICATE": 1}
    bills = client.get("/api/autotrack/bills", headers=headers(asha)).json()
    assert len(bills) == 1 and bills[0]["account_id"] == asha.ids["HSBC credit Card"] and bills[0]["due_date"] == due.isoformat()
    assert db.scalar(select(Notification).where(Notification.user_id == asha.id, Notification.kind == "BILL_DUE"))


def test_turned_off_records_nothing(client, db, asha):
    _settings(client, asha, enabled=False)
    msg = _send(client, asha, UPI)["results"][0]
    assert msg["status"] == "IGNORED" and "turned off" in msg["reason"]


def test_phone_token_sends_in_the_background(client, db, asha):
    _settings(client, asha, mode="AUTO")
    token = client.post("/api/autotrack/device-token", headers=headers(asha)).json()["token"]
    ms = int(datetime.now().timestamp() * 1000)
    r = client.post("/api/autotrack/device/messages", headers={"X-Device-Token": token},
                    json={"messages": [{"sender": "AX-AXISBK", "body": UPI, "source": "SMS", "received_ms": ms}]})
    assert r.status_code == 200 and r.json()["counts"] == {"CREATED": 1}
    assert client.get("/api/autotrack/device/ping", headers={"X-Device-Token": token}).json()["username"] == "asha"
    assert client.post("/api/autotrack/device/messages", headers={"X-Device-Token": "nope"},
                       json={"messages": [{"body": UPI}]}).status_code == 401
    # Unlinking stops the phone
    client.delete("/api/autotrack/device-token", headers=headers(asha))
    assert client.get("/api/autotrack/device/ping", headers={"X-Device-Token": token}).status_code == 401


def test_needs_the_feature(client, make_user):
    bob = make_user("bob", expense=True)
    assert client.get("/api/autotrack/settings", headers=headers(bob)).status_code == 403


def test_settings_default_start_after_existing_records(client, db, asha):
    client.post("/api/funds", json={"fund_date": DAY.isoformat(), "amount": "10", "source": "Gift"}, headers=headers(asha))
    r = client.put("/api/autotrack/settings", json={"enabled": True, "mode": "REVIEW"}, headers=headers(asha))
    assert r.json()["since"] == DAY.isoformat()


def test_dismiss_and_income(client, db, asha):
    _settings(client, asha)
    msg = _send(client, asha, f"INR 85,000.00 credited to A/c no. XX1234 on {DMY} by NEFT from ACME LTD SALARY.")["results"][0]
    assert msg["suggestion"] == "INCOME" and msg["name"] == "Salary"
    r = client.post(f"/api/autotrack/messages/{msg['id']}/accept", json={}, headers=headers(asha))
    assert db.get(Fund, r.json()["fund_id"]).amount == Decimal("85000.00")
    other = _send(client, asha, UPI)["results"][0]
    assert client.post(f"/api/autotrack/messages/{other['id']}/dismiss", headers=headers(asha)).json()["status"] == "DISMISSED"
    assert client.post(f"/api/autotrack/messages/{other['id']}/accept", json={}, headers=headers(asha)).status_code == 400
    assert db.scalars(select(BankMessage).where(BankMessage.status == "PENDING")).all() == []


def test_a_skipped_card_payment_can_be_reviewed_again_and_recorded(client, db, asha):
    _settings(client, asha)
    card = {"sender": "AD-ONECRD", "source": "SMS", "body": "Payment of Rs 3324.51 received towards your credit card XX5555. Thanks"}
    msg = _send(client, asha, card)["results"][0]
    assert client.post(f"/api/autotrack/messages/{msg['id']}/dismiss", headers=headers(asha)).json()["status"] == "DISMISSED"

    r = client.post(f"/api/autotrack/messages/{msg['id']}/review", headers=headers(asha))
    assert r.status_code == 200, r.text
    back = r.json()
    assert (back["status"], back["suggestion"], back["to_account_id"]) == ("PENDING", "TRANSFER", asha.ids["Metal one Credit card"])
    assert back["reason"] == "Choose both accounts for this transfer"
    r = client.post(f"/api/autotrack/messages/{msg['id']}/accept", json={"account_id": asha.ids["Axis Bank"]}, headers=headers(asha))
    assert r.json()["status"] == "CREATED", r.text
    t = db.scalars(select(AccountTransfer)).one()
    assert (t.from_account_id, t.to_account_id, t.amount) == (asha.ids["Axis Bank"], asha.ids["Metal one Credit card"], Decimal("3324.51"))
    # Recorded now: it can't be put back again
    assert client.post(f"/api/autotrack/messages/{msg['id']}/review", headers=headers(asha)).status_code == 400


def test_review_again_warns_about_one_already_recorded_and_needs_an_amount(client, db, asha, make_user):
    _settings(client, asha, mode="AUTO")
    out = _send(client, asha, UPI, UPI.replace("SMS BLOCKUPI", "Call 1800"))
    dup = next(m for m in out["results"] if m["status"] == "DUPLICATE")
    back = client.post(f"/api/autotrack/messages/{dup['id']}/review", headers=headers(asha)).json()
    assert back["status"] == "PENDING" and "may be the same" in back["reason"]

    ad = _send(client, asha, {"sender": "TAGINS-S", "source": "SMS",
                              "body": "Hi, please pay INR 14836 for your Private Car proposal. Click here to pay now"})["results"][0]
    assert ad["status"] == "IGNORED"
    r = client.post(f"/api/autotrack/messages/{ad['id']}/review", headers=headers(asha))
    assert r.status_code == 400 and "add it by hand" in r.json()["detail"]
    # Someone else's message can't be touched
    assert client.post(f"/api/autotrack/messages/{dup['id']}/review", headers=headers(make_user("ravi", expense=True, upi=True))).status_code == 404


# ---------- UPI app notifications (PhonePe, Google Pay, Paytm) ----------
@pytest.mark.parametrize("text, direction, amount, party, last4", [
    ("Payment Successful: Payment of ₹10 to Ravi Kumar was successful", DEBIT, "10", "Ravi Kumar", None),
    ("Payment Successful: Your payment of ₹1 to Sri Lakshmi Stores is successful", DEBIT, "1", "Sri Lakshmi Stores", None),
    ("PhonePe: Payment to Swiggy of ₹230 successful", DEBIT, "230", "Swiggy", None),
    ("Payment Complete: Your ₹10 payment to RAVI KUMAR has been completed", DEBIT, "10", "RAVI KUMAR", None),
    ("₹1 Payment Successful: to Sri Lakshmi Stores", DEBIT, "1", "Sri Lakshmi Stores", None),
    ("Money sent!: ₹ 10 sent to Ravi Kumar successfully", DEBIT, "10", "Ravi Kumar", None),
    ("₹10 paid to RAVI KUMAR: Paid via HDFC Bank - 1234", DEBIT, "10", "RAVI KUMAR", "1234"),
    ("Paid ₹45 to Chai Point: From Bank of Baroda ••4321", DEBIT, "45", "Chai Point", "4321"),
    ("Ravi Kumar sent you ₹500", CREDIT, "500", "Ravi Kumar", None),
    ("Payment received: Received ₹500 from Ravi Kumar", CREDIT, "500", "Ravi Kumar", None),
])
def test_reads_upi_app_notifications(text, direction, amount, party, last4):
    got = parse_bank_message(text, "PhonePe", R)
    assert (got.direction, got.amount, got.party, got.last4, got.channel) == (direction, Decimal(amount), party, last4, CH_UPI)


def test_upi_app_payment_uses_the_only_bank_account(client, db, asha):
    _settings(client, asha, mode="AUTO")
    note = {"sender": "PhonePe", "source": "NOTIFICATION", "body": "Payment Successful: Payment of ₹10 to Ravi Kumar was successful"}
    msg = _send(client, asha, note)["results"][0]
    assert msg["status"] == "CREATED" and msg["account_id"] == asha.ids["Axis Bank"] and msg["name"] == "Ravi Kumar"
    e = db.get(Expense, msg["expense_id"])
    assert (e.amount, e.account_id) == (Decimal("10"), asha.ids["Axis Bank"])


def test_upi_app_payment_asks_which_account_when_there_are_several(client, asha):
    client.post("/api/accounts", json={"name": "SBI", "kind": "SAVINGS"}, headers=headers(asha))
    _settings(client, asha, mode="AUTO")
    note = {"sender": "PhonePe", "source": "NOTIFICATION", "body": "PhonePe: Payment to Swiggy of ₹230 successful"}
    msg = _send(client, asha, note)["results"][0]
    assert msg["status"] == "PENDING" and "Which account" in msg["reason"]


@pytest.mark.parametrize("text", [
    "Get ₹100 cashback on your next payment",
    "PhonePe: Pay your electricity bill of ₹540 now",
    "Recharge now! Plans starting at ₹199 for your next payment",
    "Your payment of ₹99 is pending. We will update you shortly",
])
def test_skips_upi_app_offers_and_pending_payments(text):
    with pytest.raises(NotATransaction):
        parse_bank_message(text, "PhonePe", R)


def test_one_bad_message_doesnt_fail_the_batch(client, db, asha, monkeypatch):
    """A message that crashes the reader is kept as "couldn't read"; the rest of the batch is still recorded."""
    _settings(client, asha)
    from app.services import autotrack as svc
    real = svc.parse_bank_message

    def flaky(body, sender, day, **kw):
        if "BOOM" in body:
            raise ValueError("unexpected layout")
        return real(body, sender, day, **kw)

    monkeypatch.setattr(svc, "parse_bank_message", flaky)
    token = client.post("/api/autotrack/device-token", headers=headers(asha)).json()["token"]
    r = client.post("/api/autotrack/device/messages", headers={"X-Device-Token": token}, json={"messages": [
        {"sender": "AX-AXISBK", "body": "INR 99.00 debited BOOM from A/c XX1234", "source": "SMS"},
        {"sender": "AX-AXISBK", "body": UPI, "source": "SMS"},
    ]})
    assert r.status_code == 200, r.text
    assert sorted(m["status"] for m in r.json()["results"]) == ["FAILED", "PENDING"]


def test_phone_batch_with_odd_fields_is_not_refused(client, asha):
    """Long sender names, empty bodies or an unknown source used to make the server refuse (422) the whole batch,
    and the phone then threw all of it away."""
    _settings(client, asha)
    token = client.post("/api/autotrack/device-token", headers=headers(asha)).json()["token"]
    r = client.post("/api/autotrack/device/messages", headers={"X-Device-Token": token}, json={"messages": [
        {"sender": "A very long bank app name " * 5, "body": UPI, "source": "NOTIFICATION"},
        {"sender": "AX-AXISBK", "body": "", "source": "SMS"},
        {"sender": "AX-AXISBK", "body": UPI.replace("250.00", "251.00").replace("631234567890", "631234567891"), "source": "RCS"},
    ]})
    assert r.status_code == 200, r.text
    assert r.json()["counts"].get("EMPTY") == 1 and len(r.json()["results"]) == 2


# ---------- formats from more banks ----------
@pytest.mark.parametrize("sender,text,expect", [
    ("VM-UNIONB-S", "A/c *1234 Debited for Rs:400.00 on 20-11-2026 13:22:11 by Mob Bk ref no 431234567801 Avl Bal Rs:1,200.00.",
     dict(direction=DEBIT, amount=Decimal("400.00"), balance=Decimal("1200.00"))),
    ("VM-BOBTXN-S", "Rs.1000.00 Dr. from A/C XXXXXX1234 and Cr. to swiggy@icici. Ref:431234567898. AvlBal:Rs5000.00",
     dict(direction=DEBIT, amount=Decimal("1000.00"), party="swiggy@icici")),
    ("VM-CANBNK-S", "An amount of INR 600.00 has been DEBITED to your account XXX1234 on 20/11/2026 towards UPI/431234567899/ZEPTO. "
     "Total Avail.bal INR 7,000.00. - Canara Bank", dict(direction=DEBIT, party="ZEPTO", balance=Decimal("7000.00"))),
    ("AX-ICICIB-S", "INR 3,499.00 spent using ICICI Bank Card XX9876 on 20-Nov-26 on FLIPKART. Avl Limit: INR 1,20,000.00.",
     dict(direction=DEBIT, amount=Decimal("3499.00"), party="FLIPKART", channel=CH_CARD)),
    ("JM-AXISBK-S", "Spent\nCard no. XX4321\nINR 2350\n20-11-26 19:10:01\nDMART\nAvl Lmt INR 85000\nSMS BLOCK 4321 to 919951860002",
     dict(direction=DEBIT, amount=Decimal("2350"), party="DMART", last4="4321")),
    ("AD-SBIINB-S", "Your A/C XXXXX1234 Credited INR 50,000.00 on 20/11/26 -Deposit by transfer from ACME PVT LTD. Avl Bal INR 62,345.67",
     dict(direction=CREDIT, party="ACME PVT LTD")),
    ("BP-PNBSMS-S", "A/c XX1234 debited INR 300.00 Dt 20-11-26 thru UPI:431234567897.Bal INR 9,876.00 Not u?Fwd this SMS to 9264092640 to block UPI",
     dict(direction=DEBIT, party=None)),
    ("VM-INDBNK-S", "Your a/c no. XXXXX1234 is debited for Rs.250.00 on 20-11-2026 and credited to a/c no. XXXXX5678 (UPI Ref no 431234567802)",
     dict(direction=DEBIT, party="A/c ••5678")),
])
def test_reads_more_bank_formats(sender, text, expect):
    got = parse_bank_message(text, sender, R)
    for key, value in expect.items():
        assert getattr(got, key) == value, (key, getattr(got, key))


# ---------- many at once ----------
def _unknown_account(n, amount, last4="7777"):
    return (f"INR {amount}.00 debited from A/c no. XX{last4} on {DMY} UPI/P2M/63123456{n:04d}/SHOP {n}. - Axis Bank")


def test_bulk_record_with_one_account_and_it_is_remembered(client, db, asha):
    _settings(client, asha)
    out = _send(client, asha, *[_unknown_account(n, 100 + n) for n in range(5)])
    ids = [m["id"] for m in out["results"]]
    assert all(m["account_id"] is None and m["reason"].startswith("Which account?") for m in out["results"])
    # Record the first two into Cash: the digits 7777 are remembered, so the other three get the account too
    r = client.post("/api/autotrack/messages/bulk", json={"ids": ids[:2], "action": "record", "account_id": asha.ids["Cash"],
                                                          "category": "Shopping"}, headers=headers(asha))
    assert r.status_code == 200 and r.json()["done"] == 2, r.text
    rest = [db.get(BankMessage, i) for i in ids[2:]]
    assert all(m.account_id == asha.ids["Cash"] and m.reason is None for m in rest)
    assert {e.category for e in db.scalars(select(Expense))} == {"Shopping"}
    # Select all → record: the rest go in with their own (now known) account
    r = client.post("/api/autotrack/messages/bulk", json={"ids": ids, "action": "record"}, headers=headers(asha))
    assert r.json()["done"] == 3 and r.json()["skipped"] == 2
    assert len(db.scalars(select(Expense)).all()) == 5


def test_bulk_dismiss_and_delete_only_touch_own_messages(client, db, asha, make_user):
    _settings(client, asha)
    ids = [m["id"] for m in _send(client, asha, *[_unknown_account(n, 50 + n) for n in range(3)])["results"]]
    other = make_user("ravi", expense=True, upi=True)
    r = client.post("/api/autotrack/messages/bulk", json={"ids": ids, "action": "delete"}, headers=headers(other))
    assert r.json()["done"] == 0 and len(db.scalars(select(BankMessage)).all()) == 3
    r = client.post("/api/autotrack/messages/bulk", json={"ids": ids[:2], "action": "dismiss"}, headers=headers(asha))
    assert r.json()["done"] == 2
    r = client.post("/api/autotrack/messages/bulk", json={"ids": ids, "action": "delete"}, headers=headers(asha))
    assert r.json()["done"] == 3 and not db.scalars(select(BankMessage)).all()


# ---------- payments with no message ----------
def _with_balance(n, amount, balance, minutes, direction="debited"):
    when = datetime.combine(DAY, datetime.min.time()) + timedelta(hours=9, minutes=minutes)
    return {"sender": "AX-AXISBK", "source": "SMS", "received_at": when.isoformat(),
            "body": f"INR {amount}.00 {direction} from A/c no. XX1234 on {DMY} UPI/P2M/6312999{n:05d}/SHOP {n}. Avl bal INR {balance}.00"}


def test_balance_check_finds_a_payment_with_no_message(client, db, asha):
    _settings(client, asha)
    # 10,000 → paid 100 → 9,900. Then a 500 payment sent no SMS. Then paid 200 → balance 9,200 (not 9,700)
    _send(client, asha, _with_balance(1, 100, 9900, 0), _with_balance(2, 200, 9200, 30))
    gaps = client.get("/api/autotrack/gaps", headers=headers(asha)).json()
    assert len(gaps) == 1 and gaps[0]["direction"] == "DEBIT" and Decimal(gaps[0]["amount"]) == Decimal("500.00")
    assert gaps[0]["last4"] == "1234"
    r = client.post(f"/api/autotrack/gaps/{gaps[0]['key']}/review", headers=headers(asha))
    assert r.status_code == 200 and r.json()["status"] == "PENDING" and r.json()["source"] == "BALANCE"
    assert r.json()["account_id"] == asha.ids["Axis Bank"] and r.json()["suggestion"] == "EXPENSE"
    # Now explained: no gap left
    assert client.get("/api/autotrack/gaps", headers=headers(asha)).json() == []


def test_balance_check_is_quiet_when_everything_adds_up(client, asha):
    _settings(client, asha)
    _send(client, asha, _with_balance(1, 100, 9900, 0), _with_balance(2, 200, 9700, 30))
    assert client.get("/api/autotrack/gaps", headers=headers(asha)).json() == []


# A bank account's RuPay debit card has its own number, so its alerts carry the card's digits, not the account's
RUPAY = f"Your RuPay Debit Card XX7788 has been used for Rs.120.00 at ZEPTO on {DAY:%d-%m-%y}. Avl Bal Rs 5000. -Axis Bank"


def test_debit_card_digits_find_the_bank_account(client, db, asha):
    acc = client.get("/api/accounts", headers=headers(asha)).json()
    axis = next(a for a in acc if a["id"] == asha.ids["Axis Bank"])
    r = client.put(f"/api/accounts/{axis['id']}", json={**axis, "card_last4": "7788"}, headers=headers(asha))
    assert r.status_code == 200 and r.json()["card_last4"] == "7788" and r.json()["last4"] == "1234"
    _settings(client, asha, mode="AUTO")
    msg = _send(client, asha, RUPAY)["results"][0]
    assert msg["status"] == "CREATED", msg
    assert db.get(Expense, msg["expense_id"]).account_id == asha.ids["Axis Bank"]
    # Saved by an older app that doesn't send the card's digits: they stay
    old = {k: v for k, v in axis.items() if k != "card_last4"}
    assert client.put(f"/api/accounts/{axis['id']}", json=old, headers=headers(asha)).json()["card_last4"] == "7788"


def test_choosing_the_account_once_learns_the_debit_card(client, db, asha):
    _settings(client, asha)
    first, second = _send(client, asha, RUPAY, RUPAY.replace("120.00", "60.00").replace("ZEPTO", "BLINKIT"))["results"]
    assert first["account_id"] is None and "Which account" in first["reason"]
    r = client.post(f"/api/autotrack/messages/{first['id']}/accept", json={"account_id": asha.ids["Axis Bank"]},
                    headers=headers(asha))
    assert r.status_code == 200, r.text
    axis = next(a for a in client.get("/api/accounts", headers=headers(asha)).json() if a["id"] == asha.ids["Axis Bank"])
    # The account keeps its own digits; the card's are learned alongside
    assert (axis["last4"], axis["card_last4"]) == ("1234", "7788")
    waiting = next(m for m in client.get("/api/autotrack/messages", headers=headers(asha)).json() if m["id"] == second["id"])
    assert waiting["account_id"] == asha.ids["Axis Bank"] and not waiting["reason"]


def test_entering_card_digits_in_settings_fills_waiting_messages(client, asha):
    _settings(client, asha)
    msg = _send(client, asha, RUPAY)["results"][0]
    assert msg["account_id"] is None
    axis = next(a for a in client.get("/api/accounts", headers=headers(asha)).json() if a["id"] == asha.ids["Axis Bank"])
    client.put(f"/api/accounts/{axis['id']}", json={**axis, "card_last4": "7788"}, headers=headers(asha))
    waiting = next(m for m in client.get("/api/autotrack/messages", headers=headers(asha)).json() if m["id"] == msg["id"])
    assert waiting["account_id"] == asha.ids["Axis Bank"] and not waiting["reason"]


def _bell(db, user):
    return [n.message for n in db.scalars(select(Notification).where(Notification.user_id == user.id,
                                                                     Notification.kind == "AUTOTRACK"))]


def _device_send(client, user, *bodies):
    token = client.post("/api/autotrack/device-token", headers=headers(user)).json()["token"]
    r = client.post("/api/autotrack/device/messages", headers={"X-Device-Token": token},
                    json={"messages": [{"sender": "AX-AXISBK", "body": b, "source": "SMS"} for b in bodies]})
    assert r.status_code == 200, r.text
    return r.json()


def test_what_the_phone_tracks_shows_in_the_bell(client, db, asha):
    _settings(client, asha, mode="AUTO")
    _device_send(client, asha, UPI)
    assert _bell(db, asha) == ["Auto-tracked: ₹250.00 spent · SWIGGY LIMITED, recorded under Food."]


def test_many_at_once_is_one_bell_notification(client, db, asha):
    _settings(client, asha, mode="AUTO")
    unknown = f"INR 80.00 debited from A/c no. XX9999 on {DMY} UPI/P2M/631234560000/TEA STALL."
    _device_send(client, asha, UPI, UPI.replace("250.00", "99.00").replace("631234567890", "631234567891"), unknown)
    (text,) = _bell(db, asha)
    assert text.startswith("Auto-tracked: recorded 2 (") and text.endswith("; 1 is waiting for you to check.")


def test_review_mode_says_it_is_waiting(client, db, asha):
    _settings(client, asha)
    _device_send(client, asha, UPI)
    assert _bell(db, asha) == ["Auto-tracked: ₹250.00 spent · SWIGGY LIMITED. Waiting for you to check it; it isn't "
                               "counted until you add it."]


def test_a_scan_or_paste_on_the_page_rings_no_bell(client, db, asha):
    _settings(client, asha, mode="AUTO")
    _send(client, asha, UPI)
    assert _bell(db, asha) == []


# ---------- more banks and Pay Later (made-up names, digits and references) ----------
@pytest.mark.parametrize("sender, text, expect", [
    ("JD-INDBNK", "A/c *1111 debited by Rs.139.00 towards mandate for APPLE MEDIA  on 05/11/2026.RRN:100000000001.Avl bal is Rs.450.20 -INDIAN BANK",
     dict(direction=DEBIT, amount=Decimal("139.00"), party="APPLE MEDIA", last4="1111", bank="Indian Bank", txn_date=date(2026, 11, 5))),
    ("BP-FLPKRT", "Dear Customer,\nThanks for choosing Flipkart Pay Later xxxxxxxxxx2222!\nYour order on FLIPKART for 5342.00 on 30-10-2026 "
                  "and 02:57:10 was successful.\nPlease ensure payment is completed by 05-11-2026: https://example.com/x",
     dict(direction=DEBIT, amount=Decimal("5342.00"), party="FLIPKART", last4="2222", channel=CH_CARD, is_credit_card=True,
          bank="Flipkart Pay Later")),
    ("AX-PAYLTR", "Thank you for availing Pay Later credit of Rs759.0. For more info click https://example.com/y To report misuse call 1800000000 -axio",
     dict(direction=DEBIT, amount=Decimal("759.0"), party=None, channel=CH_CARD, is_credit_card=True, bank="Axio Pay Later")),
    ("AX-AXISBK", "INR 11029.96 debited\nA/c no. XX3333\n01-11-26, 14:13:10\nUPI/P2M/100000000002/Amazon Pay Later\nNot you? SMS BLOCKUPI Cust ID to 910000000000\nAxis Bank",
     dict(direction=DEBIT, amount=Decimal("11029.96"), channel=CH_CARD_BILL, card_name="Amazon Pay Later", last4="3333")),
])
def test_reads_more_transactions(sender, text, expect):
    got = parse_bank_message(text, sender, date(2026, 11, 5))
    for key, value in expect.items():
        assert getattr(got, key) == value, (key, getattr(got, key))


def test_reads_a_card_statement_written_dr():
    got = parse_bank_message("Your statement for Axis Bank Credit Card no. XX4444 is generated.\nDue on: 12-12-26\nTotal amt: INR  Dr. 16919.09\n"
                             "Min amt due: INR  Dr. 1036.00\nPay at example.com", "AX-AXISBK", date(2026, 12, 1))
    assert (got.kind, got.amount, got.min_due, got.due_date, got.last4) == (KIND_BILL, Decimal("16919.09"), Decimal("1036.00"), date(2026, 12, 12), "4444")


def test_a_pay_later_bill_to_be_debited_is_a_bill():
    got = parse_bank_message("Your Pay Later bill of Rs 11030 will be debited on 5th of this month from registered bank a/c.\nView Bill https://example.com/z",
                             "AX-PAYLTR", date(2026, 12, 1))
    assert (got.kind, got.amount, got.due_date) == (KIND_BILL, Decimal("11030"), date(2026, 12, 5))


@pytest.mark.parametrize("text", [
    "Zepto Order ABC123 of Rs 303.00 is confirmed as COD. Any money deducted due to payment failure will be refunded in 7 days.",
    "Payment of Rs. 315.00 for zepto order ABC124 failed. If any amount was deducted, it will be refunded in 5-7 days.",
    "Apple Services has requested money from you on PhonePe.Rs.200 will be debited from your account on approving the request - https://example.com",
    "Refund of Rs.201.00 for JioMart shipment JM000 will be credited to   in 3 to 5 working days. Track it: https://example.com",
    "Blue Dart Express Ltd has requested payment of INR 539.00. You can pay through this link: https://example.com - Razorpay",
    "Thank you for purchasing Premium Standard for 99.00 INR. The receipt for your transaction is available at: https://example.com",
])
def test_skips_orders_requests_and_money_not_moved_yet(text):
    with pytest.raises(NotATransaction):
        parse_bank_message(text, "JM-SHOPPE", date(2026, 12, 1))


# ---------- one payment told twice, too far apart to be sure ----------
def _bank_credit(last4="1234", when=None):
    return {"sender": "AX-ICICIT", "source": "SMS", "received_at": (when or datetime.combine(DAY, datetime.min.time()).replace(hour=10)).isoformat(),
            "body": f"Dear Customer, Acct XX{last4} is credited with Rs 3840.00 on {DAY:%d-%b-%y} from RAVI KUMAR. UPI:631200001111-ICICI Bank."}


def _phonepe_credit(hour=13):
    return {"sender": "PhonePe", "source": "SMS", "received_at": datetime.combine(DAY, datetime.min.time()).replace(hour=hour).isoformat(),
            "body": "You received ₹3,840 from RAVI KUMAR on PhonePe"}


def test_the_same_amount_from_another_message_waits_for_the_user(client, db, asha):
    _settings(client, asha)
    first = _send(client, asha, _bank_credit())["results"][0]
    second = _send(client, asha, _phonepe_credit())["results"][0]
    assert second["status"] == "PENDING" and "may be the same" in second["reason"] and "also waiting" in second["reason"]
    # The first one now says so too, and "Record all ready" takes neither
    assert "may be the same" in db.get(BankMessage, first["id"]).reason
    assert client.post("/api/autotrack/messages/accept-all", headers=headers(asha)).json()["recorded"] == 0


def test_already_recorded_one_is_not_recorded_again_without_asking(client, db, asha):
    _settings(client, asha, mode="AUTO")
    acct = client.post("/api/accounts", json={"name": "ICICI", "last4": "7777", "kind": "SAVINGS"}, headers=headers(asha)).json()
    first = _device_send_raw(client, asha, _bank_credit("7777"))["results"][0]
    assert first["status"] == "CREATED", first["reason"]
    second = _device_send_raw(client, asha, _phonepe_credit())["results"][0]
    assert second["status"] == "PENDING" and "was already recorded" in second["reason"]
    assert len(db.scalars(select(Fund).where(Fund.amount == Decimal("3840"))).all()) == 1
    assert "may already be recorded" in _bell(db, asha)[-1]
    # The user says it is a separate payment: it is recorded
    r = client.post(f"/api/autotrack/messages/{second['id']}/accept", json={"account_id": acct["id"]}, headers=headers(asha))
    assert r.status_code == 200 and r.json()["status"] == "CREATED"


def test_same_amount_into_two_different_accounts_is_not_flagged(client, asha):
    _settings(client, asha)
    _send(client, asha, _bank_credit("1234"))
    other = _bank_credit("5678")
    other["body"] = other["body"].replace("631200001111", "631200002222")
    assert "may be the same" not in (_send(client, asha, other)["results"][0]["reason"] or "")


def _device_send_raw(client, user, *messages):
    token = client.post("/api/autotrack/device-token", headers=headers(user)).json()["token"]
    r = client.post("/api/autotrack/device/messages", headers={"X-Device-Token": token}, json={"messages": list(messages)})
    assert r.status_code == 200, r.text
    return r.json()


# ---------- wallet top-ups: the wallet says "credited", but the user's money went out ----------
TOPUP = ("Dear Customer, your Milkbasket top-up was successful! Your account has been credited with Rs. 2500.0 on "
         f"{DAY:%Y-%m-%d} 18:10:05. New Balance: Rs 2620.50. Thank you!")


@pytest.mark.parametrize("text,party", [
    (TOPUP, "Milkbasket"),
    ("Rs 500 added to your Paytm Wallet. Updated balance Rs 620.", "Paytm"),
])
def test_a_wallet_top_up_is_money_going_out(text, party):
    p = parse_bank_message(text, "JK-MLKBKT-S", DAY)
    assert (p.direction, p.party, p.wallet_topup) == (DEBIT, party, True)


@pytest.mark.parametrize("text", [
    "Top-up loan of Rs 50000 credited to your A/c XX1234",
    "Cashback of Rs 20 added to your Paytm wallet",
])
def test_loans_and_cashback_stay_money_received(text):
    assert parse_bank_message(text, "AX-HDFCBK", DAY).direction == CREDIT


def test_a_top_up_is_paid_from_the_only_bank_account(client, asha):
    _settings(client, asha)
    m = _send(client, asha, {"sender": "JK-MLKBKT-S", "body": TOPUP, "source": "SMS"})["results"][0]
    assert (m["direction"], m["suggestion"], m["account_id"], m["name"], m["category"]) == (
        "DEBIT", "EXPENSE", asha.ids["Axis Bank"], "Milkbasket", "Food")


def test_a_top_up_of_a_wallet_kept_as_an_account_is_a_transfer(client, asha):
    _settings(client, asha)
    wallet = client.post("/api/accounts", json={"name": "Milkbasket", "kind": "WALLET"}, headers=headers(asha)).json()
    m = _send(client, asha, {"sender": "JK-MLKBKT-S", "body": TOPUP, "source": "SMS"})["results"][0]
    assert (m["suggestion"], m["account_id"], m["to_account_id"]) == ("TRANSFER", asha.ids["Axis Bank"], wallet["id"])


# ---------- a bank, card or wallet that isn't one of the user's accounts: set it up, or ignore the sender ----------
def _asks(db, user):
    return db.scalars(select(Notification).where(Notification.user_id == user.id, Notification.kind == "AUTOTRACK_ACCOUNT")).all()


def test_an_unknown_account_asks_once_to_set_it_up(client, db, asha):
    _settings(client, asha)
    unknown = f"INR 80.00 debited from A/c no. XX9999 on {DMY} UPI/P2M/631234560000/TEA STALL. - Axis Bank"
    _send(client, asha, unknown, unknown.replace("80.00", "90.00").replace("631234560000", "631234560001"))
    (n,) = _asks(db, asha)
    assert "••9999" in n.message and n.sender == "AX-AXISBK"
    assert n.link == "/settings?add=SAVINGS&name=Axis+Bank&bank=Axis+Bank&last4=9999#accounts"
    # A known account asks nothing
    _send(client, asha, UPI)
    assert len(_asks(db, asha)) == 1


def test_an_account_without_its_digits_asks_whether_it_is_the_same(client, db, make_user):
    # The Axis account has no last 4 digits saved: a message naming ••7788 asks whether it is that account
    u = make_user("ravi", expense=True, upi=True)
    h = headers(u)
    axis = client.post("/api/accounts", json={"name": "Axis Bank", "kind": "SAVINGS"}, headers=h).json()
    other = client.post("/api/accounts", json={"name": "Axis Salary", "kind": "SAVINGS"}, headers=h).json()
    _settings(client, u)
    pay = f"INR 1000.00 debited A/c no. XX7788 {DMY}, 10:15:00 UPI/P2A/600000000101/SOME PERSON Not you? SMS BLOCKUPI"
    _send(client, u, pay)
    (n,) = _asks(db, u)
    assert "Is it your “Axis Bank” or “Axis Salary” account?" in n.message and f"same={axis['id']}%2C{other['id']}" in n.link
    # Yes, it's Axis Bank: the digits are saved there, and the waiting message gets the account
    r = client.post("/api/autotrack/confirm-account", json={"notification_id": n.id, "account_id": axis["id"]}, headers=h)
    assert r.status_code == 200 and r.json()["last4"] == "7788" and r.json()["filled"] == 1
    db.refresh(n)
    assert n.is_read
    msg = db.scalar(select(BankMessage).where(BankMessage.user_id == u.id))
    db.refresh(msg)
    assert msg.account_id == axis["id"]


def test_it_asks_again_only_about_something_new(client, db, make_user):
    u = make_user("ravi", expense=True, upi=True)
    client.post("/api/accounts", json={"name": "Axis Bank", "kind": "SAVINGS"}, headers=headers(u))
    _settings(client, u)
    pay = f"INR 1000.00 debited A/c no. XX7788 {DMY} UPI/P2A/600000000101/SOME PERSON"
    _send(client, u, pay, pay.replace("1000.00", "50.00").replace("600000000101", "600000000102"))
    assert len(_asks(db, u)) == 1  # the same account, unanswered: asked once
    _send(client, u, pay.replace("XX7788", "XX1111").replace("600000000101", "600000000103"))
    assert len(_asks(db, u)) == 2  # another account at the same bank: new, so asked


def test_confirming_only_takes_the_accounts_asked_about(client, db, make_user):
    u = make_user("ravi", expense=True, upi=True)
    h = headers(u)
    client.post("/api/accounts", json={"name": "Axis Bank", "kind": "SAVINGS"}, headers=h)
    cash = client.post("/api/accounts", json={"name": "Cash", "kind": "CASH"}, headers=h).json()
    _settings(client, u)
    _send(client, u, f"INR 1000.00 debited A/c no. XX7788 {DMY} UPI/P2A/600000000101/SOME PERSON")
    (n,) = _asks(db, u)
    r = client.post("/api/autotrack/confirm-account", json={"notification_id": n.id, "account_id": cash["id"]}, headers=h)
    assert r.status_code == 400
    other = make_user("sam", expense=True, upi=True)
    r = client.post("/api/autotrack/confirm-account", json={"notification_id": n.id, "account_id": cash["id"]}, headers=headers(other))
    assert r.status_code == 404


def test_an_account_whose_digits_differ_offers_a_new_one(client, db, asha):
    # Axis Bank is on file as ••1234: ••9999 is another account, so it offers to set one up (no "is it…" question)
    _settings(client, asha)
    _send(client, asha, f"INR 80.00 debited from A/c no. XX9999 on {DMY} UPI/P2M/631234560000/TEA STALL. - Axis Bank")
    (n,) = _asks(db, asha)
    assert "none of your accounts matches it" in n.message and "same=" not in n.link


def test_a_wallet_top_up_offers_a_wallet_account(client, db, asha):
    _settings(client, asha)
    _send(client, asha, {"sender": "JK-MLKBKT-S", "body": TOPUP, "source": "SMS"})
    (n,) = _asks(db, asha)
    assert n.message.startswith("A Milkbasket wallet top-up") and n.link == "/settings?add=WALLET&name=Milkbasket#accounts"


def test_an_ignored_sender_is_not_read_any_more(client, db, asha):
    _settings(client, asha)
    _send(client, asha, {"sender": "JK-MLKBKT-S", "body": TOPUP, "source": "SMS"})
    r = client.post("/api/autotrack/ignored", json={"sender": "JK-MLKBKT-S"}, headers=headers(asha))
    assert r.status_code == 201
    assert all(n.is_read for n in _asks(db, asha))
    # Another variant of the same sender, another day's top-up: kept, but not read
    later = TOPUP.replace("2500.0", "500.0")
    m = _send(client, asha, {"sender": "VM-MLKBKT", "body": later, "source": "SMS"})["results"][0]
    assert m["status"] == "IGNORED" and "ignore messages from VM-MLKBKT" in m["reason"]
    # Undone: read again
    (row,) = client.get("/api/autotrack/ignored", headers=headers(asha)).json()
    assert client.delete(f"/api/autotrack/ignored/{row['id']}", headers=headers(asha)).status_code == 204
    m = _send(client, asha, {"sender": "VM-MLKBKT", "body": later.replace("500.0", "600.0"), "source": "SMS"})["results"][0]
    assert m["status"] == "PENDING"


def test_ignoring_needs_your_own_entry(client, make_user, asha):
    other = make_user("ravi", expense=True, upi=True)
    row = client.post("/api/autotrack/ignored", json={"sender": "AX-AXISBK"}, headers=headers(asha)).json()
    assert client.delete(f"/api/autotrack/ignored/{row['id']}", headers=headers(other)).status_code == 404


# ---------- the private forwarding link (iPhone Shortcut, SMS-forwarding apps) ----------
def test_the_forwarding_link_feeds_auto_tracking_when_it_is_on(client, db, asha):
    _settings(client, asha)
    hook = client.post("/api/upi/token", headers=headers(asha)).json()["hook_path"]
    r = client.post(hook, json={"text": UPI, "sender": "AX-AXISBK"}).json()
    assert (r["via"], r["status"], r["direction"]) == ("auto-tracking", "PENDING", "DEBIT")
    msg = db.scalar(select(BankMessage).where(BankMessage.user_id == asha.id))
    assert (msg.sender, msg.account_id, msg.name) == ("AX-AXISBK", asha.ids["Axis Bank"], "SWIGGY LIMITED")
    assert _bell(db, asha)[-1].startswith("Auto-tracked: ₹250.00 spent")
    # The same message again (two automations both fired): not saved twice
    client.post(hook, json={"text": UPI, "sender": "AX-AXISBK"})
    assert len(db.scalars(select(BankMessage).where(BankMessage.user_id == asha.id)).all()) == 1


def test_the_forwarding_link_reads_any_bank_message_without_a_sender(client, db, asha):
    _settings(client, asha, mode="AUTO")
    hook = client.post("/api/upi/token", headers=headers(asha)).json()["hook_path"]
    card = f"INR 1,200.00 spent on HSBC credit Card XX4321 on {DAY:%d-%b-%y} at AMAZON. Avl Lmt: INR 50,000.00"
    r = client.post(hook, content=card, headers={"Content-Type": "text/plain"}).json()
    assert (r["via"], r["status"]) == ("auto-tracking", "CREATED")
    assert db.scalar(select(Expense).where(Expense.user_id == asha.id)).account_id == asha.ids["HSBC credit Card"]


def test_with_auto_tracking_off_the_link_stays_the_upi_tracker(client, db, asha):
    _settings(client, asha, enabled=False)
    hook = client.post("/api/upi/token", headers=headers(asha)).json()["hook_path"]
    r = client.post(hook, json={"text": UPI}).json()
    assert "via" not in r and not db.scalars(select(BankMessage)).all()


@pytest.mark.parametrize("text", [
    "You've received an IPO request from ACME WIDGETS for ₹14,625.00: Click to accept.",
    "Rs.14,625.00 blocked in your A/c XX7788 towards IPO application of ACME WIDGETS LTD. Amount will remain blocked till allotment.",
    "Your UPI mandate for ACME WIDGETS of Rs 14625.00 is successfully created and the amount is blocked.",
    "Your IPO mandate for ACME WIDGETS has been revoked. Rs 14625.00 is unblocked in A/c XX7788.",
    "ASBA: INR 14,625.00 released in A/c XX7788 for public issue of ACME WIDGETS.",
])
def test_an_ipo_mandate_is_only_blocked_money_not_spent(text):
    with pytest.raises(NotATransaction, match="IPO mandate"):
        parse_bank_message(text, "PhonePe", R)


def test_the_debit_on_ipo_allotment_is_money_spent():
    p = parse_bank_message("INR 14,625.00 debited from A/c XX7788 on allotment of IPO of ACME WIDGETS LTD.", "AXISBK", R)
    assert p.direction == DEBIT and p.amount == Decimal("14625.00") and p.last4 == "7788"


@pytest.mark.parametrize("text, amount", [
    # Some banks say the mandate was executed instead of debited
    ("Your UPI mandate for IPO of ACME WIDGETS for Rs 14625.00 has been executed from A/c XX7788.", "14625.00"),
    # Partial allotment: 2 lots blocked, 1 allotted; the amount is the one taken, not the one blocked
    ("Rs 29,250.00 blocked for IPO of ACME WIDGETS; Rs 14,625.00 debited from A/c XX7788 on allotment and the rest unblocked.",
     "14625.00"),
    ("IPO ACME WIDGETS: blocked amount Rs 29,250.00, Rs 14,625.00 debited from A/c XX7788, Rs 14,625.00 released.", "14625.00"),
    ("INR 14,625.00 debited from A/c XX7788 for IPO ACME WIDGETS. Balance blocked amount INR 14,625.00 unblocked.", "14625.00"),
])
def test_the_money_taken_on_ipo_allotment_is_recorded(text, amount):
    p = parse_bank_message(text, "AXISBK", R)
    assert p.direction == DEBIT and p.amount == Decimal(amount) and p.last4 == "7788"



def test_an_axis_debit_alert_that_starts_with_debit_is_money_spent():
    p = parse_bank_message("Debit INR 26000.00\nAxis Bank A/c XX7788\n07-12-26 10:10:32\nNEFT/MB/\nAXOMB34100000001/D\n"
                           "WhatsApp BAL to 910000000000\nNot You? SMS BLOCKALL CustID to 910000000001", "VA-AXISBK-S", R)
    assert p.direction == DEBIT and p.amount == Decimal("26000.00") and p.last4 == "7788"
    assert p.ref == "AXOMB34100000001"  # not the bank's WhatsApp number


def test_an_axis_credit_alert_that_starts_with_credit_is_money_received():
    p = parse_bank_message("Credit INR 500.00\nAxis Bank A/c XX7788\n07-12-26 10:10:32\nNEFT/RAVI KUMAR", "AXISBK", R)
    assert p.direction == CREDIT and p.amount == Decimal("500.00") and p.last4 == "7788"


def test_the_senders_bank_confirming_the_payee_was_credited_is_skipped():
    with pytest.raises(NotATransaction, match="reached the payee"):
        parse_bank_message("Your NEFT txn with Ref. No. AXOMB34100000001 for INR 26000.00 is credited to beneficiary "
                           "Ravi Kumar, A/c no. XX9911 on 07-12-26 at 10:34:53 IST - Axis Bank", "AD-AXISBK-S", R)


# ---------- money moved between the user's own bank accounts ----------
@pytest.fixture
def ravi(client, db, make_user):
    user = make_user("ravi", expense=True, upi=True)
    user.full_name = "Ravi Kumar"
    db.commit()
    ids = {}
    for name, last4 in (("Axis Bank", "1234"), ("SBI Bank", "5678")):
        r = client.post("/api/accounts", json={"name": name, "kind": "SAVINGS", "last4": last4}, headers=headers(user))
        assert r.status_code == 201, r.text
        ids[name] = r.json()["id"]
    user.ids = ids
    return user


def _at(hour, day=None):
    return datetime.combine(day or DAY, datetime.min.time()).replace(hour=hour).isoformat()


def _axis_out(hour=10, ref="AXOMB34100000001"):
    return {"sender": "VA-AXISBK-S", "source": "SMS", "received_at": _at(hour),
            "body": f"Debit INR 26000.00\nAxis Bank A/c XX1234\n{DMY} 10:10:32\nNEFT/MB/\n{ref}/D\n"
                    "WhatsApp BAL to 910000000000\nNot You? SMS BLOCKALL CustID to 910000000001"}


def _sbi_in(hour=11, day=None, party="RAVI KUMAR", ref="AXOMB34100000001"):
    d = day or DAY
    return {"sender": "VM-SBIINB", "source": "SMS", "received_at": _at(hour, d),
            "body": f"Dear Customer, your A/c X5678 is credited by Rs.26,000.00 on {d:%d%b%y} by NEFT from {party} "
                    f"Ref No {ref}. -SBI"}


def _confirmation(hour=10, last4="5678"):
    return {"sender": "AD-AXISBK-S", "source": "SMS", "received_at": _at(hour),
            "body": "Your NEFT txn with Ref. No. AXOMB34100000001 for INR 26000.00 is credited to beneficiary Ravi Kumar, "
                    f"A/c no. XX{last4} on {DMY} at 10:34:53 IST - Axis Bank"}


def _one_transfer(db, user):
    t = db.scalars(select(AccountTransfer)).one()
    assert (t.from_account_id, t.to_account_id, t.amount) == (user.ids["Axis Bank"], user.ids["SBI Bank"], Decimal("26000.00"))
    assert not db.scalars(select(Expense)).all() and not db.scalars(select(Fund)).all()
    return t


def test_a_debit_and_a_credit_between_own_accounts_are_one_transfer(client, db, ravi):
    _settings(client, ravi, mode="AUTO")
    out = _send(client, ravi, _axis_out(), _sbi_in())
    assert out["counts"] == {"CREATED": 1, "DUPLICATE": 1}, out
    _one_transfer(db, ravi)


def test_the_credit_arriving_first_works_too(client, db, ravi):
    _settings(client, ravi, mode="AUTO")
    _send(client, ravi, _sbi_in(hour=10))
    _send(client, ravi, _axis_out(hour=11))
    _one_transfer(db, ravi)


def test_review_mode_suggests_one_transfer(client, db, ravi):
    _settings(client, ravi)
    first, second = _send(client, ravi, _axis_out(), _sbi_in())["results"]
    assert first["status"] == "PENDING" and first["suggestion"] == "TRANSFER" and not first["reason"]
    assert (first["account_id"], first["to_account_id"]) == (ravi.ids["Axis Bank"], ravi.ids["SBI Bank"])
    assert second["status"] == "DUPLICATE" and "other side of a transfer" in second["reason"]
    r = client.post(f"/api/autotrack/messages/{first['id']}/accept", json={}, headers=headers(ravi))
    assert r.status_code == 200, r.text
    _one_transfer(db, ravi)


def test_the_senders_confirmation_naming_an_own_account_makes_the_debit_a_transfer(client, db, ravi):
    _settings(client, ravi, mode="AUTO")
    assert _send(client, ravi, _axis_out())["results"][0]["status"] == "CREATED"
    assert len(db.scalars(select(Expense)).all()) == 1
    conf = _send(client, ravi, _confirmation(hour=10))["results"][0]
    assert conf["status"] == "IGNORED" and "SBI Bank" in conf["reason"]
    _one_transfer(db, ravi)
    # SBI's own message, later: the other side, not money received
    assert _send(client, ravi, _sbi_in(hour=12))["results"][0]["status"] == "DUPLICATE"
    _one_transfer(db, ravi)


def test_a_confirmation_naming_someone_elses_account_changes_nothing(client, db, ravi):
    _settings(client, ravi, mode="AUTO")
    _send(client, ravi, _axis_out(), _confirmation(last4="9911"))
    assert len(db.scalars(select(Expense)).all()) == 1 and not db.scalars(select(AccountTransfer)).all()


def test_same_amount_a_day_apart_from_someone_else_only_hints(client, db, ravi):
    """A debit and an unrelated credit of the same amount: not joined without asking."""
    _settings(client, ravi, mode="AUTO")
    _send(client, ravi, _axis_out(hour=9, ref="AXOMB34100000009"))
    msg = _send(client, ravi, _sbi_in(hour=18, day=DAY + timedelta(days=1) if DAY < today_local() else DAY,
                                      party="ACME TRADERS", ref="NEFT99887766"))["results"][0]
    assert msg["status"] == "PENDING" and "other side of" in msg["reason"] and "choose Transfer" in msg["reason"]
    assert len(db.scalars(select(Expense)).all()) == 1 and not db.scalars(select(AccountTransfer)).all()


def test_a_transfer_typed_in_by_hand_is_not_counted_again(client, db, ravi):
    _settings(client, ravi, mode="AUTO")
    r = client.post("/api/accounts/transfers", json={"from_account_id": ravi.ids["Axis Bank"], "to_account_id": ravi.ids["SBI Bank"],
                                                     "amount": "26000", "transfer_date": DAY.isoformat()}, headers=headers(ravi))
    assert r.status_code in (200, 201), r.text
    msg = _send(client, ravi, _sbi_in())["results"][0]
    assert msg["status"] == "PENDING" and "Axis Bank → SBI Bank" in msg["reason"] and "may be the same" in msg["reason"]
    assert not db.scalars(select(Fund)).all()


# ---------- bank emails (banks stop SMS for small payments) ----------
# Made-up alerts in the way banks word their emails
AXIS_EMAIL = (f"<html><body><p>Dear Customer,</p><p>Thank you for banking with us. We wish to inform you that INR 80.00 has "
              f"been debited from your A/c no. XX1234 on {DAY:%d-%m-%Y} 12:00:45 IST by UPI/P2M/631234567891/CHAI POINT.</p>"
              "<p>Available balance: INR 9,920.00</p><p>Regards,<br>Axis Bank Ltd.</p><p>This is a system-generated "
              "e-mail. Please do not reply.</p></body></html>")


def _email(**over):
    return {"sender": "Axis Bank Alerts <alerts@axisbank.example>", "body": AXIS_EMAIL, "source": "EMAIL", **over}


def test_bank_for_email_by_name_or_address():
    from app.services.bank_sms import bank_for_email
    assert bank_for_email("Axis Bank Alerts") == "Axis Bank"
    assert bank_for_email("alerts@axisbank.com") == "Axis Bank"
    assert bank_for_email("InstaAlerts <alerts@hdfcbank.net>") == "HDFC Bank"
    assert bank_for_email("State Bank of India <donotreply@sbi.co.in>") == "SBI"
    assert bank_for_email("Citizen News <news@citizen.example>") is None
    assert bank_for_email("Ravi <ravi@gmail.com>") is None


def test_a_small_payment_by_email_is_recorded(client, db, asha):
    _settings(client, asha, mode="AUTO")
    msg = _send(client, asha, _email())["results"][0]
    assert msg["status"] == "CREATED", msg
    assert (msg["source"], msg["account_id"], msg["name"]) == ("EMAIL", asha.ids["Axis Bank"], "CHAI POINT")
    e = db.get(Expense, msg["expense_id"])
    assert (e.amount, e.expense_date) == (Decimal("80.00"), DAY)
    assert "<p>" not in msg["body"]


def test_email_only_from_banks_on_your_accounts(client, db, asha):
    _settings(client, asha, mode="AUTO")
    out = _send(client, asha, _email(sender="Kotak Alerts <alerts@kotak.example>"),
                _email(sender="Ravi <ravi@mail.example>", body=AXIS_EMAIL.replace("80.00", "81.00")))
    assert [m["status"] for m in out["results"]] == ["IGNORED", "IGNORED"]
    assert "only emails from the banks on your accounts" in out["results"][0]["reason"]
    assert not db.scalars(select(Expense)).all()


def test_email_over_500_is_left_to_the_sms(client, db, asha):
    _settings(client, asha, mode="AUTO")
    out = _send(client, asha, _email(body=AXIS_EMAIL.replace("INR 80.00", "INR 1,500.00")),
                _email(body=AXIS_EMAIL.replace("INR 80.00", "INR 500.00").replace("CHAI POINT", "BOOK SHOP")))
    big, five_hundred = out["results"]
    assert big["status"] == "IGNORED" and "Over ₹500" in big["reason"]
    assert five_hundred["status"] == "CREATED"


def test_email_and_sms_of_one_payment_count_once_even_hours_apart(client, asha):
    _settings(client, asha, mode="AUTO")
    sms = {"sender": "AX-AXISBK", "source": "SMS", "received_at": f"{DAY.isoformat()}T12:01:00",
           "body": f"INR 80.00 debited from A/c no. XX1234 on {DMY} UPI/P2M/631234567891/CHAI POINT - Axis Bank"}
    out = _send(client, asha, sms, _email(received_at=f"{DAY.isoformat()}T14:30:00"))
    assert [m["status"] for m in out["results"]] == ["CREATED", "DUPLICATE"]


def test_the_forwarding_link_reads_a_bank_email(client, db, asha):
    _settings(client, asha, mode="AUTO")
    hook = client.post("/api/upi/token", headers=headers(asha)).json()["hook_path"]
    r = client.post(hook, json={"text": AXIS_EMAIL, "sender": "alerts@axisbank.example"}).json()
    assert (r["via"], r["status"], r["amount"]) == ("auto-tracking", "CREATED", 80.0)
    assert db.scalar(select(BankMessage).where(BankMessage.user_id == asha.id)).source == "EMAIL"
    other = client.post(hook, json={"text": AXIS_EMAIL.replace("80.00", "79.00"), "sender": "deals@shop.example"}).json()
    assert other["status"] == "IGNORED"


def test_settings_list_the_banks_email_is_read_from(client, asha):
    out = _settings(client, asha)
    assert out["email_banks"] == ["Axis Bank", "HSBC"]
    assert {"axis", "axisbank", "hsbc"} <= set(out["email_senders"]) and "hdfc" not in out["email_senders"]
