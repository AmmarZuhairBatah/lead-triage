"""Baseline: keyword and regex rules, no LLM. The eval compares the LLM against this."""
import re

from .schema import Enquiry, Extracted, Triage
from .text import detect_language, find_email, find_phone, normalise_digits, EMAIL_RE, PHONE_RE

# Checked in this order; the first alias found wins, so specific names come before "jumeirah".
AREA_ALIASES: list[tuple[str, tuple[str, ...]]] = [
    ("Palm Jumeirah", ("palm jumeirah", "the palm", "palm", "نخلة جميرا", "النخلة")),
    ("JVC", ("jumeirah village circle", "jvc", "قرية جميرا الدائرية", "جي في سي")),
    ("JLT", ("jumeirah lake towers", "jumeirah lakes towers", "jlt", "أبراج بحيرات جميرا", "ابراج بحيرات جميرا")),
    ("Dubai Marina", ("dubai marina", "marina", "دبي مارينا", "المارينا", "مارينا", "مرسى دبي")),
    ("Downtown Dubai", ("downtown", "burj khalifa", "داون تاون", "داونتاون", "وسط مدينة دبي", "برج خليفة")),
    ("Business Bay", ("business bay", "الخليج التجاري", "بزنس باي", "بيزنس باي")),
    ("Dubai Hills", ("dubai hills", "دبي هيلز")),
    ("DAMAC Hills", ("damac hills", "داماك هيلز")),
    ("Arabian Ranches", ("arabian ranches", "المرابع العربية")),
    ("Al Barsha", ("al barsha", "barsha", "البرشاء", "البرشا")),
    ("Dubai Creek Harbour", ("creek harbour", "creek harbor", "ميناء خور دبي", "خور دبي", "كريك هاربر")),
    ("Deira", ("deira", "ديرة")),
    ("Mirdif", ("mirdif", "mirdiff", "مردف")),
    ("Sharjah", ("sharjah", "الشارقة", "شارقة")),
    ("Jumeirah", ("jumeirah", "jumeira", "جميرا")),
]

INTENT_KEYWORDS: dict[str, tuple[str, ...]] = {
    "spam": ("seo", "backlink", "crypto", "bitcoin", "guaranteed return", "click here", "loan offer",
             "casino", "marketing services", "website design", "web design", "lead generation service",
             "followers", "تسويق إلكتروني", "ربح مضمون", "اضغط هنا", "عملات رقمية", "متابعين", "خدمات تسويق"),
    "complaint": ("complaint", "complain", "disappointed", "unacceptable", "refund", "still waiting",
                  "no one called", "nobody called", "never replied", "never responded", "deposit back",
                  "poor service", "terrible", "unprofessional", "شكوى", "سيء", "سيئة", "لم يرد", "ما حد رد",
                  "استرجاع", "استرداد", "غير مقبول", "تأخير", "محبط"),
    "viewing": ("viewing", "view the", "view it", "see it", "come and see", "a visit", "visit the", "see the apartment", "see the villa", "see the unit",
                "schedule a", "appointment", "معاينة", "زيارة", "موعد", "أشوف الشقة", "اشوف الشقة", "أشوف الفيلا"),
    "sell": ("sell my", "selling my", "list my", "listing my", "listing it", "how much could i get", "valuation", "worth", "want to sell",
             "بيع شقتي", "بيع فيلتي", "أبيع", "ابيع", "تقييم", "أعرض شقتي", "بيع عقاري"),
    "rent": ("rent", "rental", "lease", "tenancy", "per year", "yearly", "annual", "cheques", "per month",
             "إيجار", "ايجار", "استئجار", "أستأجر", "استأجر", "سنوي", "شيكات", "شهري"),
    "buy": ("buy", "purchase", "invest", "off-plan", "off plan", "mortgage", "for sale", "own a",
            "شراء", "أشتري", "اشتري", "تملك", "للبيع", "استثمار", "على الخارطة", "تمويل عقاري"),
}
TIE_ORDER = ("spam", "complaint", "viewing", "sell", "rent", "buy")

URGENT_WORDS = ("urgent", "asap", "as soon as possible", "this week", "today", "tomorrow", "immediately",
                "right away", "عاجل", "ضروري", "بأسرع وقت", "باسرع وقت", "هذا الأسبوع", "هالأسبوع", "اليوم",
                "بكرة", "غدا", "غداً", "فوراً", "فورا")

WORD_NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
                "واحدة": 1, "واحد": 1, "ثلاث": 3, "ثلاثة": 3, "أربع": 4, "اربع": 4, "أربعة": 4, "خمس": 5, "خمسة": 5}

NOT_NAMES = {"thanks", "thank", "regards", "please", "hello", "hi", "today", "tomorrow", "asap", "sunday",
             "monday", "friday", "saturday", "the", "very", "click", "contact", "message", "call"}
NOT_NAMES_AR = {"الآن", "الحين", "المبلغ", "المدير", "رقمي", "شكرا", "شكراً", "انستغرام", "للتسجيل", "معنا", "درهم"}

ROUTES = {"buy": "sales", "viewing": "sales", "rent": "lettings", "sell": "listings",
          "complaint": "support", "spam": "ignore"}


def _has(text: str, word: str) -> bool:
    """Whole-word match for Latin words; substring match for Arabic (prefixes like و/ال attach)."""
    if re.search(r"[A-Za-z]", word):
        return re.search(r"(?<![a-z])" + re.escape(word) + r"(?![a-z])", text) is not None
    return word in text


def classify(text: str) -> str:
    low = text.lower()
    scores = {intent: sum(_has(low, w) for w in words) for intent, words in INTENT_KEYWORDS.items()}
    best = max(scores.values())
    if best == 0:
        return "buy"
    return next(i for i in TIE_ORDER if scores[i] == best)


def find_area(text: str):
    low = text.lower()
    for area, aliases in AREA_ALIASES:
        if any(_has(low, a) for a in aliases):
            return area
    return None


def find_bedrooms(text: str):
    low = normalise_digits(text.lower())
    if "studio" in low or "استوديو" in low or "ستوديو" in low:
        return 0
    m = re.search(r"(\d)\s*-?\s*(?:bed(?:room)?s?|br|b/r|bhk)\b", low)
    if m:
        return int(m.group(1))
    m = re.search(r"\b(one|two|three|four|five|six)[\s-]+bed", low)
    if m:
        return WORD_NUMBERS[m.group(1)]
    if "غرفتين" in low or "غرفتان" in low:
        return 2
    m = re.search(r"(\d)\s*غرف", low)
    if m:
        return int(m.group(1))
    m = re.search(r"(واحدة|ثلاث|ثلاثة|أربع|اربع|أربعة|خمس|خمسة)\s*غرف|غرف(?:ة|ه)?\s*(?:نوم\s*)?(واحدة)", low)
    if m:
        return WORD_NUMBERS[m.group(1) or m.group(2)]
    return None


def find_budget(text: str):
    """Largest money-looking amount >= 10,000 AED. Monthly rent is turned into yearly."""
    low = normalise_digits(text.lower())
    low = PHONE_RE.sub(" ", EMAIL_RE.sub(" ", low))
    found = []
    for m in re.finditer(r"(\d+(?:[.,]\d+)*)\s*(m\b|mn\b|million|مليون|k\b|thousand|ألف|الف|ك\b)?", low):
        raw, unit = m.group(1), m.group(2) or ""
        if re.fullmatch(r"\d{1,3}(,\d{3})+", raw):
            value = float(raw.replace(",", ""))
        else:
            value = float(raw.replace(",", "."))
        if unit in ("m", "mn", "million", "مليون"):
            value *= 1_000_000
        elif unit in ("k", "thousand", "ألف", "الف", "ك"):
            value *= 1_000
        tail = low[m.end():m.end() + 25]
        if value >= 1_000 and ("month" in tail or "شهر" in tail):
            value *= 12
        found.append(value)
    if "مليونين" in low:
        found.append(2_000_000)
    if re.search(r"مليون\s*ونص", low) and not re.search(r"\d\s*مليون\s*ونص", low):
        found.append(1_500_000)
    elif re.search(r"(?<!\d\s)مليون", low) and not any(v >= 1_000_000 for v in found):
        found.append(1_000_000)
    found = [v for v in found if v >= 10_000]
    return int(max(found)) if found else None


def find_name(text: str, sender_name=None):
    if sender_name and sender_name.strip():
        return sender_name.strip()
    m = re.search(r"(?:my name is|this is|i am|i'm)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)", text)
    if m and m.group(1).lower() not in {"looking", "interested", "writing", "trying"}:
        return m.group(1)
    m = re.search(r"(?:اسمي|معك|معاك)\s+([\u0621-\u064A]+(?:\s+[\u0621-\u064A]+)?)", text)
    if m:
        return m.group(1).split()[0] if m.group(1).split()[-1] in {"من", "و"} else m.group(1)
    m = re.search(r"(?:regards|thanks|thank you|cheers|best),?\s*\n?\s*([A-Z][a-z']+(?:\s+[A-Z][a-z']+)?)\s*$", text.strip(), re.I)
    if m:
        return m.group(1)
    # A name signed at the end: "... - Raj", "... Lena Fischer", "Ali - 050..." or Arabic "... ، يوسف الحمادي"
    tail = PHONE_RE.sub("", EMAIL_RE.sub("", normalise_digits(text))).strip(" .-,،\n")
    m = re.search(r"(?:^|[.!?\-،,\n])\s*([A-Z][a-z']+(?:\s+[A-Z][a-z']+)?)\s*[-–]?\s*$", tail)
    if m and m.group(1).split()[0].lower() not in NOT_NAMES:
        return m.group(1)
    m = re.search(r"(?:^|[.!?،,\n])\s*([\u0621-\u064A]+(?:\s+[\u0621-\u064A]+)?)\s*$", tail)
    if m and not any(w in NOT_NAMES_AR for w in m.group(1).split()):
        return m.group(1)
    return None


def is_urgent(text: str) -> bool:
    low = text.lower()
    return any(_has(low, w) for w in URGENT_WORDS)


def route_and_priority(intent: str, fields: Extracted):
    route = ROUTES[intent]
    if intent == "spam":
        return route, "low"
    if intent == "complaint" or fields.urgent:
        return route, "high"
    return route, "normal"


TEMPLATES = {
    "en": {
        "buy": "Hi {name},\n\nThanks for your enquiry about buying{where}. One of our sales consultants will contact you shortly with suitable options.\n\nBest regards,\nThe Sales Team",
        "rent": "Hi {name},\n\nThanks for your rental enquiry{where}. Our leasing team will share available units that match your needs shortly.\n\nBest regards,\nThe Leasing Team",
        "sell": "Hi {name},\n\nThanks for considering us to sell your property{where}. A listings consultant will contact you to arrange a free valuation.\n\nBest regards,\nThe Listings Team",
        "viewing": "Hi {name},\n\nThanks for your viewing request{where}. We will confirm a time with you shortly.\n\nBest regards,\nThe Sales Team",
        "complaint": "Hi {name},\n\nWe are sorry about your experience. A manager will review this and contact you within one working day.\n\nBest regards,\nCustomer Care",
        "spam": "",
    },
    "ar": {
        "buy": "مرحباً {name}،\n\nشكراً لاستفسارك عن الشراء{where}. سيتواصل معك أحد مستشاري المبيعات قريباً بخيارات مناسبة.\n\nمع التحية،\nفريق المبيعات",
        "rent": "مرحباً {name}،\n\nشكراً لاستفسارك عن الإيجار{where}. سيرسل لك فريق التأجير الوحدات المتاحة المناسبة قريباً.\n\nمع التحية،\nفريق التأجير",
        "sell": "مرحباً {name}،\n\nشكراً لاختيارك لنا لبيع عقارك{where}. سيتواصل معك أحد مستشارينا لترتيب تقييم مجاني.\n\nمع التحية،\nفريق العقارات المعروضة",
        "viewing": "مرحباً {name}،\n\nشكراً لطلب المعاينة{where}. سنؤكد معك الموعد قريباً.\n\nمع التحية،\nفريق المبيعات",
        "complaint": "مرحباً {name}،\n\nنعتذر عن تجربتك. سيراجع أحد المدراء طلبك ويتواصل معك خلال يوم عمل واحد.\n\nمع التحية،\nخدمة العملاء",
        "spam": "",
    },
}


def template_reply(intent: str, language: str, fields: Extracted) -> str:
    name = fields.name or ("there" if language == "en" else "")
    where = ""
    if fields.area:
        where = f" in {fields.area}" if language == "en" else f" في {fields.area}"
    return TEMPLATES[language][intent].format(name=name, where=where).replace("مرحباً ،", "مرحباً،")


def triage_rules(enq: Enquiry) -> Triage:
    text = enq.message
    intent = classify(text)
    language = detect_language(text)
    fields = Extracted(
        name=find_name(text, enq.sender_name),
        phone=find_phone(text),
        email=find_email(text) or (enq.sender_email.lower() if enq.sender_email else None),
        budget_aed=find_budget(text),
        area=find_area(text),
        bedrooms=find_bedrooms(text),
        urgent=is_urgent(text),
    )
    route, priority = route_and_priority(intent, fields)
    return Triage(intent=intent, language=language, fields=fields,
                  reply_draft=template_reply(intent, language, fields),
                  route=route, priority=priority, method="rules",
                  status="ignored" if intent == "spam" else "awaiting_approval")
