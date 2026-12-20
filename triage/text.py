"""Small text helpers shared by the rules baseline and the LLM post-processing."""
import re

ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_ARABIC_CHAR = re.compile(r"[\u0600-\u06FF]")
_LATIN_CHAR = re.compile(r"[A-Za-z]")


def normalise_digits(text: str) -> str:
    """Turn Arabic-Indic digits into 0-9 and Arabic commas into normal ones."""
    return text.translate(ARABIC_DIGITS).replace("٬", ",").replace("،", ",")


def detect_language(text: str) -> str:
    """'ar' if most letters are Arabic script, else 'en'."""
    ar = len(_ARABIC_CHAR.findall(text))
    en = len(_LATIN_CHAR.findall(text))
    return "ar" if ar > en else "en"


EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# UAE mobiles: 05x xxx xxxx, +971 5x xxx xxxx, 00971..., with spaces or dashes.
PHONE_RE = re.compile(r"(?:\+|00)?(?:971[\s-]?|0)5\d(?:[\s-]?\d){7}")


def find_email(text: str):
    m = EMAIL_RE.search(text)
    return m.group(0).lower().rstrip(".") if m else None


def normalise_phone(raw):
    """Any UAE mobile format -> 9715XXXXXXXX. Returns None if it doesn't look valid."""
    if not raw:
        return None
    digits = re.sub(r"\D", "", normalise_digits(str(raw)))
    if digits.startswith("00"):
        digits = digits[2:]
    if digits.startswith("05"):
        digits = "971" + digits[1:]
    elif digits.startswith("5") and len(digits) == 9:
        digits = "971" + digits
    return digits if re.fullmatch(r"9715\d{8}", digits) else None


def find_phone(text: str):
    m = PHONE_RE.search(normalise_digits(text))
    return normalise_phone(m.group(0)) if m else None
