from triage.rules import classify, find_area, find_bedrooms, find_budget, find_name, triage_rules
from triage.schema import Enquiry
from triage.text import detect_language, find_phone, normalise_phone


def test_phone_formats():
    assert find_phone("call 050 123 4567") == "971501234567"
    assert find_phone("رقمي ٠٥٥١٢٣٤٥٦٧") == "971551234567"
    assert find_phone("+971 52 337 9910") == "971523379910"
    assert normalise_phone("123") is None


def test_budget_units():
    assert find_budget("budget AED 2.1M") == 2_100_000
    assert find_budget("max 65k a year") == 65_000
    assert find_budget("8,000 AED per month") == 96_000
    assert find_budget("الميزانية ١٢٠ ألف") == 120_000
    assert find_budget("بسعر حوالي مليونين") == 2_000_000
    assert find_budget("call 050 123 4567") is None


def test_area_bedrooms_language():
    assert find_area("near the marina") == "Dubai Marina"
    assert find_area("Palm Jumeirah villa") == "Palm Jumeirah"
    assert find_bedrooms("a studio please") == 0
    assert find_bedrooms("شقة غرفتين") == 2
    assert detect_language("أبحث عن شقة") == "ar"


def test_classify_and_name():
    assert classify("We offer SEO and backlinks") == "spam"
    assert classify("I want to sell my villa") == "sell"
    assert find_name("Hi, my name is Sara Khan. Looking") == "Sara Khan"
    assert find_name("anything", sender_name="Form Name") == "Form Name"


def test_triage_rules_routes_spam_to_ignore():
    t = triage_rules(Enquiry(message="Click here for crypto profits"))
    assert t.intent == "spam" and t.route == "ignore" and t.reply_draft == "" and t.status == "ignored"
