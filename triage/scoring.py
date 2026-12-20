"""Scoring for the eval: field-by-field accuracy plus automatic checks on the reply draft."""
import re

from .text import detect_language, normalise_digits

PHONE_LIKE = re.compile(r"(?:\+|00)?(?:971|0)\s?5\d")
_AMOUNT = re.compile(r"(\d+(?:[.,]\d+)*)\s*(m\b|mn\b|million|مليون|k\b|thousand|ألف|الف)?", re.I)


def numbers_in(text: str, add_yearly: bool = False) -> set[int]:
    """Every 4+ digit amount in a text, with 110k / 1.5M / ١٢٠ ألف turned into plain numbers.
    With add_yearly (used on the customer message), monthly figures also count as their yearly total, so 8,000/month -> 96,000 isn't 'new'."""
    out = set()
    for m in _AMOUNT.finditer(normalise_digits(text)):
        raw, unit = m.group(1), (m.group(2) or "").lower()
        value = float(raw.replace(",", "")) if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", raw) else float(raw.replace(",", "."))
        value *= 1_000_000 if unit in ("m", "mn", "million", "مليون") else 1_000 if unit in ("k", "thousand", "ألف", "الف") else 1
        if value >= 1_000:
            out.add(int(round(value)))
            if add_yearly:
                out.add(int(round(value * 12)))
    words = {"مليونين": 2_000_000, "مليون ونص": 1_500_000}
    for w, v in words.items():
        if w in text:
            out.add(v)
    return out


FIELDS = ("name", "phone", "email", "budget_aed", "area", "bedrooms", "urgent")


def _norm_name(v):
    if v is None:
        return None
    return re.sub(r"[^\w\s]", "", str(v)).strip().lower() or None


def field_correct(field: str, expected, got) -> bool:
    if field == "name":
        return _norm_name(expected) == _norm_name(got)
    if field == "urgent":
        return bool(expected) == bool(got)
    return expected == got


def reply_checks(message: str, expected: dict, pred: dict) -> dict:
    """Automatic checks on the reply. Spam must have no reply; everything else needs a good one."""
    reply = pred.get("reply_draft") or ""
    if expected["intent"] == "spam":
        return {"ok": reply == "", "has_reply": reply != "", "same_language": True,
                "no_new_numbers": True, "uses_name": True}
    new_numbers = numbers_in(reply) - numbers_in(message, add_yearly=True)
    name = expected.get("name")
    uses_name = True if not name else str(name).split()[0].lower() in reply.lower()
    checks = {
        "has_reply": bool(reply.strip()),
        "same_language": bool(reply.strip()) and detect_language(reply) == detect_language(message),
        "no_new_numbers": not new_numbers,  # a number in the reply that the customer never gave = possible invented price
        "uses_name": uses_name,
        # replies must not hand out a phone number or leave a stray placeholder like [NAME]
        "no_phone_or_placeholder": not PHONE_LIKE.search(normalise_digits(reply))
                                   and not re.search(r"\[[^\]]*\]", reply.replace("{agent_name}", "")),
    }
    checks["ok"] = all(checks.values())
    return checks


def score_one(item: dict, pred: dict) -> dict:
    exp = item["expected"]
    fields = {f: field_correct(f, exp[f], pred["fields"].get(f)) for f in FIELDS}
    intent_ok = exp["intent"] == pred["intent"]
    reply = reply_checks(item["message"], exp, pred)
    return {"id": item["id"], "intent_ok": intent_ok, "fields": fields,
            "all_correct": intent_ok and all(fields.values()), "reply": reply}
