"""Auto-tracking: turn the bank messages the phone app sends into expenses, money received and transfers.

For each message (see bank_sms.py for reading it) this works out:
- whether it was already recorded: the same message sent twice, the same reference number, the SMS and the bank
  app's notification about one payment, a card bill payment seen from both the bank and the card side, or a record
  with the same date and amount added by hand or imported;
- which of the user's accounts it is about: by the last digits of the account or card, else by the bank's name;
- what to record: an expense, money received, or a transfer (a card bill paid from the bank, cash from an ATM);
- its name and category: the user's transaction aliases first, else a guess from the merchant's name.

In REVIEW mode everything waits for the user to accept it. In AUTO mode a transaction is recorded straight away when
every part is known and nothing suggests it is already recorded; anything uncertain still waits for review.
"""

import hashlib
import html
from urllib.parse import urlencode
import re
import secrets
from datetime import date, datetime, timedelta
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..accounting.engine import get_books, is_locked
from ..models import (
    MSG_BILL, MSG_CREATED, AutoTrackIgnore, MSG_DISMISSED, MSG_DUPLICATE, MSG_FAILED, MSG_IGNORED, MSG_PENDING, UPI_CREATED, Account,
    AccountTransfer, BankMessage, Expense, Fund, Notification, UpiEvent, User,
)
from ..timeutil import now_local, today_local
from . import split_payees
from .accounts import resolve_account
from .aliases import label_new
from .report_style import rupees
from .bank_sms import (
    CH_ATM, CH_CARD, CH_CARD_BILL, CH_UPI, CREDIT, DEBIT, KIND_BILL, NotATransaction, ParsedBank, ToBeneficiary, Unreadable,
    EMAIL_BANKS, bank_for_email, guess_category, parse_bank_message,
)
from .budgets import check_budgets
from .cards import SRC_SMS, save_bill
from .investments import SALE_CATEGORY

MODE_REVIEW, MODE_AUTO = "REVIEW", "AUTO"
SUG_EXPENSE, SUG_INCOME, SUG_TRANSFER = "EXPENSE", "INCOME", "TRANSFER"
MAX_BODY = 1000
SOURCE_EMAIL = "EMAIL"
# Banks still send an SMS for bigger payments (Axis stops SMS only for transactions up to ₹500, from January 2027):
# an email is read only for these small ones, so a payment isn't told twice
EMAIL_MAX_AMOUNT = Decimal("500")
# An email can arrive well after the SMS or app alert for the same payment (mail apps check every few minutes)
EMAIL_LATE = timedelta(hours=3)
CARD_KIND = "CREDIT_CARD"


# ---------- the phone's token ----------
def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_device_token(user: User) -> str:
    token = secrets.token_urlsafe(32)
    user.autotrack_token_hash = hash_token(token)
    user.autotrack_token_hint = token[-4:]
    return token


def user_for_device_token(db: Session, token: str | None) -> User | None:
    if not token or len(token) > 200:
        return None
    return db.scalar(select(User).where(User.autotrack_token_hash == hash_token(token)))


def default_since(db: Session, user_id: int) -> date:
    """Start after what is already in the records: the latest expense or money received (or 90 days back)."""
    latest = max(
        (d for d in (
            db.scalar(select(func.max(Expense.expense_date)).where(Expense.user_id == user_id)),
            db.scalar(select(func.max(Fund.fund_date)).where(Fund.user_id == user_id)),
        ) if d),
        default=None,
    )
    floor = today_local() - timedelta(days=90)
    return min(max(latest, floor), today_local()) if latest else floor


# ---------- accounts ----------
def _words(text: str | None) -> set[str]:
    return {w for w in re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).split() if len(w) > 1 and w not in {"bank", "card", "credit", "the", "of", "and", "upi", "payment"}}


def match_account(accounts: list[Account], last4: str | None, bank: str | None, *, card: bool | None = None,
                  name: str | None = None) -> Account | None:
    """The one account the message is about, or None when it isn't clear.

    By the last digits first (the account's, or its debit card's: the user enters them in Settings → Bank accounts),
    then by the card's or bank's name. `card` True / False keeps only credit cards / only other accounts when that
    narrows it down."""
    active = [a for a in accounts if a.is_active]

    def narrow(found: list[Account]) -> Account | None:
        if card is not None:
            kind = [a for a in found if (a.kind == CARD_KIND) == card]
            found = kind or found
        return found[0] if len(found) == 1 else None

    if last4:
        found = [a for a in active if _digits_match(a, last4)]
        hit = narrow(found)
        if hit:
            return hit
    # By name: an account whose own last digits are on file and differ is another account at the same bank
    named = [a for a in active if not (last4 and (a.last4 or a.card_last4))]
    for hint in (name, bank):
        words = _words(hint)
        if not words:
            continue
        found = [a for a in named if words <= _words(f"{a.name} {a.bank or ''}")]
        hit = narrow(found)
        if hit:
            return hit
        if found:
            continue  # more than one account fits: not clear which
        # The message names it more fully than the account does ("Scapia Federal Credit Card" for an account called
        # "Scapia credit card"): every word of the account's name is in the message's
        found = [a for a in named if (own := _words(f"{a.name} {a.bank or ''}")) and own <= words]
        hit = narrow(found)
        if hit:
            return hit
    return None


# ---------- recording ----------
def _received(value: datetime | None) -> datetime:
    now = now_local()
    return now if value is None or value > now + timedelta(minutes=5) else value


def _body_hash(user_id: int, sender: str | None, body: str, received: datetime) -> str:
    flat = " ".join(body.split()).lower()
    return hashlib.sha256(f"{user_id}|{(sender or '').upper()}|{flat}|{received.date()}".encode()).hexdigest()


def _possible_existing(db: Session, user_id: int, parsed: ParsedBank | BankMessage, suggestion: str,
                       account_id: int | None = None) -> str | None:
    """A record with the same date and amount already exists (added by hand or imported): say which."""
    if suggestion == SUG_EXPENSE:
        row = db.scalar(select(Expense).where(Expense.user_id == user_id, Expense.expense_date == parsed.txn_date,
                                              Expense.amount == parsed.amount).limit(1))
        return (row and f"An expense of {row.amount} on {row.expense_date:%d %b} ('{row.item_name}') may be the same"
                or _transfer_covering(db, user_id, parsed, account_id))
    if suggestion == SUG_INCOME:
        row = db.scalar(select(Fund).where(Fund.user_id == user_id, Fund.fund_date == parsed.txn_date,
                                           Fund.amount == parsed.amount).limit(1))
        return (row and f"Money received of {row.amount} on {row.fund_date:%d %b} ('{row.source}') may be the same"
                or _transfer_covering(db, user_id, parsed, account_id))
    row = db.scalar(select(AccountTransfer).where(
        AccountTransfer.user_id == user_id, AccountTransfer.amount == parsed.amount,
        AccountTransfer.transfer_date.between(parsed.txn_date - timedelta(days=5), parsed.txn_date + timedelta(days=5))).limit(1))
    return row and f"A transfer of {row.amount} on {row.transfer_date:%d %b} may be the same"


def _transfer_covering(db: Session, user_id: int, parsed: ParsedBank | BankMessage, account_id: int | None) -> str | None:
    """Money out of (or into) this account that a transfer between the user's accounts already records: the debit of
    a transfer typed in by hand, say, isn't spending."""
    if not account_id:
        return None
    side = AccountTransfer.from_account_id if parsed.direction == DEBIT else AccountTransfer.to_account_id
    row = db.scalar(select(AccountTransfer).where(
        AccountTransfer.user_id == user_id, AccountTransfer.amount == parsed.amount, side == account_id,
        AccountTransfer.transfer_date.between(parsed.txn_date - timedelta(days=PAIR_DAYS), parsed.txn_date + timedelta(days=PAIR_DAYS))).limit(1))
    if not row:
        return None
    names = {a.id: a.name for a in db.scalars(select(Account).where(Account.id.in_((row.from_account_id, row.to_account_id))))}
    return (f"A transfer of {row.amount} on {row.transfer_date:%d %b} ({names.get(row.from_account_id, '?')} → "
            f"{names.get(row.to_account_id, '?')}) may be the same")


def _duplicate_of(db: Session, user: User, parsed: ParsedBank, received: datetime, source: str = "SMS") -> str | None:
    live = (MSG_CREATED, MSG_PENDING)
    if parsed.ref:
        hit = db.scalar(select(BankMessage.id).where(
            BankMessage.user_id == user.id, BankMessage.ref == parsed.ref, BankMessage.direction == parsed.direction,
            BankMessage.status.in_(live)))
        if hit:
            return "Already recorded (same reference number)"
        if db.scalar(select(UpiEvent.id).where(UpiEvent.user_id == user.id, UpiEvent.ref == parsed.ref,
                                               UpiEvent.status == UPI_CREATED)):
            return "Already recorded by the UPI tracker"
    # The SMS and the bank app's notification about one payment arrive minutes apart; an email may come hours later
    near = db.scalars(select(BankMessage).where(
        BankMessage.user_id == user.id, BankMessage.status.in_(live), BankMessage.amount == parsed.amount,
        BankMessage.direction == parsed.direction, BankMessage.txn_date == parsed.txn_date,
        BankMessage.received_at.between(received - EMAIL_LATE, received + EMAIL_LATE))).all()
    for other in near:
        late_ok = SOURCE_EMAIL in (source, other.source)
        if not late_ok and _apart(other.received_at, received) > timedelta(minutes=10):
            continue
        if not (other.last4 and parsed.last4) or other.last4 == parsed.last4:
            return f"Same transaction as an earlier message ({other.source.lower()})"
    return None


# How far apart (in days) two messages about the same amount may be and still look like one payment told twice
TWIN_DAYS = 1


def _twin_of(db: Session, user: User, msg: BankMessage, parsed: ParsedBank) -> BankMessage | None:
    """Another message (recorded or waiting) for the same amount, the same way, a day or so apart: often one payment
    told twice (the bank's SMS and PhonePe's, say) arriving too far apart to be sure. The user decides."""
    rows = db.scalars(select(BankMessage).where(
        BankMessage.user_id == user.id, BankMessage.status.in_((MSG_CREATED, MSG_PENDING)),
        BankMessage.amount == parsed.amount, BankMessage.direction == parsed.direction,
        BankMessage.txn_date.between(parsed.txn_date - timedelta(days=TWIN_DAYS), parsed.txn_date + timedelta(days=TWIN_DAYS)),
    ).order_by(BankMessage.status, BankMessage.id.desc())).all()
    for other in rows:
        # Both name their account and they differ: two payments
        if other is not msg and not (other.last4 and parsed.last4 and other.last4 != parsed.last4):
            return other
    return None


def _twin_reason(other: BankMessage) -> str:
    where = other.sender or other.source.lower()
    if other.status == MSG_CREATED:
        return (f"{_one_line(other)} on {other.txn_date:%d %b} was already recorded from another message ({where}): "
                "this may be the same payment. Record it only if it is a separate one.")
    return (f"{_one_line(other)} on {other.txn_date:%d %b} is also waiting, from another message ({where}): "
            "they may be the same payment. Record only one, unless they are separate payments.")


def _card_bill_pair(db: Session, user: User, parsed: ParsedBank) -> BankMessage | None:
    """The other side of a card bill payment: the bank's debit for a card's 'payment received', or the reverse."""
    other_dir = DEBIT if parsed.direction == CREDIT else CREDIT
    return db.scalar(select(BankMessage).where(
        BankMessage.user_id == user.id, BankMessage.channel == CH_CARD_BILL, BankMessage.direction == other_dir,
        BankMessage.amount == parsed.amount, BankMessage.status.in_((MSG_CREATED, MSG_PENDING)),
        BankMessage.txn_date.between(parsed.txn_date - timedelta(days=5), parsed.txn_date + timedelta(days=5)),
    ).order_by(BankMessage.id.desc()).limit(1))


# Accounts a UPI payment can come from
BANK_KINDS = ("SAVINGS", "CURRENT", "SALARY")
# How far apart (in days) the two sides of a transfer between the user's accounts may be (NEFT can take a day)
PAIR_DAYS = 2
# Both messages arriving this close together makes them one transfer without asking
PAIR_SURE = timedelta(hours=3)


def _bank_account(accounts: list[Account], account_id: int | None) -> Account | None:
    a = next((a for a in accounts if a.id == account_id), None) if account_id else None
    return a if a and a.is_active and a.kind in BANK_KINDS else None


def _names_self(user: User, *parties: str | None) -> bool:
    """The other party is the user: "self", or their own name ("credited to Ravi Kumar" when they are Ravi Kumar)."""
    mine = _words(user.full_name)
    return any(p and (re.search(r"\bself\b", p, re.I) or (len(mine) >= 2 and mine <= _words(p))) for p in parties)


def _apart(a: datetime, b: datetime) -> timedelta:
    return abs(a.replace(tzinfo=None) - b.replace(tzinfo=None))


def _transfer_pair(db: Session, user: User, msg: BankMessage, parsed: ParsedBank,
                   accounts: list[Account]) -> tuple[BankMessage, bool] | None:
    """The other side of money moved between two of the user's bank accounts: a debit from one and a credit of the
    same amount to another, a day or two apart. Returns that message and whether it is sure to be the same money
    (the same reference, both arriving within a few hours, or the payee is the user), or None."""
    if msg.suggestion not in (SUG_EXPENSE, SUG_INCOME) or parsed.channel in (CH_CARD_BILL, CH_ATM, CH_CARD) \
            or not _bank_account(accounts, msg.account_id):
        return None
    rows = db.scalars(select(BankMessage).where(
        BankMessage.user_id == user.id, BankMessage.status.in_((MSG_CREATED, MSG_PENDING)), BankMessage.id != (msg.id or 0),
        BankMessage.amount == parsed.amount, BankMessage.direction == (DEBIT if parsed.direction == CREDIT else CREDIT),
        BankMessage.txn_date.between(parsed.txn_date - timedelta(days=PAIR_DAYS), parsed.txn_date + timedelta(days=PAIR_DAYS)),
    ).order_by(BankMessage.id.desc())).all()
    for other in rows:
        if other.suggestion == SUG_TRANSFER:
            # Already a transfer (the sender's bank said whose account it reached): this is its other end
            end = other.to_account_id if parsed.direction == CREDIT else other.account_id
            if other.channel not in (CH_CARD_BILL, CH_ATM) and end == msg.account_id:
                return other, True
            continue
        if other.suggestion not in (SUG_EXPENSE, SUG_INCOME) or other.channel in (CH_CARD_BILL, CH_ATM, CH_CARD) \
                or not _bank_account(accounts, other.account_id) or other.account_id == msg.account_id:
            continue
        sure = bool((parsed.ref and parsed.ref == other.ref) or _apart(msg.received_at, other.received_at) <= PAIR_SURE
                    or _names_self(user, parsed.party, other.party))
        return other, sure
    return None


def _make_transfer(db: Session, user: User, msg: BankMessage, from_id: int, to_id: int, accounts: list[Account]) -> bool:
    """Turn a message read as spending or money received into a transfer between two of the user's accounts. One
    already recorded (automatic mode) has its expense / money received replaced by the transfer; one the user
    recorded themselves in review mode is left as they chose. Returns whether it was turned."""
    record = None
    if msg.status == MSG_CREATED:
        if user.autotrack_mode != MODE_AUTO:
            return False
        record = db.get(Expense, msg.expense_id) if msg.expense_id else db.get(Fund, msg.fund_id) if msg.fund_id else None
        if record is None or record.amount != msg.amount or is_locked(get_books(db, user.id), msg.txn_date):
            return False
    names = {a.id: a.name for a in accounts}
    if record is not None:
        msg.expense_id = msg.fund_id = None
        db.delete(record)
        db.flush()
    msg.suggestion, msg.account_id, msg.to_account_id, msg.category = SUG_TRANSFER, from_id, to_id, None
    msg.name = f"{names.get(from_id, 'Account')} → {names.get(to_id, 'Account')}"[:100]
    if record is not None:
        create_record(db, user, msg)
        return True
    msg.reason = _missing(msg) or _possible_existing(db, user.id, msg, SUG_TRANSFER)
    if not msg.reason and user.autotrack_mode == MODE_AUTO:
        try:
            create_record(db, user, msg)
        except HTTPException as e:
            msg.reason = str(e.detail)
    return True


def _join_transfer(db: Session, user: User, msg: BankMessage, other: BankMessage, accounts: list[Account]) -> bool:
    """This message and an earlier one are the two sides of one transfer: the earlier one becomes (or already is) the
    transfer and this one is marked as its other side. Returns False when the earlier one is left as it was."""
    if other.suggestion != SUG_TRANSFER:
        debit, credit = (msg, other) if msg.direction == DEBIT else (other, msg)
        if not _make_transfer(db, user, other, debit.account_id, credit.account_id, accounts):
            return False
    msg.status, msg.reason = MSG_DUPLICATE, f"The other side of a transfer between your accounts ({other.name})"[:300]
    msg.suggestion, msg.account_id, msg.to_account_id = SUG_TRANSFER, other.account_id, other.to_account_id
    return True


def _pair_hint(other: BankMessage) -> str:
    return (f"This may be the other side of {_one_line(other)} on {other.txn_date:%d %b} ({other.sender or other.source.lower()}): "
            "if you moved money between your own accounts, choose Transfer")[:300]


def _beneficiary_confirmed(db: Session, user: User, msg: BankMessage, e: ToBeneficiary) -> None:
    """The sender's bank says the transfer reached an account: when that is one of the user's own, the debit is a
    transfer to it (and the credit message from that bank, when it comes, its other side)."""
    accounts = list(db.scalars(select(Account).where(Account.user_id == user.id)))
    to = next((a for a in accounts if a.is_active and a.kind in BANK_KINDS and _digits_match(a, e.last4)), None) \
        if e.last4 and e.amount else None
    if not to:
        return
    rows = db.scalars(select(BankMessage).where(
        BankMessage.user_id == user.id, BankMessage.status.in_((MSG_CREATED, MSG_PENDING)), BankMessage.direction == DEBIT,
        BankMessage.amount == e.amount, BankMessage.suggestion == SUG_EXPENSE, BankMessage.account_id.is_not(None),
        BankMessage.account_id != to.id, BankMessage.received_at >= msg.received_at - timedelta(days=PAIR_DAYS),
    ).order_by(BankMessage.id.desc())).all()
    debit = next((r for r in rows if e.ref and r.ref == e.ref), None) \
        or next((r for r in rows if _apart(r.received_at, msg.received_at) <= PAIR_SURE), None)
    if debit and _bank_account(accounts, debit.account_id) and _make_transfer(db, user, debit, debit.account_id, to.id, accounts):
        msg.reason = f"Your transfer reached your {to.name} account: recorded as a transfer ({debit.name})"[:300]


def _suggest(db: Session, user: User, msg: BankMessage, parsed: ParsedBank, accounts: list[Account]) -> None:
    """Fill in what to record: the kind of record, its accounts, name and category."""
    own = match_account(accounts, parsed.last4, parsed.bank, card=parsed.is_credit_card)
    msg.name = parsed.label
    if parsed.channel == CH_CARD_BILL:
        msg.suggestion = SUG_TRANSFER
        if parsed.direction == DEBIT:  # paid from the bank, to the card
            msg.account_id = own.id if own else None
            card = match_account(accounts, None, None, card=True, name=parsed.card_name)
            msg.to_account_id = card.id if card else None
        else:  # the card says the payment arrived
            own = own or match_account(accounts, None, None, card=True, name=parsed.card_name)
            msg.to_account_id = own.id if own else None
        msg.name = f"Card bill{' – ' + parsed.card_name if parsed.card_name else ''}"[:100]
        return
    if own is None and (parsed.channel == CH_UPI or parsed.wallet_topup) and not parsed.last4 and not parsed.is_credit_card:
        # UPI apps and wallets don't say which account paid: with only one bank account, it's that one
        banks = [a for a in accounts if a.is_active and a.kind in BANK_KINDS]
        own = banks[0] if len(banks) == 1 else None
    if parsed.wallet_topup and parsed.party:
        # A top-up of a wallet the user keeps as an account: money moved from the bank to it
        key = parsed.party.lower()
        wallet = next((a for a in accounts if a.is_active and a.kind == "WALLET" and (key in a.name.lower() or a.name.lower() in key)), None)
        if wallet:
            msg.suggestion, msg.account_id, msg.to_account_id = SUG_TRANSFER, own and own.id, wallet.id
            msg.name = f"{parsed.party} top-up"[:100]
            return
    if parsed.channel == CH_ATM:
        cash = [a for a in accounts if a.is_active and a.kind == "CASH"]
        if len(cash) == 1:
            msg.suggestion, msg.account_id, msg.to_account_id, msg.name = SUG_TRANSFER, own and own.id, cash[0].id, "ATM withdrawal"
            return
    msg.account_id = own.id if own else None
    if parsed.direction == DEBIT:
        msg.suggestion = SUG_EXPENSE
        msg.category = "Cash withdrawal" if parsed.channel == CH_ATM else guess_category(parsed.party or parsed.bank)
    else:
        msg.suggestion = SUG_INCOME
        # Money back from an investment: recorded as an investment sale, which waits on the Investments page to be
        # taken off the holding it came from, and isn't counted as income
        msg.category = SALE_CATEGORY if parsed.investment_sale else None
        if parsed.investment_sale and not parsed.party:
            msg.name = SALE_CATEGORY


def _missing(msg: BankMessage) -> str | None:
    if msg.suggestion == SUG_TRANSFER:
        if not msg.account_id or not msg.to_account_id:
            return "Choose both accounts for this transfer"
        if msg.account_id == msg.to_account_id:
            return "The transfer's two accounts are the same"
    elif not msg.account_id:
        return ("Which account? Add its last 4 digits (or its debit card's) in Settings → Bank accounts so it's found "
                "next time")
    return None


# ---------- senders the user chose to ignore ----------
_SENDER_CODE = re.compile(r"^(?:[A-Z]{2}-)?([A-Z0-9]{3,9})(?:-[A-Z])?$")


def sender_key(sender: str | None) -> str | None:
    """The sender without its operator prefix and type suffix ("JK-MLKBKT-S", "VM-MLKBKT" -> "MLKBKT")."""
    s = " ".join((sender or "").split()).upper()
    m = _SENDER_CODE.match(s)
    return (m.group(1) if m else s)[:40] or None


def is_ignored(db: Session, user_id: int, sender: str | None) -> bool:
    key = sender_key(sender)
    return bool(key) and db.scalar(select(AutoTrackIgnore.id).where(
        AutoTrackIgnore.user_id == user_id, AutoTrackIgnore.sender_key == key).limit(1)) is not None


def ignore_sender(db: Session, user: User, sender: str) -> AutoTrackIgnore:
    key = sender_key(sender)
    if not key:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Which sender?")
    row = db.scalar(select(AutoTrackIgnore).where(AutoTrackIgnore.user_id == user.id, AutoTrackIgnore.sender_key == key))
    if not row:
        row = AutoTrackIgnore(user_id=user.id, sender_key=key, sender=sender.strip()[:80])
        db.add(row)
        # Its "set up an account?" questions are answered
        for n in db.scalars(select(Notification).where(Notification.user_id == user.id, Notification.kind == ACCOUNT_KIND,
                                                       Notification.is_read.is_(False))):
            if sender_key(n.sender) == key:
                n.is_read = True
        db.flush()
    return row


# ---------- "set up this account?" ----------
ACCOUNT_KIND = "AUTOTRACK_ACCOUNT"


def _offer_account(db: Session, user: User, msg: BankMessage, parsed: ParsedBank, accounts: list[Account]) -> None:
    """A message about a bank account, card or wallet that none of the user's accounts is: ask (once per sender)
    whether to set it up, or to ignore that sender's messages from now on."""
    if parsed.channel == CH_CARD_BILL or not msg.sender:
        return
    active = [a for a in accounts if a.is_active]
    same: list[Account] = []
    if parsed.wallet_topup:
        name = parsed.party
        if not name or name == "Wallet top-up":
            return
        if any(a.kind == "WALLET" and (name.lower() in a.name.lower() or a.name.lower() in name.lower()) for a in active):
            return
        kind, bank, last4 = "WALLET", None, None
        text = (f"A {name} wallet top-up ({rupees(parsed.amount)}) was read from your messages. Set up {name} as a wallet "
                "account to follow its balance (top-ups then move money into it), or ignore these messages from now on.")
    else:
        if not (parsed.last4 or parsed.bank):
            return
        if parsed.last4 and any(_digits_match(a, parsed.last4) for a in active):
            return
        bank_words = _words(parsed.bank)
        if not parsed.last4 and bank_words and any(bank_words <= _words(f"{a.name} {a.bank or ''}") for a in active):
            return
        name, bank, last4 = parsed.bank or "Bank account", parsed.bank, parsed.last4
        kind = CARD_KIND if parsed.is_credit_card else "SAVINGS"
        which = parsed.bank or "a bank"
        if last4:
            which += f" {'card' if parsed.is_credit_card else 'a/c'} ••{last4}"
        # Accounts at that bank (of the same sort) with no digits on file may be this one: the user is asked which,
        # since they may also have a second account there
        same = [a for a in active if bank_words and bank_words <= _words(f"{a.name} {a.bank or ''}")
                and not (a.last4 or a.card_last4) and (a.kind == CARD_KIND) == bool(parsed.is_credit_card)] if last4 else []
        if same:
            names = " or ".join(f"“{a.name}”" for a in same[:3])
            text = (f"A payment message from {which} ({rupees(parsed.amount)}) was read. Is it your {names} account? "
                    f"If yes, ••{last4} is saved on it so its payments are matched from now on. If it's another account, "
                    "set it up.")
        else:
            text = (f"A payment message from {which} ({rupees(parsed.amount)}) was read, but none of your accounts "
                    "matches it. Set up this account (or add these last digits to the one you have), or ignore these "
                    "messages from now on.")
    # Asked once for each new thing: this sender with these digits (or this wallet), answered or not
    key = (sender_key(msg.sender), last4 or name.lower())
    asked = db.execute(select(Notification.sender, Notification.link).where(Notification.user_id == user.id,
                                                                            Notification.kind == ACCOUNT_KIND)).all()
    if any(_ask_key(s, link) == key for s, link in asked):
        return
    params = {k: v for k, v in {"add": kind, "name": name, "bank": bank, "last4": last4}.items() if v}
    if not parsed.wallet_topup and same:
        params["same"] = ",".join(str(a.id) for a in same[:3])
        # A debit card's digits go to the card's field, the account's to the account's
        if parsed.channel == CH_CARD and not parsed.is_credit_card:
            params["field"] = "card_last4"
    link = "/settings?" + urlencode(params) + "#accounts"
    db.add(Notification(user_id=user.id, kind=ACCOUNT_KIND, message=text[:500], link=link[:300], sender=msg.sender[:80]))


def _ask_key(sender: str | None, link: str | None) -> tuple:
    """What an earlier "set up / is it your account?" question was about: its sender and digits (or wallet name)."""
    from urllib.parse import parse_qs, urlsplit

    q = {k: v[0] for k, v in parse_qs(urlsplit(link or "").query).items()}
    return sender_key(sender), q.get("last4") or (q.get("name") or "").lower()


def confirm_account(db: Session, user: User, notification_id: int, account_id: int) -> tuple[Account, int]:
    """The user says the account a "Is it your … account?" question names is theirs: its last digits are saved on it,
    and waiting messages with those digits get it. Returns the account and how many messages were filled in."""
    from urllib.parse import parse_qs, urlsplit

    n = db.get(Notification, notification_id)
    if not n or n.user_id != user.id or n.kind != ACCOUNT_KIND or not n.link:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    q = {k: v[0] for k, v in parse_qs(urlsplit(n.link).query).items()}
    if str(account_id) not in (q.get("same") or "").split(","):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "That isn't one of the accounts this question was about")
    account = db.get(Account, account_id)
    digits = q.get("last4") or ""
    if not account or account.user_id != user.id or not re.fullmatch(r"\d{4}", digits):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "That account can't be updated")
    field = "card_last4" if q.get("field") == "card_last4" else "last4"
    current = getattr(account, field)
    if current and current != digits:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"{account.name} already has other last digits (••{current})")
    setattr(account, field, digits)
    n.is_read = True
    db.flush()
    filled = fill_waiting(db, user.id, account)
    return account, filled


def _bank_key(name: str | None) -> str:
    """"Axis Bank" -> "axis", "Bank of Baroda" -> "ofbaroda": a bank's name without the word bank, spaces or dots."""
    return re.sub(r"[^a-z0-9]+", "", re.sub(r"\bbank\b", " ", (name or "").lower()))


def bank_on_accounts(accounts: list[Account], bank: str | None) -> bool:
    """One of the user's accounts is with this bank (by the bank set on it, or the bank named in its name)."""
    key = _bank_key(bank)
    if not key:
        return False
    for a in accounts:
        if not a.is_active:
            continue
        own, named = _bank_key(a.bank), _bank_key(a.name)
        if own and (own == key or (len(key) >= 3 and key in own) or (len(own) >= 3 and own in key)):
            return True
        if named and len(key) >= 3 and key in named:
            return True
    return False


def account_banks(accounts: list[Account]) -> list[str]:
    """The banks on the user's accounts still in use: the bank set on each, or one its name gives ("Axis Savings")."""
    return sorted({(a.bank or "").strip() or bank_for_email(a.name) or "" for a in accounts if a.is_active} - {""})


def email_sender_words(accounts: list[Account]) -> list[str]:
    """What the phone looks for in an email notification's sender to read it: every way the user's banks name
    themselves in email ("hdfc", "hdfcbank", "state bank of india"…). An empty list means no email is read."""
    words = set()
    for bank in account_banks(accounts):
        known = bank_for_email(bank)
        words.update(key for key, name in EMAIL_BANKS if known and name == known)
        if len(key := _bank_key(bank)) >= 3:
            words.add(key)
    return sorted(words)


def email_text(body: str) -> str:
    """An email as plain lines: tags, styles and spacing removed (bank alerts are often HTML)."""
    body = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", body or "")
    body = re.sub(r"(?i)<br\s*/?>|</(?:p|div|tr|li|h\d)>", "\n", body)
    body = html.unescape(re.sub(r"<[^>]+>", " ", body))
    lines = (" ".join(line.split()) for line in body.splitlines())
    return "\n".join(line for line in lines if line)


def record_message(db: Session, user: User, sender: str | None, body: str, received_at: datetime | None,
                   source: str) -> tuple[BankMessage, bool]:
    """Save one message and act on it (the caller commits). Returns (message, is_new): a message already received
    (same sender, text and day) isn't saved again."""
    email = source == SOURCE_EMAIL
    body = (email_text(body) if email else (body or "")).strip()[:MAX_BODY]
    received = _received(received_at)
    digest = _body_hash(user.id, sender, body, received)
    seen = db.scalar(select(BankMessage).where(BankMessage.user_id == user.id, BankMessage.body_hash == digest).limit(1))
    if seen:
        return seen, False
    msg = BankMessage(user_id=user.id, received_at=received, source=source, sender=(sender or "")[:80] or None,
                      body=body, body_hash=digest, status=MSG_IGNORED)
    db.add(msg)
    if not user.autotrack_enabled:
        msg.reason = "Auto-tracking is turned off"
        db.flush()
        return msg, True
    if is_ignored(db, user.id, sender):
        msg.reason = f"You chose to ignore messages from {sender}"
        db.flush()
        return msg, True
    # Email is read only from the banks on the user's accounts; anything else is dropped
    accounts = list(db.scalars(select(Account).where(Account.user_id == user.id)))
    if email and not bank_on_accounts(accounts, bank_for_email(sender)):
        msg.reason = (f"An email from {sender or 'an unknown sender'}: only emails from the banks on your accounts "
                      "are read")
        db.flush()
        return msg, True
    try:
        parsed = parse_bank_message(body, sender, received.date(), email=email)
    except ToBeneficiary as e:
        msg.reason = str(e)
        db.flush()
        _beneficiary_confirmed(db, user, msg, e)
        db.flush()
        return msg, True
    except NotATransaction as e:
        msg.reason = str(e)
        db.flush()
        return msg, True
    except Unreadable as e:
        msg.status, msg.reason = MSG_FAILED, f"{e}. Add it by hand if it is a transaction."
        db.flush()
        return msg, True

    for attr in ("kind", "direction", "channel", "amount", "bank", "last4", "ref", "balance", "txn_date", "due_date", "min_due"):
        setattr(msg, attr, getattr(parsed, attr))
    msg.party = parsed.party and parsed.party[:120]
    msg.vpa = parsed.vpa and parsed.vpa[:100]
    if email and parsed.amount > EMAIL_MAX_AMOUNT:
        msg.reason = f"Over ₹{EMAIL_MAX_AMOUNT:,.0f}: emails are read only for small payments; the bank's SMS records this one"
        db.flush()
        return msg, True

    if parsed.kind == KIND_BILL:
        return _record_bill(db, user, msg, parsed, accounts), True
    if user.autotrack_since and parsed.txn_date < user.autotrack_since:
        msg.reason = f"Before your start date ({user.autotrack_since:%d %b %Y}): already in your records"
        db.flush()
        return msg, True
    dup = _duplicate_of(db, user, parsed, received, source)
    if dup:
        msg.status, msg.reason = MSG_DUPLICATE, dup
        db.flush()
        return msg, True

    _suggest(db, user, msg, parsed, accounts)
    _offer_account(db, user, msg, parsed, accounts)
    if parsed.channel == CH_CARD_BILL:
        pair = _card_bill_pair(db, user, parsed)
        if pair:
            # One payment, two messages: complete the first one with this side's account and keep it
            if parsed.direction == CREDIT and msg.to_account_id and not pair.to_account_id and pair.status == MSG_PENDING:
                pair.to_account_id = msg.to_account_id
            elif parsed.direction == DEBIT and msg.account_id and not pair.account_id and pair.status == MSG_PENDING:
                pair.account_id = msg.account_id
            msg.status, msg.reason = MSG_DUPLICATE, "The same card bill payment as an earlier message"
            db.flush()
            return msg, True

    db.flush()
    pair = _transfer_pair(db, user, msg, parsed, accounts)
    if pair and pair[1] and _join_transfer(db, user, msg, pair[0], accounts):
        db.flush()
        return msg, True

    msg.status = MSG_PENDING
    twin = _twin_of(db, user, msg, parsed)
    if twin:
        # Not recorded on its own, even in automatic mode: the user confirms it is a separate payment
        msg.reason = _twin_reason(twin)
        if twin.status == MSG_PENDING and not (twin.reason and "may be the same" in twin.reason):
            twin.reason = _twin_reason(msg)
    else:
        msg.reason = _missing(msg) or _possible_existing(db, user.id, parsed, msg.suggestion, msg.account_id)
    if not msg.reason and pair:
        msg.reason = _pair_hint(pair[0])
    if not msg.reason and user.autotrack_mode == MODE_AUTO:
        try:
            create_record(db, user, msg)
        except HTTPException as e:
            msg.status, msg.reason = MSG_PENDING, str(e.detail)
    # Paid a shop a split group shares: ask whether to split it (whether or not it was recorded yet)
    split_payees.attach(db, user, msg)
    db.flush()
    return msg, True


def record_failed(db: Session, user: User, sender: str | None, body: str, received_at: datetime | None,
                  source: str) -> BankMessage:
    """Keep a message that couldn't be recorded because of an error, so the user sees it in "To review"."""
    body = (body or "").strip()[:MAX_BODY]
    received = _received(received_at)
    digest = _body_hash(user.id, sender, body, received)
    seen = db.scalar(select(BankMessage).where(BankMessage.user_id == user.id, BankMessage.body_hash == digest).limit(1))
    if seen:
        return seen
    msg = BankMessage(user_id=user.id, received_at=received, source=source, sender=(sender or "")[:80] or None,
                      body=body, body_hash=digest, status=MSG_FAILED,
                      reason="Something went wrong reading this message. Add it by hand if it is a transaction.")
    db.add(msg)
    db.flush()
    return msg


def _record_bill(db: Session, user: User, msg: BankMessage, parsed: ParsedBank, accounts: list[Account]) -> BankMessage:
    card = match_account(accounts, parsed.last4, parsed.bank, card=True)
    msg.account_id = card.id if card else None
    msg.name = (card.name if card else f"{parsed.bank or 'Card'} bill")[:100]
    same = db.scalar(select(BankMessage.id).where(
        BankMessage.user_id == user.id, BankMessage.status == MSG_BILL, BankMessage.amount == parsed.amount,
        BankMessage.due_date == parsed.due_date, or_(BankMessage.bank == parsed.bank, BankMessage.last4 == parsed.last4)))
    if same:
        msg.status, msg.reason = MSG_DUPLICATE, "Same bill as an earlier message"
    else:
        msg.status = MSG_BILL
        due = f" is due on {parsed.due_date:%d %b %Y}" if parsed.due_date else " is due"
        minimum = f" (minimum {parsed.min_due})" if parsed.min_due else ""
        db.add(Notification(user_id=user.id, kind="BILL_DUE", message=f"{msg.name}: {parsed.amount}{minimum}{due}"))
    # The card's bill on the Credit Cards page (replaces an estimate for the same cycle; a typed-in one stays)
    if card and parsed.due_date:
        save_bill(db, card, parsed.due_date, parsed.amount, SRC_SMS, parsed.min_due)
    db.flush()
    return msg


def create_record(db: Session, user: User, msg: BankMessage) -> None:
    """Make the expense, money received or transfer the message describes (its fields as the user left them)."""
    missing = _missing(msg)
    if missing:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, missing)
    if not msg.amount or msg.amount <= 0 or not msg.txn_date:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Enter the amount and the date")
    if is_locked(get_books(db, user.id), msg.txn_date):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Your books are locked for {msg.txn_date:%d %b %Y}")
    for aid in (msg.account_id, msg.to_account_id):
        if aid:
            resolve_account(db, user.id, aid)
    source = msg.bank or msg.sender or "bank message"
    note = " · ".join(x for x in (f"Auto-tracked from {source}", f"ref {msg.ref}" if msg.ref else None) if x)[:200]
    name = (msg.name or "Bank transaction")[:100]
    if msg.suggestion == SUG_TRANSFER:
        row = AccountTransfer(user_id=user.id, from_account_id=msg.account_id, to_account_id=msg.to_account_id,
                              amount=msg.amount, transfer_date=msg.txn_date, note=f"{name} · {note}"[:200])
        db.add(row)
        db.flush()
        msg.transfer_id = row.id
    elif msg.suggestion == SUG_EXPENSE:
        row = Expense(user_id=user.id, expense_date=msg.txn_date, item_name=name, category=(msg.category or "General")[:50],
                      quantity=1, amount=msg.amount, note=note, is_extra=False, account_id=msg.account_id, created_by=user.id)
        row.origin = "SMS"
        label_new(db, row, set_category=not msg.category or msg.category == "General")
        db.add(row)
        db.flush()
        msg.expense_id, msg.name, msg.category = row.id, row.item_name, row.category
        check_budgets(db, user, row.expense_date, today_local())
    else:
        row = Fund(user_id=user.id, fund_date=msg.txn_date, amount=msg.amount, source=name, note=note, account_id=msg.account_id)
        row.origin = "SMS"
        label_new(db, row)
        # The alias's income category, else an investment sale's, else just money received
        row.category = row.category or (SALE_CATEGORY if msg.category == SALE_CATEGORY else "Money received")
        db.add(row)
        db.flush()
        msg.fund_id, msg.name = row.id, row.source
    msg.status, msg.reason = MSG_CREATED, None


def accept(db: Session, user: User, msg: BankMessage, changes: dict) -> None:
    """Record a waiting (or unreadable) message, with any fields the user changed."""
    if msg.status not in (MSG_PENDING, MSG_FAILED):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This message has already been dealt with")
    for key in ("suggestion", "name", "category", "account_id", "to_account_id", "amount", "txn_date"):
        if key in changes and changes[key] is not None:
            setattr(msg, key, changes[key])
    if msg.suggestion not in (SUG_EXPENSE, SUG_INCOME, SUG_TRANSFER):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Choose expense, money received or transfer")
    if msg.suggestion != SUG_TRANSFER:
        msg.to_account_id = None
    create_record(db, user, msg)
    learn_account(db, user, msg)


# ---------- learning an account's last digits ----------
_WHICH_ACCOUNT = "Which account?"


def learn_account(db: Session, user: User, msg: BankMessage) -> int:
    """The user chose the account for a message that carried its last digits: remember the digits on that account
    (when no other account uses them), and fill in the other waiting messages with the same digits. An account that
    already has other digits keeps them, and these become its debit card's (a RuPay card has its own number).
    Returns how many other messages were filled in."""
    if not (msg.last4 and msg.account_id):
        return 0
    account = db.get(Account, msg.account_id)
    if not account or account.user_id != user.id:
        return 0
    if not _digits_match(account, msg.last4):
        digits = msg.last4[-4:]
        clash = db.scalar(select(Account.id).where(Account.user_id == user.id, Account.id != account.id,
                                                   or_(Account.last4 == digits, Account.card_last4 == digits)))
        if clash:
            return 0
        if not account.last4:
            account.last4 = digits
        elif not account.card_last4 and account.kind != CARD_KIND:
            account.card_last4 = digits
        else:
            return 0
    return fill_waiting(db, user.id, account, skip_id=msg.id)


def _digits_match(account: Account, last4: str | None) -> bool:
    """The message's last digits are the account's or its debit card's."""
    return bool(last4) and any(mine and (mine.endswith(last4) or last4.endswith(mine))
                               for mine in (account.last4, account.card_last4))


def fill_waiting(db: Session, user_id: int, account: Account, skip_id: int | None = None) -> int:
    """Waiting messages that didn't know their account and carry this account's (or its card's) digits get it.
    Returns how many were filled in."""
    if not account.is_active or not (account.last4 or account.card_last4):
        return 0
    filled = 0
    for other in db.scalars(select(BankMessage).where(
            BankMessage.user_id == user_id, BankMessage.status == MSG_PENDING, BankMessage.last4.is_not(None),
            BankMessage.account_id.is_(None), BankMessage.id != (skip_id or 0))):
        if not _digits_match(account, other.last4):
            continue
        if other.suggestion == SUG_TRANSFER and other.channel == CH_CARD_BILL and other.direction == CREDIT:
            other.to_account_id = account.id
        else:
            other.account_id = account.id
        if other.reason and other.reason.startswith(_WHICH_ACCOUNT):
            other.reason = _missing(other)
        filled += 1
    return filled


# ---------- telling the user ----------
NOTIFY_KIND = "AUTOTRACK"


def _one_line(msg: BankMessage) -> str:
    """"₹250.00 spent · SWIGGY" """
    what = "moved" if msg.suggestion == SUG_TRANSFER else "received" if msg.direction == CREDIT else "spent"
    return f"{rupees(msg.amount)} {what}" + (f" · {msg.name}" if msg.name else "")


def _maybe_same(msg: BankMessage) -> bool:
    return bool(msg.reason and "may be the same" in msg.reason)


def announce(db: Session, user: User, messages: list[BankMessage]) -> None:
    """One bell notification for what the phone just sent: what was recorded, and what waits to be checked (those
    don't count until added). Bills have their own notification."""
    recorded = [m for m in messages if m.status == MSG_CREATED and m.amount is not None]
    waiting = [m for m in messages if m.status in (MSG_PENDING, MSG_FAILED) and m.amount is not None]
    if not recorded and not waiting:
        return
    if len(recorded) + len(waiting) == 1:
        m = (recorded or waiting)[0]
        if recorded:
            text = f"Auto-tracked: {_one_line(m)}, recorded" + (f" under {m.category}" if m.category and m.suggestion != SUG_TRANSFER else "") + "."
        elif _maybe_same(m):
            text = f"Auto-tracked: {_one_line(m)}. It may already be recorded: {m.reason}"
        else:
            text = f"Auto-tracked: {_one_line(m)}. Waiting for you to check it; it isn't counted until you add it."
    else:
        parts = []
        if recorded:
            shown = ", ".join(_one_line(m) for m in recorded[:3]) + (f" and {len(recorded) - 3} more" if len(recorded) > 3 else "")
            parts.append(f"recorded {len(recorded)} ({shown})")
        if waiting:
            parts.append(f"{len(waiting)} {'is' if len(waiting) == 1 else 'are'} waiting for you to check")
        same = sum(1 for m in waiting if _maybe_same(m))
        if same:
            parts.append(f"{same} may already be recorded (the same amount from another message): check before adding")
        text = "Auto-tracked: " + "; ".join(parts) + "."
    db.add(Notification(user_id=user.id, kind=NOTIFY_KIND, message=text[:500]))


# ---------- many at once ----------
def bulk(db: Session, user: User, ids: list[int], action: str, changes: dict) -> dict:
    """Record, skip or remove the chosen messages. `changes` (account_id, category, suggestion) apply to each before
    it is recorded. The user picked these on purpose, so 'may be the same as …' doesn't stop them."""
    rows = db.scalars(select(BankMessage).where(BankMessage.user_id == user.id, BankMessage.id.in_(ids))).all()
    done, skipped, why = 0, 0, {}
    if changes.get("account_id"):
        resolve_account(db, user.id, changes["account_id"])
    for msg in sorted(rows, key=lambda m: m.received_at):
        if action == "delete":
            db.delete(msg)
            done += 1
            continue
        if msg.status not in (MSG_PENDING, MSG_FAILED, MSG_BILL):
            skipped += 1
            why["Already dealt with"] = why.get("Already dealt with", 0) + 1
            continue
        if action == "dismiss":
            dismiss(msg)
            done += 1
            continue
        if msg.status == MSG_BILL:
            skipped += 1
            why["Bills are not recorded"] = why.get("Bills are not recorded", 0) + 1
            continue
        try:
            with db.begin_nested():
                if changes.get("suggestion"):
                    msg.suggestion = changes["suggestion"]
                if not msg.suggestion:
                    msg.suggestion = SUG_INCOME if msg.direction == CREDIT else SUG_EXPENSE
                if changes.get("account_id"):
                    if msg.suggestion == SUG_TRANSFER and msg.account_id and not msg.to_account_id:
                        msg.to_account_id = changes["account_id"]
                    else:
                        msg.account_id = changes["account_id"]
                if changes.get("category") and msg.suggestion == SUG_EXPENSE:
                    msg.category = changes["category"]
                if msg.suggestion != SUG_TRANSFER:
                    msg.to_account_id = None
                create_record(db, user, msg)
                learn_account(db, user, msg)
            done += 1
        except HTTPException as e:
            skipped += 1
            reason = str(e.detail)
            why[reason.split(".")[0]] = why.get(reason.split(".")[0], 0) + 1
            msg.reason = reason[:300]
    return {"done": done, "skipped": skipped, "reasons": why}


# ---------- payments with no message: the balance check ----------
GAP_DAYS = 90


def balance_gaps(db: Session, user: User) -> list[dict]:
    """Money that moved with no message. Many bank messages carry the balance after the payment: if the balance
    changed by more than the messages in between explain, a payment (or money received) was never seen."""
    since = now_local() - timedelta(days=GAP_DAYS)
    rows = db.scalars(select(BankMessage).where(
        BankMessage.user_id == user.id, BankMessage.received_at >= since, BankMessage.amount.is_not(None),
        BankMessage.direction.is_not(None), BankMessage.kind != KIND_BILL,
        BankMessage.status.in_((MSG_CREATED, MSG_PENDING, MSG_DISMISSED)),
    ).order_by(BankMessage.received_at, BankMessage.id)).all()
    accounts = {}
    for m in rows:
        if m.last4 and not (m.channel == CH_CARD or (m.channel == CH_CARD_BILL and m.direction == CREDIT)):
            accounts.setdefault((m.bank or "", m.last4), []).append(m)
    gaps = []
    for (bank, last4), msgs in accounts.items():
        prev, moved = None, Decimal(0)
        for m in msgs:
            signed = m.amount if m.direction == CREDIT else -m.amount
            if prev is None:
                if m.balance is not None:
                    prev, moved = m, Decimal(0)
                continue
            moved += signed
            if m.balance is None:
                continue
            gap = m.balance - (prev.balance + moved)
            if abs(gap) >= 1:
                gaps.append({
                    "key": f"{last4}-{prev.id}-{m.id}", "bank": bank or None, "last4": last4,
                    "direction": DEBIT if gap < 0 else CREDIT, "amount": abs(gap).quantize(Decimal("0.01")),
                    "after": prev.received_at, "before": m.received_at,
                    "after_balance": prev.balance, "before_balance": m.balance, "account_id": prev.account_id or m.account_id,
                })
            prev, moved = m, Decimal(0)
    return sorted(gaps, key=lambda g: g["before"], reverse=True)


def review_gap(db: Session, user: User, key: str) -> BankMessage:
    """Put a balance gap in "To review", as an expense (or money received) to fill in."""
    gap = next((g for g in balance_gaps(db, user) if g["key"] == key), None)
    if gap is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "That gap is already explained")
    out = gap["direction"] == DEBIT
    body = (f"Balance check: {gap['amount']} {'left' if out else 'came into'} A/c ••{gap['last4']} "
            f"between {gap['after']:%d %b %H:%M} and {gap['before']:%d %b %H:%M} with no message "
            f"(balance {gap['after_balance']} → {gap['before_balance']}).")
    received = gap["before"] - timedelta(seconds=1)
    msg = BankMessage(
        user_id=user.id, received_at=received, source="BALANCE", sender=gap["bank"], body=body,
        body_hash=_body_hash(user.id, "BALANCE", key, received), status=MSG_PENDING, kind="TXN",
        direction=gap["direction"], channel="BANK", amount=gap["amount"], bank=gap["bank"], last4=gap["last4"],
        txn_date=gap["before"].date(), suggestion=SUG_EXPENSE if out else SUG_INCOME,
        name="Payment with no message" if out else "Money received with no message",
        category="General" if out else None, account_id=gap["account_id"],
        reason="Found by the balance check: change the name and category to what it was.",
    )
    db.add(msg)
    db.flush()
    return msg


def dismiss(msg: BankMessage) -> None:
    if msg.status not in (MSG_PENDING, MSG_FAILED, MSG_BILL):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This message has already been dealt with")
    msg.status, msg.reason = MSG_DISMISSED, "You chose not to record it"


def review_again(db: Session, user: User, msg: BankMessage) -> None:
    """Put a message that was skipped, not recorded or judged already recorded back in "To review", so the user can
    fill in what it was and record it after all."""
    if msg.status not in (MSG_DISMISSED, MSG_IGNORED, MSG_DUPLICATE):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Only skipped or not-recorded messages can be reviewed again")
    if msg.kind == KIND_BILL or not msg.amount or msg.direction not in (DEBIT, CREDIT):
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "This message has no payment amount the app could read: add it by hand with + instead")
    was = msg.status
    # Read it again: the reader may understand it better now than when it arrived
    accounts = list(db.scalars(select(Account).where(Account.user_id == user.id)))
    try:
        parsed = parse_bank_message(msg.body, msg.sender, msg.received_at.date(), email=msg.source == SOURCE_EMAIL)
        for attr in ("direction", "channel", "bank", "last4"):
            setattr(msg, attr, getattr(parsed, attr))
        _suggest(db, user, msg, parsed, accounts)
    except (NotATransaction, Unreadable):
        msg.suggestion = msg.suggestion or (SUG_INCOME if msg.direction == CREDIT else SUG_EXPENSE)
    msg.txn_date = msg.txn_date or msg.received_at.date()
    msg.status = MSG_PENDING
    msg.reason = ("You put this back: it may be the same as something already recorded. Check your records so it "
                  "isn't added twice." if was == MSG_DUPLICATE else _missing(msg))


def ready_to_accept(msg: BankMessage) -> bool:
    """Accept-all takes only complete suggestions that don't look like something already recorded."""
    return msg.status == MSG_PENDING and _missing(msg) is None and not _maybe_same(msg)


__all__ = [
    "MODE_AUTO", "MODE_REVIEW", "SUG_EXPENSE", "SUG_INCOME", "SUG_TRANSFER", "accept", "create_record", "default_since",
    "balance_gaps", "bulk", "dismiss", "learn_account", "match_account", "review_gap", "new_device_token", "ready_to_accept", "record_message", "user_for_device_token",
]
