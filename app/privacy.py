"""Conservative local rejection before display, outbound prompts or persistence."""

import re
import unicodedata
from app.providers.ai import Notice

WARNING = (
    "Payment and financial information is blocked. Don't speak, paste or display sensitive details."
)
WORDS = re.compile(r"""(?ix)
\b(?:pay(?:s|ing|ments?|pal|tm)?|paid|gpay|phonepe|googlepay|razorpay|cashapp|venmo|
checkout|billing|bank(?:ing)?|card(?:s|holder|number)?|cvv2?|cvc2?|upi|vpa|ifsc|iban|swift|
otp|pin|passcode|password|wallet|debit|credit|transfer|wire|refund|invoice|transaction|purchase|
buy|deposit|withdraw|routing|remit|rupees?|inr|usd|dollars?|rs|bitcoin|crypto|autopay|
balance|account\s*(?:no|number)|send\s+(?:money|cash|funds)|money|paisa|paise|bhugtan|bhejo)\b
|[₹$€£¥]|भुगतान|खरीद|बैंक|पैसे|रुपये|रुपए|कार्ड|पासवर्ड|पिन\s*कोड|यूपीआई|लेनदेन
|(?:\d[\s./-]*){6,}|\b\d{1,2}\s*/\s*\d{2,4}\b
|[\w.-]+@(?:ok\w+|ybl|ibl|axl|paytm|upi|sbi|apl|ptyes|icici|hdfcbank)\b
|(?:\b(?:zero|one|two|three|four|five|six|seven|eight|nine|oh)\b[\s,-]*){4,}
""")


def sensitive(text):
    s = "".join(
        c for c in unicodedata.normalize("NFKC", str(text)) if unicodedata.category(c) != "Cf"
    )
    s = re.sub(r"(?i)\b[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\b", "", s)
    compact = re.sub(r"[\W_]+", "", s.casefold())
    return bool(
        WORDS.search(s)
        or re.search(r"\d{6,}", compact)
        or re.fullmatch(r"\s*\d{3,5}\s*", s)
        or re.search(r"(?i)\b(?:venmo|send|pay|charge|transfer)\b.*(?:\d|funds|cash)", s)
        or any(
            x in compact
            for x in (
                "creditcard",
                "debitcard",
                "makeapayment",
                "paynow",
                "checkout",
                "upipin",
                "sendmoney",
                "googlepay",
                "bankaccount",
                "cardnumber",
            )
        )
    )


def protect(*values):
    if any(sensitive(v) for v in values):
        raise Notice(WARNING)
