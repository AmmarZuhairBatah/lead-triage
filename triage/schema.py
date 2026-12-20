"""Data shapes shared by the API, the baseline, the LLM triage and the eval."""
from typing import Literal, Optional

from pydantic import BaseModel, Field

Intent = Literal["buy", "rent", "sell", "viewing", "complaint", "spam"]
INTENTS: tuple[str, ...] = ("buy", "rent", "sell", "viewing", "complaint", "spam")

# Areas the agency covers. The LLM and the rules must answer with one of these or null.
AREAS: tuple[str, ...] = (
    "Dubai Marina", "Downtown Dubai", "Business Bay", "Palm Jumeirah", "JVC", "JLT",
    "Dubai Hills", "Arabian Ranches", "Al Barsha", "Deira", "Dubai Creek Harbour",
    "Jumeirah", "Mirdif", "DAMAC Hills", "Sharjah",
)


class Enquiry(BaseModel):
    message: str = Field(..., min_length=3, max_length=4000)
    sender_name: Optional[str] = Field(None, max_length=120)
    sender_email: Optional[str] = Field(None, max_length=200)
    channel: str = Field("web_form", max_length=40)


class Extracted(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None  # digits only, with country code, e.g. 971501234567
    email: Optional[str] = None
    budget_aed: Optional[int] = None  # purchase price, or yearly rent for rentals
    area: Optional[str] = None  # one of AREAS
    bedrooms: Optional[int] = None  # 0 = studio
    urgent: bool = False


class Triage(BaseModel):
    intent: Intent
    language: Literal["en", "ar"]
    fields: Extracted
    reply_draft: str = ""
    route: str = ""  # sales, lettings, listings, support, ignore
    priority: Literal["high", "normal", "low"] = "normal"
    method: str = ""  # "llm" or "rules"
    status: str = "awaiting_approval"
