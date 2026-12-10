"""Selling an investment: the money comes back into an account as money received that isn't income, and the holding
goes down (or moves to Sold). From the holding's Sell button, or from money received (typed in or auto-tracked) that
waits on the Investments page to be taken off the holding it came from."""

from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.models import Fund, Holding, InvestmentLink
from app.services.bank_sms import CREDIT, DEBIT, CH_AUTOPAY, NotATransaction, parse_bank_message
from app.services.investments import is_sale_category, looks_like_sale
from app.timeutil import today_local

from .conftest import headers

TODAY = today_local()
D = lambda n: (TODAY - timedelta(days=n)).isoformat()  # noqa: E731


@pytest.fixture
def asha(client, make_user):
    user = make_user("asha", expense=True, upi=True)
    h = headers(user)
    r = client.post("/api/accounts", json={"name": "Axis Bank", "kind": "SAVINGS", "last4": "1234", "is_primary": True}, headers=h)
    assert r.status_code == 201, r.text
    user.h, user.axis = h, r.json()["id"]
    return user


def _holding(client, h, **body):
    r = client.post("/api/investments", json={"kind": "MUTUAL_FUND", **body}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def _fund(client, h, amount, category, source="Bank credit", days_ago=1):
    r = client.post("/api/funds", json={"fund_date": D(days_ago), "amount": amount, "source": source, "category": category},
                    headers=h)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _pending(client, h, **params):
    r = client.get("/api/investments/pending", params=params, headers=h)
    assert r.status_code == 200, r.text
    return r.json()["items"]


def _insights(client, h):
    r = client.get("/api/dashboard/insights", headers=h)
    assert r.status_code == 200, r.text
    return r.json()["sections"]["funds"]


def test_what_counts_as_money_back_from_an_investment():
    for yes in ("Investment sale", "Mutual funds Withdrawal", "Mutual fund redemption", "Stocks", "SIP"):
        assert is_sale_category(yes), yes
    for no in ("Salary", "Money received", "Dividend", "Mutual fund dividend", "Interest", None):
        assert not is_sale_category(no), no
    assert looks_like_sale("Money received", "Zerodha")
    assert looks_like_sale("Money received", "Redemption proceeds HDFC fund")
    assert not looks_like_sale("Money received", "Ramesh")
    assert not looks_like_sale("Dividend", "ITC dividend")


def test_selling_part_takes_off_the_same_share_of_units_and_cost(client, db, asha):
    h = asha.h
    fund = _holding(client, h, name="Edelweiss Mid Cap", units="200", invested="18000", current_value="22000")
    r = client.post(f"/api/investments/{fund['id']}/sell", json={"amount": "10058.09", "units": "92.249", "sold_on": D(0)}, headers=h)
    assert r.status_code == 201, r.text
    out = r.json()["holding"]
    # 92.249 of 200 units is 46.1245% of the cost
    assert Decimal(out["units"]) == Decimal("107.751") and Decimal(out["invested"]) == Decimal("9697.59")
    assert Decimal(out["current_value"]) == Decimal("11941.91") and out["is_active"] is True

    # Recorded as money received into the account, but not counted as received on the Overview
    f = db.scalars(select(Fund)).one()
    assert (f.amount, f.category, f.account_id, f.source) == (Decimal("10058.09"), "Investment sale", asha.axis, "Sold Edelweiss Mid Cap")
    assert db.scalars(select(InvestmentLink)).one().holding_id == fund["id"]
    funds = _insights(client, h)
    assert funds["this_month"] == 0 and funds["from_investments"] == 10058.09
    # Already taken off: not waiting again
    assert _pending(client, h) == []
    # The account's balance has the money
    acc = next(a for a in client.get("/api/accounts", headers=h).json() if a["id"] == asha.axis)
    assert Decimal(str(acc["balance"])) == Decimal("10058.09")


def test_selling_without_units_uses_the_share_of_the_value_and_selling_all_moves_it_to_sold(client, db, asha):
    h = asha.h
    a = _holding(client, h, name="HSBC Small Cap", invested="8000", current_value="10000")
    r = client.post(f"/api/investments/{a['id']}/sell", json={"amount": "2500", "sold_on": D(0)}, headers=h)
    out = r.json()["holding"]
    assert Decimal(out["invested"]) == Decimal("6000.00") and Decimal(out["current_value"]) == Decimal("7500")

    b = _holding(client, h, name="Axis MidCap", units="79.403", invested="9000", current_value="10083.29")
    r = client.post(f"/api/investments/{b['id']}/sell", json={"amount": "10083.29", "units": "79.403", "sold_on": D(0)}, headers=h)
    out = r.json()["holding"]
    # Every unit sold: moved to Sold with its last figures, and a note of the sale
    assert out["is_active"] is False and Decimal(out["invested"]) == 9000 and "for ₹10,083.29" in out["note"]
    page = client.get("/api/investments", headers=h).json()
    assert Decimal(page["current_value"]) == Decimal("7500")
    # Can't be sold again
    r = client.post(f"/api/investments/{b['id']}/sell", json={"amount": "1", "sold_on": D(0)}, headers=h)
    assert r.status_code == 400


def test_a_line_under_another_takes_its_parent_down_too(client, asha):
    h = asha.h
    broker = _holding(client, h, kind="STOCK", name="Zerodha", invested="50000", current_value="60000")
    tcs = _holding(client, h, kind="STOCK", name="TCS", units="10", invested="30000", current_value="36000", parent_id=broker["id"])
    client.post(f"/api/investments/{tcs['id']}/sell", json={"amount": "18500", "units": "5", "sold_on": D(0)}, headers=h)
    page = {x["name"]: x for x in client.get("/api/investments", headers=h).json()["holdings"]}
    assert Decimal(page["TCS"]["units"]) == 5 and Decimal(page["TCS"]["invested"]) == 15000
    assert Decimal(page["Zerodha"]["invested"]) == 35000 and Decimal(page["Zerodha"]["current_value"]) == 41500


def test_money_received_from_an_investment_waits_to_be_taken_off_a_holding(client, db, asha):
    h = asha.h
    fund = _holding(client, h, name="Bajaj Finserv Multi Cap", units="1000", invested="9000", current_value="12650")
    sale = _fund(client, h, "10007.02", "Mutual funds Withdrawal", days_ago=0)
    salary = _fund(client, h, "50000", "Salary", "Employer", days_ago=0)
    zerodha = _fund(client, h, "1200", "Money received", "Zerodha", days_ago=0)
    items = _pending(client, h)
    assert sorted((i["id"], i["source"], i["sale"]) for i in items) == [(sale, "FUND", True), (zerodha, "FUND", True)]
    assert _pending(client, h, fund_ids=str(salary)) == []
    # The sale category isn't counted as received; money from Zerodha is until it is taken off a holding
    assert _insights(client, h)["this_month"] == 51200

    # A payment can't be "sold", and money received can't be "added"
    r = client.post(f"/api/investments/pending/fund/{sale}", json={"action": "ADD", "holding_id": fund["id"]}, headers=h)
    assert r.status_code == 400
    r = client.post(f"/api/investments/pending/fund/{sale}", json={"action": "SELL", "holding_id": fund["id"], "units": "791.327"}, headers=h)
    assert r.status_code == 200, r.text
    held = db.get(Holding, fund["id"])
    db.refresh(held)
    assert held.units == Decimal("208.673") and held.invested == Decimal("1878.06")

    # Zerodha money was a dividend after all: it stays money received
    r = client.post(f"/api/investments/pending/fund/{zerodha}", json={"action": "SKIP"}, headers=h)
    assert r.status_code == 200 and _pending(client, h) == []
    funds = _insights(client, h)
    assert funds["this_month"] == 51200 and funds["from_investments"] == 10007.02


def test_a_transfer_out_of_an_investment_account_is_a_sale(client, asha):
    h = asha.h
    r = client.post("/api/accounts", json={"name": "Groww", "kind": "INVESTMENT"}, headers=h)
    groww = r.json()["id"]
    r = client.post("/api/accounts/transfers", json={"from_account_id": groww, "to_account_id": asha.axis, "amount": "4000",
                                                     "transfer_date": D(1)}, headers=h)
    assert r.status_code == 201, r.text
    item = _pending(client, h)[0]
    assert item["sale"] is True and item["account"] == "Axis Bank" and item["label"] == "Taken out of Groww"
    stock = _holding(client, h, kind="STOCK", name="Groww shares", invested="10000", current_value="16000")
    r = client.post(f"/api/investments/pending/transfer/{item['id']}", json={"action": "SELL", "holding_id": stock["id"]}, headers=h)
    assert r.status_code == 200 and Decimal(r.json()["holding"]["current_value"]) == 12000


# ---------- auto-tracking ----------
REDEEMED = ("INR 10058.09 credited to Axis Bank A/c XX1234 on 10-12-26 at 09:01:32 IST. Ref: NEFT/HDFCH01234567890/NSE "
            ".View bal: https://example.invalid/AXISBK/x")


def test_reads_an_exchange_paid_credit_as_an_investment_sale():
    p = parse_bank_message(REDEEMED, "VA-AXISBK-S")
    assert p.direction == CREDIT and p.investment_sale and p.amount == Decimal("10058.09")
    salary = parse_bank_message("INR 50000.00 credited to Axis Bank A/c XX1234 on 01-12-26. Ref: NEFT/SBIN0001234567/SALARY",
                                "VA-AXISBK-S")
    assert salary.direction == CREDIT and not salary.investment_sale
    div = parse_bank_message("INR 120.00 credited to A/c XX1234 on 01-12-26. Info: ACH-CR-ITC LTD DIVIDEND", "VA-AXISBK-S")
    assert not div.investment_sale


def test_reads_a_nach_sip_debit():
    p = parse_bank_message("NACH debit towards FIN XYZ INDIA INVEST for INR 5,000.00 with UMRN UTIB0000000001234567 has been "
                           "successfully processed in A/c no. XX1234 today - Axis Bank", "CP-AXISBK-S")
    assert (p.direction, p.amount, p.channel, p.last4) == (DEBIT, Decimal("5000.00"), CH_AUTOPAY, "1234")
    assert p.party == "FIN XYZ INDIA INVEST"


def test_skips_the_fund_houses_redemption_note():
    with pytest.raises(NotATransaction):
        parse_bank_message("Dear Investor, redemption of Rs. 10058.09 in Example Mid Cap Fund has been processed and paid "
                           "to your bank account.", "VM-FUNDHS")
    # The same words from the bank are its credit message
    assert parse_bank_message("INR 500.00 credited to A/c XX1234. Info: MF REDEMPTION", "VA-AXISBK-S").investment_sale


def test_auto_tracked_sale_is_recorded_as_an_investment_sale_and_waits(client, db, asha):
    h = asha.h
    r = client.put("/api/autotrack/settings", json={"enabled": True, "mode": "AUTO", "since": D(30)}, headers=h)
    assert r.status_code == 200, r.text
    r = client.post("/api/autotrack/messages", json={"messages": [{"sender": "VA-AXISBK-S", "body": REDEEMED, "source": "SMS"}]},
                    headers=h)
    assert r.status_code == 201, r.text
    msg = r.json()["results"][0]
    assert msg["status"] == "CREATED" and msg["category"] == "Investment sale"
    f = db.get(Fund, msg["fund_id"])
    assert (f.category, f.source, f.account_id) == ("Investment sale", "Investment sale", asha.axis)
    assert [i["id"] for i in _pending(client, h)] == [f.id]
