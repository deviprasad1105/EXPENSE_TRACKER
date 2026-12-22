"""Read a bank message (SMS or app notification) into a transaction, a bill that is due, or a reason to skip it.

Indian banks word their alerts in a handful of ways ("Rs 250.00 debited from A/c XX1234 on 12-Oct-26 to VPA …",
"INR 1,299 spent on HDFC Bank Card XX9876 at AMAZON on …", "Rs.5000 credited to your a/c … by NEFT from ACME LTD",
"Your card statement: Total due Rs 3,324.51, min due Rs 170, due by 05-Nov"). Rather than one pattern per bank, this
looks for the parts every alert has: the amount, which way the money went, the account or card's last digits, the other
party, the reference number, the balance after it, and the date. Anything that isn't a completed transaction (one-time
passwords, offers, payment requests, failed payments, balance-only updates) is skipped with the reason.
"""

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from .aliases import UPI_PATH_RE, VPA_RE

DEBIT = "DEBIT"
CREDIT = "CREDIT"

# What a message is about
KIND_TXN = "TXN"          # money moved: an expense, money received, or a transfer between own accounts
KIND_BILL = "BILL"        # a card / utility bill is due

# How the money moved
CH_UPI, CH_CARD, CH_ATM, CH_BANK, CH_CARD_BILL, CH_AUTOPAY = "UPI", "CARD", "ATM", "BANK", "CARD_BILL", "AUTOPAY"

_AMT = r"(?:rs[.:]?|inr|₹)\s*(?:dr\.?\s*)?([\d,]+(?:\.\d{1,2})?)"  # Rs.10 / Rs:10 / INR 10 / ₹10 / INR Dr. 10
_AMOUNT = re.compile(_AMT, re.I)
# "debited by 120.0" (some banks leave out Rs)
_AMOUNT_VERB = re.compile(r"(?:debited|credited|sent|paid|received|spent|withdrawn|deducted)\s+(?:by|for|with|of)?\s*([\d,]+(?:\.\d{1,2})?)\b", re.I)
# The amount after these words is a balance, a limit or a due amount, not the transaction
_NOT_TXN_AMOUNT = re.compile(
    r"(?:bal(?:ance)?|avl|avbl|available|limit|outstanding|total\s+(?:amt|amount)?\s*due|min(?:imum)?\.?\s*(?:amt|amount)?\s*due"
    r"|due\s+amount|amount\s+due)[\s.:-]*(?:is|of|:)?\s*$", re.I)
_BALANCE = re.compile(r"(?:avl|avbl|available|a/c|clear|closing|total)?\s*bal(?:ance)?[\s.:-]*(?:is|of|:)?\s*(?:rs[.:]?|inr|₹)\s*(-?[\d,]+(?:\.\d{1,2})?)", re.I)
_TOTAL_DUE = re.compile(r"(?:total\s+(?:amt\.?|amount)?\s*due|total\s+(?:amt\.?|amount)|amount\s+due|total\s+outstanding|stmt\s+amt|statement\s+amount|bill\s+amount|bill\s+of)[\s.:-]*(?:is|of|:)?\s*" + _AMT, re.I)
_MIN_DUE = re.compile(r"min(?:imum)?\.?\s*(?:amt\.?|amount)?\s*due[\s.:-]*(?:is|of|:)?\s*" + _AMT, re.I)
_DUE_DATE = re.compile(r"(?:due\s*(?:date|on|by)?|pay\s+by|payable\s+by|by)[\s.:-]*(?:is|on)?\s*(\d{1,2}[-/.\s]?(?:\d{1,2}|[A-Za-z]{3,9})[-/.\s,]*\d{2,4})", re.I)

_OTP = re.compile(r"\b(otp|one[\s-]?time\s+password|verification\s+code|passcode|password|cvv|mpin|activation\s+code)\b", re.I)
_REQUEST = re.compile(r"\b(has\s+requested|requested\s+(?:money|rs|inr|₹)|collect\s+request|payment\s+request|request\s+(?:of|for)\s+(?:rs|inr|₹))", re.I)
# Money that hasn't moved yet: "will be debited on 5th", "will be credited in 3 to 5 working days", "on approving"
_FUTURE = re.compile(r"\b(will\s+be\s+(?:auto[\s-]?)?(?:debited|credited|deducted|charged|refunded|reversed|processed)"
                     r"|on\s+approving|once\s+(?:you\s+)?approve|if\s+any\s+amount\s+(?:was|is|has\s+been)\s+deducted)\b", re.I)
# An IPO application (ASBA / UPI mandate): the money is only blocked in the account until allotment. A request to
# approve the mandate, the block, its release, or shares credited to the demat account aren't money spent; only the
# debit on allotment is (and that message says debited)
_IPO = re.compile(r"\b(ipo|asba|public\s+issue)\b|\bmandate\b.{0,80}\b(?:un)?block|\b(?:un)?block\w*\b.{0,80}\bmandate\b", re.I)
# On allotment the money is taken: "debited", or "mandate … executed". With a partial allotment the message may name
# the blocked amount too, so the amount is the one next to the word that says it was taken
_IPO_TAKEN = re.compile(r"\b(debited|deducted|executed|recovered)\b", re.I)
_IPO_AMOUNT = re.compile(r"\b(?:debited|deducted|recovered)\b\s*(?:by|for|with|of)?\s*" + _AMT + "|" + _AMT
                         + r"(?:(?!rs\b|inr\b|₹|\bblock|\bunblock|\breleas)[^;])*?\b(?:debited|deducted|executed|recovered)\b", re.I)
# Cashback earned but not paid yet: "You've earned INR 1385.00 cashback on your Credit Card for Nov26 statement
# spends, which will reflect in Dec26 statement". The word "statement" made it look like a card bill. When it is
# paid, the bank's "cashback of Rs … credited" message records it
_CASHBACK = re.compile(r"\bcash\s*back\b", re.I)
_CASHBACK_PAID = re.compile(r"\b(credited|reversed|refunded|added\s+to\s+your|deposited)\b", re.I)
# A bank's notice about its own service: "Effective 15-01-27, SMS alerts for … transactions upto INR 500 will be
# discontinued"
_SERVICE_NOTICE = re.compile(r"\b(?:sms|email|e-?mail)\s+alerts?\b.{0,120}\b(?:discontinu\w*|stop(?:ped)?|chang\w*|revis\w*)\b"
                             r"|\b(?:discontinu\w*|stop(?:ped)?)\b.{0,120}\b(?:sms|email|e-?mail)\s+alerts?\b", re.I)
# Cash on delivery: nothing is paid until the parcel comes (then in cash)
_COD = re.compile(r"\b(cod|cash\s+on\s+delivery|pay\s+on\s+delivery)\b", re.I)
# Pay Later (buy now, pay later): a purchase on credit, paid off later like a card bill
_PAY_LATER = re.compile(r"\bpay\s*later\b", re.I)
_PAY_LATER_SPEND = re.compile(r"\b(availing\s+(?:\w+\s+){0,2}credit\s+of|order\s+on\s+[\w.&-]+\s+for\b.{0,60}?\bsuccessful)", re.I)
_PAY_LATER_BRAND = re.compile(r"\b(flipkart|amazon|axio|simpl|lazypay|paytm|mobikwik|zestmoney|icici|kotak|hdfc|ola)\b", re.I)
# "order on FLIPKART for 5342.00" (Pay Later messages leave out Rs)
_ORDER_ON = re.compile(r"\border\s+on\s+([A-Za-z][\w .&'-]{1,40}?)\s+for\s+(?:rs\.?|inr|₹)?\s*([\d,]+\.\d{2})\b", re.I)
# "towards mandate for APPLE MEDIA": the payee of an auto-debit
_MANDATE_FOR = re.compile(r"\b(?:e-?mandate|mandate|auto[\s-]?pay|standing\s+instruction)\s+(?:for|of|to)\s+([A-Za-z0-9][\w .&'*/-]{1,60}?)"
                          r"(?=\s+(?:on|ref|rrn|via|dated|avl|bal|for)\b|\s*[.;:(\n,]|\s*$)", re.I)
# Not finished yet: the app sends another message when it completes (or fails)
_PENDING = re.compile(r"\b(pending|processing|in\s+progress|awaiting\s+confirmation|will\s+be\s+(?:debited|updated))\b", re.I)
_FAILED = re.compile(r"\b(failed|declined|unsuccessful|could\s+not\s+be\s+processed|was\s+not\s+successful|insufficient)\b", re.I)
_PROMO = re.compile(
    r"\b(offer|pre[\s-]?approved|eligible|apply\s+now|get\s+up\s*to|win|lucky|congratulations|instant\s+loan|limit\s+increase"
    r"|upgrade|reward\s+points?\s+(?:worth|expir)|click|download|t&c|cashback\s+up\s*to|emi\s+offer|voucher"
    # UPI app nudges: "₹100 cashback on your next payment", "Pay your bill now", "Plans starting at ₹199"
    r"|next\s+payment|pay\s+(?:your|now)|recharge\s+now|starting\s+(?:at|from)|reminder|get\s+(?:rs\.?|inr|₹)\s*[\d,]+)\b", re.I)
_DEBIT = re.compile(
    r"\b(debited|debit(?:ed)?\s+(?:by|for|with)|dr\.?\s+from|spent|withdrawn|withdrawal|paid|sent(?!\s+you)|purchase|used\s+(?:for|at)|txn\s+of"
    r"|transaction\s+of|transferred\s+to|payment\s+(?:of|to|for)|charged|deducted|auto[\s-]?debit|autopay|mandate\s+executed"
    # "NACH debit towards FIN NJ INDIA INVEST for INR 5,000.00 … has been successfully processed" (Axis)
    r"|(?:nach|ecs|ach)\s+debit|debit\s+towards"
    # UPI apps: "Your ₹10 payment to X", "₹1 Payment Successful", "Payment completed"
    r"|(?:rs\.?|inr|₹)\s*[\d,.]+\s+payment|payment\s+(?:is\s+|was\s+|has\s+been\s+)?(?:successful|completed|done))\b", re.I)
_CREDIT = re.compile(r"\b(credited|received|deposited|refund(?:ed)?|reversed|reversal|cashback\s+of|added\s+to\s+your|sent\s+you)\b", re.I)
# Axis Bank starts with the direction: "Debit INR 26000.00 Axis Bank A/c XX1234 …" / "Credit INR 500.00 …"
_LEADING = re.compile(r"^(debit|credit)\s+(?:of\s+)?(?:rs\.?|inr|₹)", re.I)
# The sender's bank confirming a transfer reached the payee ("Your NEFT txn … is credited to beneficiary RAVI, A/c no.
# XX9911"): the money went out in the debit message already; the account named is the payee's, not the user's
# Money back from an investment (a mutual fund redeemed, shares sold): the narration names the exchange that paid
# ("Ref: NEFT/HDFCH01466256667/NSE"), the registrar or the word itself. Not dividends or interest: those are income.
_INVESTMENT_SALE = re.compile(
    r"\b(?:neft|rtgs|imps)/\s*(?:[A-Za-z]{1,4}/)?\s*[A-Za-z0-9]{6,22}/\s*(?:nse|bse|iccl|nsccl)\b"
    r"|\b(?:redemption|redeem(?:ed)?|swp|systematic\s+withdrawal|sale\s+proceeds|nse\s+clearing|indian\s+clearing"
    r"|iccl|nsccl|mutual\s+funds?|cams|kfin(?:tech)?)\b", re.I)
_NOT_A_SALE = re.compile(r"\b(dividend|div|interest|int\.?\s+pd|bonus|refund|cashback|salary)\b", re.I)
# The fund house's or platform's own note that a redemption was paid ("…redemption of Rs 10,058.09 has been processed
# and paid to your bank"): the bank's credit message records the money, so this one would count it twice
_REDEMPTION_NOTE = re.compile(r"\b(redemption|redeem(?:ed)?|swp|systematic\s+withdrawal)\b", re.I)
_TO_BENEFICIARY = re.compile(r"\bcredited\s+to\s+(?:the\s+)?beneficiary\b|\bbeneficiary\b.{0,60}\bcredited\b", re.I)
_LAST4 = re.compile(
    r"(?:a/?c|acct|account|card|ac)\s*(?:no\.?|number|num)?\s*(?:ending(?:\s+(?:with|in))?)?\s*[:#-]?\s*[*xX.\s]*(\d{3,6})\b"
    r"|ending\s+(?:with|in)?\s*[*xX]*(\d{4})\b"
    r"|\bbank\s*[-–:]?\s*[*xX•·]*\s*(\d{4})\b|(?:[*xX•·]{2,})(\d{4})\b", re.I)
_REF = re.compile(
    r"(?:ref(?:erence)?\.?\s*(?:no|num|number|id)?\.?|refno|rrn|utr(?:\s*no)?|upi\s*(?:ref|txn|transaction)?\s*(?:no|id)?\.?"
    r"|txn\s*(?:id|no|ref)?\.?|transaction\s+(?:id|ref(?:erence)?)\s*(?:no)?\.?|imps\s*ref)[\s:#.-]*([A-Za-z0-9]{6,22})", re.I)
_MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
_DATE_NUM = re.compile(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})\b")
_DATE_ISO = re.compile(r"\b(20\d\d)[-/.](\d{1,2})[-/.](\d{1,2})\b")
_DATE_MON = re.compile(r"\b(\d{1,2})[-\s]?([A-Za-z]{3})[a-z]*[-\s,]*'?(\d{2,4})\b")
_NAME_END = (r"(?=\s+(?:on|ref|refno|upi|via|using|at|dated|avl|avbl|bal|not|if|for|from|with|thru|through|info|txn|is|has|was"
             r"|successful(?:ly)?|completed|done|of|-)\b"
             r"|\s*[.;:(\n,]|\s*$)")
_AT = re.compile(r"\b(?:at|@)\s+([A-Za-z0-9][\w .&'*/-]{1,60}?)" + _NAME_END, re.I)
_INFO = re.compile(r"\b(?:info|merchant|towards)[\s:.-]+([A-Za-z0-9][\w .&'*/-]{1,60}?)" + _NAME_END, re.I)
_TO = re.compile(r"\b(?:to|trf\s+to|transfer\s+to|paid\s+to|sent\s+to)\s+(?:vpa\s+|a/c\s+)?([A-Za-z][\w .&'@-]{1,60}?)" + _NAME_END, re.I)
_FROM = re.compile(r"\b(?:from|by|transfer\s+from|received\s+from|sent\s+by)\s+(?:vpa\s+|a/c\s+)?([A-Za-z][\w .&'@-]{1,60}?)" + _NAME_END, re.I)
# "Ravi Kumar sent you ₹500" (UPI apps)
_SENT_YOU = re.compile(r"(?:^|[:.!]\s*)([A-Za-z][\w .&'-]{1,60}?)\s+(?:has\s+)?sent\s+you\b", re.I)
# App hints that aren't part of the payment ("Tap to view details")
_APP_HINT = re.compile(r"\b(?:tap|click)\s+(?:here\s+)?(?:to|for)\s+(?:view|see|check|know)\s+(?:more\s+)?(?:the\s+)?(?:details?|more|receipt|info)\b", re.I)
_UPI_APPS = re.compile(r"\b(?:phonepe|google\s*pay|gpay|paytm|bhim|amazon\s*pay|cred|mobikwik|freecharge|navi|super\.?money)\b", re.I)
# "UPI/431234567899/ZEPTO" (no P2M/P2A part, e.g. Canara Bank)
_UPI_REF_PATH = re.compile(r"\bupi/\d{6,}/([^/\n]+)", re.I)
# "spent ... on 20-Nov-26 on FLIPKART" (ICICI cards)
_ON_DATE_ON = re.compile(r"\bon\s+\d{1,4}[-/ ][A-Za-z0-9]{2,9}[-/ ]\d{2,4}\s+(?:on|at)\s+([A-Za-z0-9][\w .&'*/-]{1,60}?)" + _NAME_END, re.I)
# Multi-line alerts (Axis cards): the payee is the line after the date / time line
_DATE_LINE = re.compile(r"^\s*\d{1,4}[-/.][A-Za-z0-9]{1,9}[-/.]\d{2,4}(?:[,\s:]+\d{1,2}:\d{2}(?::\d{2})?)?(?:\s*IST)?\s*$", re.I)
_NOT_A_NAME_LINE = re.compile(r"^\s*(?:avl|avbl|available|bal|sms|not\s+you|call|if\s+not|upi|ref|card|a/c|inr|rs|₹)", re.I)
_TO_ACCOUNT = re.compile(r"\b(?:credited\s+)?to\s+a/?c\s*(?:no\.?)?\s*[xX*•]+(\d{3,6})\b", re.I)
_SEMI_CREDITED = re.compile(r";\s*([A-Za-z][\w .&'-]{1,60}?)\s+credited", re.I)
# "from HDFC Bank A/c", "to your a/c", "by NEFT": the user's own bank or the channel, not the other party
_NOT_A_PARTY = re.compile(
    r"^(?:your|a/?c|ac|acct|account|card|credit\s+card|debit\s+card|bank|\w+\s+bank\b|(?:rs|inr)\b|neft|imps|rtgs|upi|net\s*banking"
    r"|atm|pos|cash|mobile|the|a|an|self|xx|\d|block|transfer|deposit|mandate|click|https?|www|no\.?$)(?:\b|$)", re.I)
# Where a bank's own footer starts after the payee in a UPI narration ("SWIGGY LIMITED. Not you? SMS BLOCKUPI…")
_FOOTER = re.compile(r"\.\s|\s+(?:not\s+you|if\s+not|call|sms\s|-\s*\w+\s+bank|avl|bal)\b", re.I)
_CARD_BILL_DEBIT = re.compile(r"\b(credit\s*card\s+(?:bill|payment|dues?)|towards\s+(?:your\s+)?(?:\w+\s+)?credit\s*card|cc\s+(?:bill|payment)|card\s+bill\s+payment|billdesk.*card|cred\s+club)\b", re.I)
_CARD_PAYMENT_RECEIVED = re.compile(r"\b(payment\s+(?:of\s+(?:rs\.?|inr|₹)\s*[\d,.]+\s+)?(?:has\s+been\s+)?(?:received|credited)\s+(?:towards|on|to|for|against)\s+(?:your\s+)?(?:\w+\s+){0,3}?(?:credit\s+)?card|received\s+(?:towards|against)\s+your\s+(?:\w+\s+){0,3}?card"
    # "We've received your payment of ₹24,408.60 towards your Scapia Federal credit card"
    r"|received\s+your\s+payment\s+(?:of\s+(?:rs\.?|inr|₹)\s*[\d,.]+\s+)?(?:towards|for|against|on)\s+(?:your\s+)?(?:\w+\s+){0,3}?(?:credit\s+)?card)", re.I)
_CARD = re.compile(
    r"\b(credit\s+card|debit\s+card|card\s+(?:no\.?\s*)?[xX*]*\d{4}\b|card\s+ending|\bcard\b.*\b(?:spent|used|txn|transaction|purchase)"
    r"|\bspent\b.*\bcard\b)", re.I)
# "towards Metal One credit card bill": the card being paid
_CARD_NAME = re.compile(r"\b(?:towards|for|to)\s+(?:your\s+)?([A-Za-z][\w ]{1,30}?)\s+credit\s*card", re.I)
_ATM = re.compile(r"\b(atm|cash\s+withdrawal|withdrawn\s+at|cash\s+wdl|cwdr)\b", re.I)
_UPI = re.compile(r"\b(upi|vpa|bhim|gpay|phonepe|paytm)\b", re.I)
_AUTOPAY = re.compile(r"\b(auto[\s-]?pay|auto[\s-]?debit|mandate|si\s+executed|standing\s+instruction|nach|ecs)\b", re.I)
_SALARY = re.compile(r"\b(salary|sal\s+for|payroll)\b", re.I)
_INTEREST = re.compile(r"\b(interest|int\.?\s+pd|int\s+credit)\b", re.I)
_REFUND = re.compile(r"\b(refund(?:ed)?|reversed|reversal|cashback)\b", re.I)
# "Your Pay Later bill of Rs 11030 will be debited on 5th": a bill only with "will be debited" (an app's
# "Pay your bill of ₹540 now" is an ad)
# A wallet top-up ("your Milkbasket top-up was successful! Your account has been credited with Rs. 4000", "Rs 500
# added to your Paytm wallet"): the wallet was credited, so the user's money went out (to the wallet)
_TOPUP = re.compile(r"\b(?:top[\s-]?up|wallet\s+(?:load(?:ed)?|recharged?)|(?:added|loaded)\s+(?:to|in(?:to)?)\s+(?:your\s+)?"
                    r"(?:[\w&.-]+\s+){0,2}wallet|recharged?\s+(?:your\s+)?(?:[\w&.-]+\s+){0,2}wallet)\b", re.I)
_TOPUP_BRAND = re.compile(r"\byour\s+([A-Za-z][\w&.-]{1,30}(?:\s+[A-Za-z][\w&.-]{1,30})?)\s+(?:wallet\b|top[\s-]?up|recharge)", re.I)
_LOAN = re.compile(r"\bloan\b", re.I)
_BILL_OF = re.compile(r"\bbill\s+of\s+(?:rs\.?|inr|₹)", re.I)
_BILL = re.compile(r"\b(statement|total\s+(?:amt\.?|amount)?\s*due|min(?:imum)?\.?\s*(?:amt\.?|amount)?\s*due|amount\s+due|bill\s+(?:is\s+)?(?:generated|due)|due\s+(?:date|on|by)|payment\s+due|pay\s+by)\b", re.I)

# DLT sender headers: "AD-HDFCBK", "VM-SBIUPI-S", "JD-AXISBK-T", or the bare code
_SENDER = re.compile(r"^(?:[A-Z]{2}-)?([A-Z0-9]{3,9})(?:-[A-Z])?$")
BANKS = {
    "AXISBK": "Axis Bank", "AXISCR": "Axis Bank", "AXISBN": "Axis Bank",
    "SBIINB": "SBI", "SBIUPI": "SBI", "SBICRD": "SBI Card", "SBMSMS": "SBI", "ATMSBI": "SBI", "SBYONO": "SBI", "CBSSBI": "SBI",
    "HDFCBK": "HDFC Bank", "HDFCCC": "HDFC Bank", "ICICIB": "ICICI Bank", "ICICIT": "ICICI Bank", "KOTAKB": "Kotak",
    "KMBANK": "Kotak", "HSBCIN": "HSBC", "HSBCBK": "HSBC", "HSBCCC": "HSBC", "SCAPIA": "Scapia", "SCPIAA": "Scapia", "FEDSCP": "Scapia",
    "IDFCFB": "IDFC FIRST", "YESBNK": "Yes Bank", "YESBKK": "Yes Bank", "INDUSB": "IndusInd", "PNBSMS": "PNB",
    "BOIIND": "Bank of India", "CANBNK": "Canara Bank", "UNIONB": "Union Bank", "BOBTXN": "Bank of Baroda",
    "BOBSMS": "Bank of Baroda", "FEDBNK": "Federal Bank", "AUBANK": "AU Bank", "ONECRD": "OneCard", "AMEXIN": "Amex",
    "CITIBK": "Citi", "SCBANK": "Standard Chartered", "PAYTMB": "Paytm", "AIRBNK": "Airtel Payments Bank",
    "JUPITR": "Jupiter", "FIMONY": "Fi", "SLICEIT": "slice", "RBLBNK": "RBL Bank", "RBLCRD": "RBL Bank", "IDBIBK": "IDBI",
    "BANDHN": "Bandhan Bank", "CENTBK": "Central Bank", "IOBCHN": "Indian Overseas Bank", "INDBNK": "Indian Bank",
    "UCOBNK": "UCO Bank", "BOMBNK": "Bank of Maharashtra", "DBSBNK": "DBS", "EQUTAS": "Equitas", "UJJIVN": "Ujjivan",
    "KVBANK": "Karur Vysya", "CSBBNK": "CSB Bank", "SIBSMS": "South Indian Bank", "TMBANK": "TMB",
    "FASTAG": "FASTag", "IHMCL": "FASTag", "NETCFT": "FASTag",
}


class NotATransaction(ValueError):
    """The message isn't about money that moved (an OTP, an offer, a balance update…): skipped quietly."""


class ToBeneficiary(NotATransaction):
    """The sender's bank confirming a transfer reached the payee: not a transaction itself, but it names the payee's
    account, which may be another of the user's own (then the debit was a transfer between their accounts)."""

    def __init__(self, reason: str, amount: Decimal | None, last4: str | None, ref: str | None):
        super().__init__(reason)
        self.amount, self.last4, self.ref = amount, last4, ref


class Unreadable(ValueError):
    """It looks like a transaction, but a part of it couldn't be read: shown to the user to add by hand."""


@dataclass
class ParsedBank:
    kind: str
    amount: Decimal
    direction: str | None = None
    channel: str | None = None
    bank: str | None = None
    last4: str | None = None
    party: str | None = None
    vpa: str | None = None
    ref: str | None = None
    balance: Decimal | None = None
    txn_date: date | None = None
    due_date: date | None = None
    min_due: Decimal | None = None
    is_credit_card: bool = False
    # The card a bill payment went to, as the bank names it ("Metal One")
    card_name: str | None = None
    # Money put into a wallet (Milkbasket, Paytm, FASTag): paid from the user's bank, though the wallet says "credited"
    wallet_topup: bool = False
    # Money back from an investment (a fund redeemed, shares sold): received, but not income
    investment_sale: bool = False
    tags: list[str] = field(default_factory=list)

    @property
    def label(self) -> str:
        """What the record is called before any alias."""
        if self.party:
            return self.party[:100]
        if self.channel == CH_ATM:
            return "ATM withdrawal"
        if self.channel == CH_CARD_BILL:
            return "Credit card bill payment"
        word = {CH_UPI: "UPI", CH_CARD: "Card", CH_AUTOPAY: "Auto-debit"}.get(self.channel or "", "Bank")
        return f"{word} {'payment' if self.direction == DEBIT else 'credit'}"


def _digits(m: re.Match | None) -> str | None:
    """The last 4 digits from a _LAST4 match (whichever of its forms matched)."""
    found = next((g for g in m.groups() if g), None) if m else None
    return found[-4:] if found else None


# Banks as they name themselves in email: the sender's name ("Axis Bank Alerts") or address (alerts@axisbank.com).
# Matched on whole words of the name and on the address's domain, so "Citizen News" isn't Citi
EMAIL_BANKS = (
    ("axis", "Axis Bank"), ("axisbank", "Axis Bank"), ("hdfc", "HDFC Bank"), ("hdfcbank", "HDFC Bank"),
    ("icici", "ICICI Bank"), ("icicibank", "ICICI Bank"), ("sbicard", "SBI Card"), ("sbi card", "SBI Card"), ("sbi", "SBI"), ("onlinesbi", "SBI"),
    ("state bank of india", "SBI"), ("kotak mahindra", "Kotak"),
    ("kotak", "Kotak"), ("kotakbank", "Kotak"), ("hsbc", "HSBC"), ("scapia", "Scapia"), ("idfc", "IDFC FIRST"),
    ("idfcfirstbank", "IDFC FIRST"), ("yesbank", "Yes Bank"), ("yes bank", "Yes Bank"), ("indusind", "IndusInd"),
    ("indusind bank", "IndusInd"), ("pnb", "PNB"), ("pnbindia", "PNB"), ("bank of india", "Bank of India"),
    ("bankofindia", "Bank of India"), ("canara", "Canara Bank"), ("canarabank", "Canara Bank"),
    ("union bank", "Union Bank"), ("unionbankofindia", "Union Bank"), ("bank of baroda", "Bank of Baroda"),
    ("bankofbaroda", "Bank of Baroda"), ("federal bank", "Federal Bank"), ("federalbank", "Federal Bank"),
    ("au bank", "AU Bank"), ("aubank", "AU Bank"), ("onecard", "OneCard"), ("getonecard", "OneCard"),
    ("amex", "Amex"), ("americanexpress", "Amex"), ("american express", "Amex"), ("citi", "Citi"), ("citibank", "Citi"),
    ("standard chartered", "Standard Chartered"), ("sc", "Standard Chartered"), ("rbl", "RBL Bank"),
    ("rblbank", "RBL Bank"), ("idbi", "IDBI"), ("idbibank", "IDBI"), ("bandhan", "Bandhan Bank"),
    ("bandhanbank", "Bandhan Bank"), ("dbs", "DBS"), ("jupiter", "Jupiter"), ("slice", "slice"), ("sliceit", "slice"),
    ("airtel payments bank", "Airtel Payments Bank"), ("paytm payments bank", "Paytm"), ("paytmbank", "Paytm"),
    ("bank of maharashtra", "Bank of Maharashtra"), ("indian bank", "Indian Bank"), ("indianbank", "Indian Bank"),
    ("central bank", "Central Bank"), ("centralbankofindia", "Central Bank"), ("uco bank", "UCO Bank"), ("ucobank", "UCO Bank"),
    ("equitas", "Equitas"), ("ujjivan", "Ujjivan"), ("south indian bank", "South Indian Bank"), ("sib", "South Indian Bank"),
)
_EMAIL_ADDRESS = re.compile(r"[\w.+-]+@([\w-]+(?:\.[\w-]+)+)")


def bank_for_email(sender: str | None) -> str | None:
    """The bank an email came from, by its sender name or address ("Axis Bank <alerts@axisbank.com>")."""
    s = " ".join((sender or "").lower().split())
    if not s:
        return None
    m = _EMAIL_ADDRESS.search(s)
    # "alerts@cc.axisbank.com": every part of the domain but the ending (.com, .co.in, .net)
    labels = set(re.split(r"[.-]", m.group(1))) - {"com", "co", "in", "net", "org", "bank", "mail", "alerts", "email"} if m else set()
    name = " " + re.sub(r"[^a-z0-9]+", " ", _EMAIL_ADDRESS.sub(" ", s)) + " "
    for key, bank in EMAIL_BANKS:
        if (" " not in key and key in labels) or f" {key} " in name:
            return bank
    return None


def is_email_sender(sender: str | None) -> bool:
    return bool(sender and _EMAIL_ADDRESS.search(sender))


def bank_for_sender(sender: str | None) -> str | None:
    if not sender:
        return None
    if is_email_sender(sender):
        return bank_for_email(sender)
    m = _SENDER.match(sender.strip().upper())
    if not m:
        return None
    code = m.group(1)
    return BANKS.get(code) or next((name for key, name in BANKS.items() if code.startswith(key[:5])), None)


def looks_like_bank_sender(sender: str | None) -> bool:
    """A business header (AD-HDFCBK), not a person's phone number."""
    s = (sender or "").strip()
    return bool(s) and not re.fullmatch(r"\+?[\d\s-]{6,}", s)


def _money(text: str) -> Decimal | None:
    try:
        value = Decimal(text.replace(",", ""))
    except InvalidOperation:
        return None
    return value if value > 0 else None


def _balance(text: str) -> Decimal | None:
    """A balance keeps its sign: an overdrawn account shows "Avl bal INR -99.00"."""
    value = _money(text.lstrip("-"))
    return None if value is None else (-value if text.startswith("-") else value)


def _txn_amount(flat: str) -> Decimal | None:
    """The first amount that isn't a balance, a limit or a due amount."""
    for rx in (_AMOUNT, _AMOUNT_VERB):
        for m in rx.finditer(flat):
            if _NOT_TXN_AMOUNT.search(flat[max(0, m.start() - 40):m.start()]):
                continue
            value = _money(m.group(1))
            if value is not None:
                return value
    m = _ORDER_ON.search(flat)
    return _money(m.group(2)) if m else None


def parse_date(text: str) -> date | None:
    for m in _DATE_ISO.finditer(text):
        try:
            return date(*(int(x) for x in m.groups()))
        except ValueError:
            continue
    for m in _DATE_NUM.finditer(text):
        d, mo, y = (int(x) for x in m.groups())
        try:
            return date(y + 2000 if y < 100 else y, mo, d)
        except ValueError:
            continue
    for m in _DATE_MON.finditer(text):
        mo = _MONTHS.get(m.group(2).lower()[:3])
        if not mo:
            continue
        y = int(m.group(3))
        try:
            return date(y + 2000 if y < 100 else y, mo, int(m.group(1)))
        except ValueError:
            continue
    return None


def _clean_party(name: str | None) -> str | None:
    if not name:
        return None
    name = re.sub(r"\s+", " ", name).strip(" .-'*/")
    if len(name) < 2 or _NOT_A_PARTY.match(name) or re.fullmatch(r"[\d\sxX*]+", name):
        return None
    return name[:80]


def _line_after_date(text: str) -> str | None:
    lines = [l.strip() for l in (text or "").splitlines() if l.strip()]
    for i, line in enumerate(lines[:-1]):
        if _DATE_LINE.match(line) and not _NOT_A_NAME_LINE.match(lines[i + 1]) and re.search(r"[A-Za-z]{2}", lines[i + 1]):
            return _clean_party(lines[i + 1])
    return None


def _party(text: str, flat: str, direction: str, channel: str) -> str | None:
    for rx in (UPI_PATH_RE, _UPI_REF_PATH):
        m = rx.search(text)
        if m:
            name = _clean_party(_FOOTER.split(m.group(1), 1)[0])
            if name:
                return name
    if direction == CREDIT and _SALARY.search(flat):
        return "Salary"
    if direction == CREDIT and _INTEREST.search(flat):
        return "Interest"
    if direction == DEBIT:
        for rx in (_MANDATE_FOR, _ORDER_ON):
            m = rx.search(flat)
            if m and _clean_party(m.group(1)):
                return _clean_party(m.group(1))
    tries = []
    if channel in (CH_CARD, CH_ATM) or direction == DEBIT:
        tries += [_AT, _ON_DATE_ON, _INFO]
    if direction == DEBIT:
        m = _SEMI_CREDITED.search(flat)
        if m and _clean_party(m.group(1)):
            return _clean_party(m.group(1))
        tries.append(_TO)
    else:
        m = _SENT_YOU.search(flat)
        if m and _clean_party(m.group(1)):
            return _clean_party(m.group(1))
        tries += [_FROM, _INFO]
    for rx in tries:
        for m in rx.finditer(flat):
            name = _clean_party(m.group(1))
            if name:
                return name
    name = _line_after_date(text)
    if name:
        return name
    # Sent to another bank account, with no name: "credited to a/c no. XXXXX5678", "to A/c XX9999"
    m = _TO_ACCOUNT.search(flat) if direction == DEBIT else None
    if m:
        return f"A/c ••{m.group(1)[-4:]}"
    if direction == CREDIT and _REFUND.search(flat):
        return "Refund"
    return None


def _date_near(d: date | None, received: date) -> date:
    """The date in the message, unless it's clearly not the transaction date (future, or long before it arrived)."""
    if d is None or d > received + timedelta(days=1) or d < received - timedelta(days=45):
        return received
    return d


def parse_bank_message(text: str, sender: str | None = None, received: date | None = None, *, email: bool = False) -> ParsedBank:
    """Read one bank message (an email's text when `email`). Raises ValueError with a reason the user can act on when
    it isn't a transaction."""
    received = received or date.today()
    flat = " ".join(_APP_HINT.sub(" ", text or "").split())
    if not flat:
        raise NotATransaction("The message is empty")
    if _OTP.search(flat):
        raise NotATransaction("A one-time password or security message, not a transaction")
    future = _FUTURE.search(flat)
    if _SERVICE_NOTICE.search(flat):
        raise NotATransaction("A notice from the bank about its alerts, not a transaction")
    # Only when cashback is all it is about: a purchase alert ("spent … you earned cashback of Rs 25") or a statement
    # naming the cashback ("Total due Rs 5,000 … cashback Rs 50") is read as usual
    if (_CASHBACK.search(flat) and (future or not _CASHBACK_PAID.search(flat))
            and not re.search(r"\b(debited|spent|withdrawn|paid|purchase|used\s+(?:for|at))\b", flat, re.I)
            and not _TOTAL_DUE.search(flat) and not _MIN_DUE.search(flat)):
        raise NotATransaction("Cashback earned but not paid yet: it is recorded when the bank's message says it "
                              "was credited")
    if _REQUEST.search(flat) and (future or not re.search(r"\b(debited|credited)\b", flat, re.I)):
        raise NotATransaction("A payment request, not a payment")
    if _FAILED.search(flat) and (future or not _REFUND.search(flat)):
        raise NotATransaction("A failed or declined payment: no money moved")
    ipo = bool(_IPO.search(flat))
    if ipo and not _IPO_TAKEN.search(flat):
        raise NotATransaction("An IPO mandate: the money is only blocked until allotment, not spent. If shares are "
                              "allotted, the bank's debit message is recorded")
    if (to_beneficiary := _TO_BENEFICIARY.search(flat)) and not re.search(r"\b(debited|debit)\b", flat, re.I):
        last4 = _LAST4.search(flat[to_beneficiary.start():])
        ref = _REF.search(flat)
        raise ToBeneficiary("A confirmation that your transfer reached the payee: the bank's debit message records it",
                            _txn_amount(flat), _digits(last4), ref.group(1) if ref else None)
    if _COD.search(flat) and not re.search(r"\b(debited|credited|spent|withdrawn)\b", flat, re.I):
        raise NotATransaction("Cash on delivery: nothing was paid from an account")
    bank = bank_for_email(sender) if email else bank_for_sender(sender)
    if _REDEMPTION_NOTE.search(flat) and sender and looks_like_bank_sender(sender) and not bank:
        raise NotATransaction("The fund's note that a redemption was paid: your bank's credit message records the money")
    pay_later_spend = bool(_PAY_LATER.search(flat) and _PAY_LATER_SPEND.search(flat))
    debit, credit = _DEBIT.search(flat) or pay_later_spend or (ipo and _IPO_TAKEN.search(flat)), _CREDIT.search(flat)
    if lead := _LEADING.search(flat):
        if lead.group(1).lower() == "debit":
            debit, credit = lead, None
        else:
            debit, credit = None, lead
    if _PAY_LATER.search(flat) and not bank:
        brand = _PAY_LATER_BRAND.search(flat)
        bank = f"{brand.group(1).capitalize()} Pay Later" if brand else "Pay Later"

    # A bill that is due (card statement, utility bill): only when the message isn't itself about money moving
    moved = debit and re.search(r"\b(debited|spent|withdrawn)\b", flat, re.I) and not future
    if (_BILL.search(flat) or (future and _BILL_OF.search(flat))) and not moved and not _CARD_PAYMENT_RECEIVED.search(flat):
        total = _TOTAL_DUE.search(flat)
        amount = _money(total.group(1)) if total else _txn_amount(flat)
        if amount is None:
            m = _AMOUNT.search(flat)
            amount = _money(m.group(1)) if m else None
        if amount is None:
            raise Unreadable("A bill or statement message without an amount")
        due = _DUE_DATE.search(flat)
        due_date = parse_date(due.group(1)) if due else _day_of_month(flat, received)
        min_due = _MIN_DUE.search(flat)
        last4 = _LAST4.search(flat)
        return ParsedBank(
            kind=KIND_BILL, amount=amount, bank=bank, channel=CH_CARD_BILL,
            last4=_digits(last4),
            due_date=due_date,
            min_due=_money(min_due.group(1)) if min_due else None,
            is_credit_card=bool(re.search(r"\bcard\b", flat, re.I)),
            txn_date=received,
        )

    if future:
        raise NotATransaction("Not paid yet: it is recorded when the bank's message arrives")
    if _PENDING.search(flat) and not re.search(r"\b(debited|credited|spent|withdrawn)\b", flat, re.I):
        raise NotATransaction("A pending payment: it is recorded when the completed message arrives")
    if _PROMO.search(flat) and not (debit or credit):
        raise NotATransaction("An offer or advertisement, not a transaction")
    if not debit and not credit:
        if _BALANCE.search(flat) or re.search(r"\bbal(?:ance)?\b", flat, re.I):
            raise NotATransaction("A balance update only, no transaction")
        if _AMOUNT.search(flat):
            raise Unreadable("Couldn't tell whether money was paid or received")
        raise NotATransaction("Not about money paid or received")
    # Both can appear ("A/c debited …; RAMESH credited"): the first one says what happened to the user's account
    direction = DEBIT if debit and (not credit or debit.start() < credit.start()) else CREDIT
    if _CARD_PAYMENT_RECEIVED.search(flat):
        direction = CREDIT
    topup = direction == CREDIT and bool(_TOPUP.search(flat)) and not _REFUND.search(flat) and not _LOAN.search(flat)
    if topup:
        direction = DEBIT
    amount = _txn_amount(flat)
    if ipo and direction == DEBIT and (taken := _IPO_AMOUNT.search(flat)):
        amount = _money(taken.group(1) or taken.group(2)) or amount
    if amount is None:
        raise Unreadable("Couldn't find the amount")
    if amount > Decimal("9999999999.99"):
        raise Unreadable("The amount is too large")

    upi_payee = UPI_PATH_RE.search(text) or _UPI_REF_PATH.search(text)
    pays_pay_later = direction == DEBIT and not pay_later_spend and bool(upi_payee and _PAY_LATER.search(upi_payee.group(1)))
    # A UPI payment whose payee is a credit card ("UPI/P2M/…/Scapia Federal Credit Card"): the card's bill paid
    pays_card = direction == DEBIT and bool(upi_payee and re.search(r"\bcredit\s*card\b", upi_payee.group(1), re.I))
    if _CARD_PAYMENT_RECEIVED.search(flat) or (direction == DEBIT and _CARD_BILL_DEBIT.search(flat)) or pays_pay_later \
            or pays_card:
        channel = CH_CARD_BILL
    elif pay_later_spend:
        channel = CH_CARD
    elif _ATM.search(flat) and direction == DEBIT:
        channel = CH_ATM
    elif _UPI.search(flat) or VPA_RE.search(flat) or (sender and _UPI_APPS.search(sender)):
        channel = CH_UPI
    elif _CARD.search(flat):
        channel = CH_CARD
    elif _AUTOPAY.search(flat):
        channel = CH_AUTOPAY
    else:
        channel = CH_BANK

    last4 = _LAST4.search(flat)
    vpas = [v.lower() for v in VPA_RE.findall(flat)]
    ref = _REF.search(flat)
    # "NEFT/MB/AXOMB34102031494/D" (Axis): the reference is in the narration, before any helpline number
    narr_ref = re.search(r"\b(?:neft|imps|rtgs)/(?:[A-Za-z]{1,4}/)?\s*([A-Za-z0-9]{10,22})\b", flat, re.I)
    ref = (ref.group(1) if ref and re.search(r"\d", ref.group(1)) else narr_ref.group(1) if narr_ref
           else (re.search(r"\b(\d{12})\b", flat) or [None, None])[1])
    bal = _BALANCE.search(flat)
    if topup:
        brand = _TOPUP_BRAND.search(flat)
        return ParsedBank(
            kind=KIND_TXN, amount=amount, direction=DEBIT, channel=channel, bank=None, last4=None,
            party=_clean_party(brand.group(1)) if brand else "Wallet top-up", ref=ref,
            txn_date=_date_near(parse_date(flat), received), wallet_topup=True,
        )
    return ParsedBank(
        kind=KIND_TXN, amount=amount, direction=direction, channel=channel, bank=bank,
        last4=_digits(last4),
        # A Pay Later purchase names the shop only as "order on FLIPKART for …"; the rest is the lender's small print
        party=None if channel == CH_CARD_BILL else (_clean_party(_ORDER_ON.search(flat).group(1)) if _ORDER_ON.search(flat) else None)
        if pay_later_spend else _party(text, flat, direction, channel),
        vpa=vpas[-1] if direction == DEBIT and vpas else (vpas[0] if vpas else None),
        ref=ref, balance=_balance(bal.group(1)) if bal else None,
        txn_date=_date_near(parse_date(flat), received),
        # Paying a card bill from the bank: the account in the message is the bank's; the card is where it went
        is_credit_card=(channel == CH_CARD_BILL and direction == CREDIT)
        or (channel != CH_CARD_BILL and (bool(re.search(r"\bcredit\s*card\b", flat, re.I)) or pay_later_spend)),
        card_name=(_clean_party(_FOOTER.split(upi_payee.group(1), 1)[0]) if pays_pay_later or pays_card else _card_name(flat))
        if channel == CH_CARD_BILL else None,
        investment_sale=direction == CREDIT and channel != CH_CARD_BILL and bool(_INVESTMENT_SALE.search(flat))
        and not _NOT_A_SALE.search(flat),
    )


def _day_of_month(flat: str, received: date) -> date | None:
    """"will be debited on 5th (of this month)": that day this month, or next month once it has passed."""
    m = re.search(r"\bon\s+(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\b", flat, re.I)
    if not m:
        return None
    day = int(m.group(1))
    for ahead in (0, 1):
        y, mo = received.year + (received.month + ahead - 1) // 12, (received.month + ahead - 1) % 12 + 1
        try:
            d = date(y, mo, day)
        except ValueError:
            continue
        if d >= received:
            return d
    return None


def _card_name(flat: str) -> str | None:
    m = _CARD_NAME.search(flat)
    if not m:
        return None
    name = re.sub(r"^(?:the|my|your)\s+", "", m.group(1).strip(), flags=re.I)
    return name or None


# ---------- a first category from the merchant's name (aliases the user makes take over) ----------
_CATEGORY_WORDS = [
    ("Food", r"swiggy|zomato|eatsure|domino|pizza|mcdonald|kfc|burger|cafe|restaurant|starbucks|chaayos|haldiram|bakery|dunzo|blinkit|zepto|instamart|bigbasket|milkbasket|grofers|dmart|avenue\s*supermarts"),
    ("Travel", r"uber|ola\b|rapido|irctc|makemytrip|goibibo|redbus|indigo|air\s*india|vistara|akasa|metro|cleartrip|ixigo|yatra"),
    ("Fuel", r"petrol|fuel|hpcl|bpcl|iocl|indian\s*oil|bharat\s*petroleum|hindustan\s*petroleum|shell|nayara"),
    ("Shopping", r"amazon|flipkart|myntra|ajio|meesho|nykaa|tata\s*cliq|croma|reliance\s*digital|decathlon|ikea|lifestyle|westside|zudio"),
    ("Entertainment", r"apple\s*media|apple\s*services|itunes|netflix|spotify|hotstar|prime\s*video|bookmyshow|pvr|inox|youtube|sonyliv|zee5|jiocinema"),
    ("Mobile", r"airtel|jio\b|vodafone|\bvi\b|recharge|bsnl"),
    ("Bills", r"electricity|bescom|msedcl|tata\s*power|adani\s*electric|torrent\s*power|water\s*bill|gas\s*bill|broadband|act\s*fibernet|mahanagar\s*gas|indane|bharatgas"),
    ("Health", r"pharmacy|apollo|medplus|1mg|pharmeasy|netmeds|hospital|clinic|diagnostic|practo"),
    ("FasTag", r"fastag|toll"),
]


def guess_category(name: str | None, channel: str | None = None) -> str:
    low = (name or "").lower()
    for category, words in _CATEGORY_WORDS:
        if re.search(words, low):
            return category
    return "General"
