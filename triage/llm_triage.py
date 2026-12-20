"""LLM triage: one Groq call returns intent, fields and a reply draft as JSON.

Code (not the LLM) then checks every field: phone and email must also pass regex checks,
the area must be on the agency's list, the language comes from the script, and routing
and priority are fixed rules. If the call or the JSON fails, the rules baseline answers.
"""
import json

from pydantic import ValidationError

from . import rules
from .llm import DEFAULT_MODEL, DailyLimitReached, Usage, chat
from .schema import AREAS, INTENTS, Enquiry, Extracted, Triage
from .text import detect_language, find_email, find_phone, normalise_digits, normalise_phone

SYSTEM_PROMPT = f"""You triage enquiries sent to a Dubai real-estate agency. Enquiries are in English or Arabic (Gulf dialect or MSA).
Return ONLY a JSON object with these keys:
- "intent": one of {list(INTENTS)}
    buy = wants to purchase (ready or off-plan, investment, mortgage questions about buying)
    rent = wants to rent or lease a home
    sell = owner wants to sell or list their property, or wants a valuation
    viewing = wants to see a specific property or book a visit (even if they also mention buying or renting)
    complaint = unhappy existing client: bad service, no reply, deposit or refund problems
    spam = sales pitches, SEO/marketing offers, scams, anything not from a real property client
- "name": the sender's name as written, or null
- "phone": phone number as written, or null
- "email": email address, or null
- "budget_aed": one number in AED, or null. Buyers: their budget. Sellers: their asking price. Rentals: the YEARLY rent (monthly x 12). "1.5M" = 1500000, "120k" = 120000, "مليون ونص" = 1500000. If a range, use the upper end. A listed price they ask about (viewing) is NOT their budget.
- "area": one of {list(AREAS)}, or null if none is mentioned or it is not on this list. Map local names: Marina/مرسى دبي = Dubai Marina, JVC = Jumeirah Village Circle, JLT = Jumeirah Lake Towers, الخليج التجاري = Business Bay, داون تاون = Downtown Dubai.
- "bedrooms": integer, 0 for a studio, or null
- "urgent": true only if they need action within about a week (today, tomorrow, this week, ASAP, عاجل, بأسرع وقت), else false
- "reply_draft": a short reply for a human agent to approve before sending.
    Write it in the SAME language as the enquiry (Arabic enquiry -> Arabic reply).
    Under 90 words. Greet by name if known. Confirm the key details they gave.
    Never invent prices, availability, listings or promises (no refunds, discounts or deadlines). Never include a phone number.
    If they asked for a call or said it is urgent, say an agent will call them. If an important detail is missing (budget, area or bedrooms for buy/rent), ask for it.
    Complaints: apologise, do not admit fault or promise a refund, and say a manager will review it and contact them.
    Spam: empty string "".
    Sign off as "{{agent_name}}" (a placeholder the agent replaces)."""


def _clean_int(value):
    if value is None or value == "":
        return None
    try:
        return int(float(str(value).replace(",", "")))
    except ValueError:
        return None


def _clean_area(value):
    if not value:
        return None
    for area in AREAS:
        if str(value).strip().lower() == area.lower():
            return area
    return rules.find_area(str(value))  # e.g. "Jumeirah Village Circle" -> JVC


def parse_reply(raw: str, enq: Enquiry) -> Triage:
    """Turn the model's JSON into a checked Triage. Raises ValueError if unusable."""
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as err:
        raise ValueError(f"not JSON: {err}") from err
    intent = str(data.get("intent", "")).strip().lower()
    if intent not in INTENTS:
        raise ValueError(f"bad intent {intent!r}")
    text = enq.message
    phone = find_phone(text)
    if phone is None:  # accept the model's number only if its digits are really in the message
        candidate = normalise_phone(data.get("phone"))
        digits_in_text = "".join(c for c in normalise_digits(text) if c.isdigit())
        phone = candidate if candidate and candidate[-9:] in digits_in_text else None
    email = find_email(text) or (enq.sender_email.lower() if enq.sender_email else None)
    name = data.get("name") or enq.sender_name or None
    bedrooms = _clean_int(data.get("bedrooms"))
    if bedrooms is not None and not 0 <= bedrooms <= 10:
        bedrooms = None
    budget = _clean_int(data.get("budget_aed"))
    if budget is not None and budget < 1_000:
        budget = None
    try:
        fields = Extracted(
            name=str(name).strip() if name else None,
            phone=phone,
            email=email,
            budget_aed=budget,
            area=_clean_area(data.get("area")),
            bedrooms=bedrooms,
            urgent=bool(data.get("urgent", False)) and str(data.get("urgent")).lower() != "false",
        )
    except ValidationError as err:
        raise ValueError(str(err)) from err
    route, priority = rules.route_and_priority(intent, fields)
    reply = "" if intent == "spam" else str(data.get("reply_draft") or "").strip()
    return Triage(intent=intent, language=detect_language(text), fields=fields, reply_draft=reply,
                  route=route, priority=priority, method="llm",
                  status="ignored" if intent == "spam" else "awaiting_approval")


def build_messages(enq: Enquiry) -> list[dict]:
    user = f"Channel: {enq.channel}\n"
    if enq.sender_name:
        user += f"Form name field: {enq.sender_name}\n"
    if enq.sender_email:
        user += f"Form email field: {enq.sender_email}\n"
    user += f"Enquiry:\n<<<\n{enq.message}\n>>>"
    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]


def triage_llm(enq: Enquiry, client, usage: Usage | None = None, model: str = DEFAULT_MODEL,
               fallback: bool = True) -> Triage:
    """LLM triage. With fallback=True, any LLM failure returns the rules answer instead."""
    usage = usage or Usage()
    try:
        resp = chat(client, usage, model=model, messages=build_messages(enq),
                    response_format={"type": "json_object"})
        return parse_reply(resp.choices[0].message.content or "", enq)
    except DailyLimitReached:
        if not fallback:
            raise
        result = rules.triage_rules(enq)
    except Exception:  # noqa: BLE001
        if not fallback:
            raise
        result = rules.triage_rules(enq)
    result.method = "rules_fallback"
    return result
