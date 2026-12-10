"""Payments that look like buying an investment (a SIP, shares, crypto, gold, money sent to a broker), waiting to be
added to the Investments page, and adding them to a holding.

A payment is an expense whose category, name or note says so, or a transfer into an Investment-type account. Money
coming back (a fund redeemed, shares sold) is money received under a sale category or naming an investment, or a
transfer out of an Investment account: it waits to be taken off the holding it came from. Each
waits until the user adds it to a holding (an existing one, or a new one) or says it isn't an investment; either is
remembered in `investment_links`, so it is asked about once.

Only payments after the holdings' latest valuation date are asked about (at most 60 days back): anything earlier is
already in the values the user typed in.
"""

import re
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..models import Account, AccountTransfer, Expense, Fund, Holding, InvestmentLink

SRC_EXPENSE, SRC_TRANSFER = "EXPENSE", "TRANSFER"
LOOKBACK_DAYS = 60

# Words in a category, item, note or bank payee that mean buying an investment ("share" alone isn't: a dinner share)
_INVEST = re.compile(
    r"\bsip\b|mutual\s*funds?|\bmf\b|\binvest|\bstocks?\b|\bequity\b|\betfs?\b|\bipo\b|demat|\bbroker\b|"
    r"groww|zerodha|nuvama|upstox|angel\s*one|kuvera|paytm\s*money|coin\s*dcx|wazirx|crypto|bitcoin|"
    r"digital\s*gold|safegold|augmont|smallcase|nse\s*clearing|indian\s*clearing|\biccl\b|bse\s*star|bsestarmf|"
    r"\bcams\b|kfin",
    re.I,
)
# ...but fees and charges at a broker aren't a purchase
_NOT_A_PURCHASE = re.compile(r"charges?\b|\bfees?\b|\bamc\b|maintenance|brokerage|\bgst\b|penalt|\btax\b", re.I)


def looks_like_investment(*texts: str | None) -> bool:
    text = " ".join(t for t in texts if t)
    return bool(_INVEST.search(text)) and not _NOT_A_PURCHASE.search(text)


# ---------- selling: money back from an investment ----------
# Money received under this category (or one that names an investment, e.g. "Mutual funds withdrawal") is the user's
# own money coming back, not income: the Overview's "Received" leaves it out, and it waits on the Investments page to
# be taken off the holding it came from
SALE_CATEGORY = "Investment sale"
SRC_FUND = "FUND"
_SALE_WORDS = re.compile(r"redemption|redeem|\bswp\b|withdraw|sale\s+proceeds|\bsold\b|\bsell|\bsale\b", re.I)
# Earnings an investment pays out stay income
_NOT_A_SALE = re.compile(r"dividend|\bdiv\b|interest|bonus|cashback|refund", re.I)


def is_sale_category(category: str | None) -> bool:
    """A money-received category meaning money back from an investment."""
    return bool(category) and (category == SALE_CATEGORY or looks_like_investment(category)) \
        and not _NOT_A_SALE.search(category)


def looks_like_sale(*texts: str | None) -> bool:
    """Money received whose category, payer or note says it came from an investment."""
    text = " ".join(t for t in texts if t)
    return bool(_INVEST.search(text) or (_SALE_WORDS.search(text) and re.search(r"\bnse\b|\bbse\b|fund|share|stock", text, re.I))) \
        and not _NOT_A_SALE.search(text)


def sale_fund_ids(db: Session, user_id: int, rows) -> set[int]:
    """Of (id, category) rows of money received, those that are money back from an investment: taken off a holding,
    or under a sale category and not marked as income instead."""
    links = dict(db.execute(select(InvestmentLink.source_id, InvestmentLink.holding_id).where(
        InvestmentLink.user_id == user_id, InvestmentLink.source == SRC_FUND)).all())
    out = set()
    for fid, category in rows:
        if fid in links:
            if links[fid] is not None:
                out.add(fid)
        elif is_sale_category(category):
            out.add(fid)
    return out


def since_date(db: Session, user_id: int, today: date) -> date:
    """The first day asked about: the day after the latest valuation of a holding, but at most 60 days back."""
    latest = db.scalar(select(func.max(Holding.valued_on)).where(Holding.user_id == user_id, Holding.is_active.is_(True)))
    earliest = today - timedelta(days=LOOKBACK_DAYS)
    return max(earliest, latest + timedelta(days=1)) if latest else earliest


def _linked(db: Session, user_id: int, source: str) -> set[int]:
    return set(db.scalars(select(InvestmentLink.source_id).where(InvestmentLink.user_id == user_id,
                                                                  InvestmentLink.source == source)))


def pending(db: Session, user_id: int, today: date, expense_ids: list[int] | None = None,
            transfer_ids: list[int] | None = None, fund_ids: list[int] | None = None) -> tuple[date, list[dict]]:
    """Payments waiting to be added (sale False) and money back from investments waiting to be taken off a holding
    (sale True), newest first. With ids, only those (e.g. what was just saved)."""
    since = since_date(db, user_id, today)
    accounts = {a.id: a for a in db.scalars(select(Account).where(Account.user_id == user_id))}
    out: list[dict] = []
    some = expense_ids is not None or transfer_ids is not None or fund_ids is not None

    if not some or expense_ids is not None:
        q = select(Expense).where(Expense.user_id == user_id, Expense.expense_date >= since)
        if expense_ids is not None:
            q = q.where(Expense.id.in_(expense_ids or [0]))
        done = _linked(db, user_id, SRC_EXPENSE)
        for e in db.scalars(q):
            if e.id in done or not looks_like_investment(e.category, e.item_name, e.note, e.raw_name):
                continue
            acc = accounts.get(e.account_id)
            if acc and acc.kind == "INVESTMENT":  # paid out of the investment account itself: not new money in
                continue
            out.append({"source": SRC_EXPENSE, "id": e.id, "date": e.expense_date, "amount": e.amount,
                        "label": e.item_name if e.item_name == e.category else f"{e.item_name} ({e.category})",
                        "account": acc.name if acc else None, "sale": False})

    if not some or transfer_ids is not None:
        invest = {a.id for a in accounts.values() if a.kind == "INVESTMENT"}
        if invest:
            # Into an Investment account (buying), or out of one into a spendable account (selling)
            q = select(AccountTransfer).where(AccountTransfer.user_id == user_id, AccountTransfer.transfer_date >= since,
                                              or_(AccountTransfer.to_account_id.in_(invest),
                                                  AccountTransfer.from_account_id.in_(invest)))
            if transfer_ids is not None:
                q = q.where(AccountTransfer.id.in_(transfer_ids or [0]))
            done = _linked(db, user_id, SRC_TRANSFER)
            for t in db.scalars(q):
                into, out_of = t.to_account_id in invest, t.from_account_id in invest
                if t.id in done or into == out_of:
                    continue
                out.append({"source": SRC_TRANSFER, "id": t.id, "date": t.transfer_date, "amount": t.amount,
                            "label": t.note or (f"Moved to {accounts[t.to_account_id].name}" if into
                                                else f"Taken out of {accounts[t.from_account_id].name}"),
                            "account": accounts[t.from_account_id if into else t.to_account_id].name, "sale": out_of})

    if not some or fund_ids is not None:
        q = select(Fund).where(Fund.user_id == user_id, Fund.fund_date >= since)
        if fund_ids is not None:
            q = q.where(Fund.id.in_(fund_ids or [0]))
        done = _linked(db, user_id, SRC_FUND)
        for f in db.scalars(q):
            acc = accounts.get(f.account_id)
            if f.id in done or (acc and acc.kind == "INVESTMENT"):  # received into the investment account itself
                continue
            if not (is_sale_category(f.category) or looks_like_sale(f.category, f.source, f.note, f.raw_name)):
                continue
            out.append({"source": SRC_FUND, "id": f.id, "date": f.fund_date, "amount": f.amount,
                        "label": f.source if not f.category or f.source == f.category else f"{f.source} ({f.category})",
                        "account": acc.name if acc else None, "sale": True})

    out.sort(key=lambda p: (p["date"], p["id"]), reverse=True)
    return since, out


def find_payment(db: Session, source: str, source_id: int):
    """(user id, date, amount) of an expense, transfer or money received, or None."""
    model = {SRC_EXPENSE: Expense, SRC_TRANSFER: AccountTransfer, SRC_FUND: Fund}[source]
    row = db.get(model, source_id)
    if row is None:
        return None
    day = row.expense_date if source == SRC_EXPENSE else row.transfer_date if source == SRC_TRANSFER else row.fund_date
    return row.user_id, day, row.amount


def is_sale(db: Session, source: str, source_id: int) -> bool:
    """Money coming back (money received, or a transfer out of an Investment account), not a purchase."""
    if source == SRC_FUND:
        return True
    if source != SRC_TRANSFER:
        return False
    t = db.get(AccountTransfer, source_id)
    acc = db.get(Account, t.from_account_id) if t else None
    return bool(acc and acc.kind == "INVESTMENT")


def take_money(holding: Holding, amount: Decimal, units: Decimal | None = None, all_of_it: bool = False) -> Decimal:
    """Money taken out of a holding (sold, redeemed): returns the cost of what was sold. The units go down by the units
    sold; the amount invested by the same share of it (selling 40% of the units takes off 40% of the cost, or, without
    units, the share of the current value received); the current value by what was received. Selling all of it (or
    every unit) marks it sold and keeps its last figures for the record."""
    if units and holding.units and units >= holding.units:
        all_of_it = True
    if all_of_it:
        holding.is_active = False
        return holding.invested or Decimal(0)
    if units and holding.units:
        share = units / holding.units
        holding.units -= units
    elif holding.current_value:
        share = min(amount / holding.current_value, Decimal(1))
    else:
        share = None
    cost = Decimal(0)
    if holding.invested is not None and share is not None:
        cost = (holding.invested * share).quantize(Decimal("0.01"))
        holding.invested -= cost
    if holding.current_value is not None:
        holding.current_value = max(holding.current_value - amount, Decimal(0))
    return cost


def sell(db: Session, holding: Holding, amount: Decimal, units: Decimal | None = None, all_of_it: bool = False,
         day: date | None = None) -> None:
    """Take a sale off a holding, and off the line it is part of (whose figures include it)."""
    was_value = holding.current_value
    cost = take_money(holding, amount, units, all_of_it)
    if not holding.is_active and day:
        note = f"Sold {day:%d %b %Y} for ₹{amount:,.2f}"
        holding.note = f"{holding.note} · {note}"[:300] if holding.note else note
    if holding.parent_id:
        parent = db.get(Holding, holding.parent_id)
        if parent:
            if parent.invested is not None:
                parent.invested = max(parent.invested - cost, Decimal(0))
            if parent.current_value is not None:
                # A line sold in full leaves the parent's value by what it was worth; part of one, by what was received
                gone = was_value if not holding.is_active and was_value is not None else amount
                parent.current_value = max(parent.current_value - gone, Decimal(0))


def add_money(holding: Holding, amount: Decimal, units: Decimal | None = None) -> None:
    """Money put into a holding: more invested, more units if known, and (if it has a value) that much more value."""
    holding.invested = (holding.invested or Decimal(0)) + amount
    if units:
        holding.units = (holding.units or Decimal(0)) + units
    if holding.current_value is not None:
        holding.current_value += amount


def buy(db: Session, holding: Holding, amount: Decimal, units: Decimal | None = None) -> None:
    """Add a purchase to a holding, and to the line it is part of (whose figures include it)."""
    add_money(holding, amount, units)
    if holding.parent_id:
        parent = db.get(Holding, holding.parent_id)
        if parent:
            add_money(parent, amount)
