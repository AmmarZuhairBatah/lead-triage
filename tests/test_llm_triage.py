import pytest

from triage.llm import Usage
from triage.llm_triage import parse_reply, triage_llm
from triage.schema import Enquiry
from tests.fake_llm import BrokenClient, FakeClient

MSG = "Hi, I'm Sara. Looking to buy a 2 bed in Dubai Marina, budget 2.2M. Call 050 123 4567 this week"
GOOD = {"intent": "buy", "name": "Sara", "phone": "050 123 4567", "email": None, "budget_aed": 2200000,
        "area": "Dubai Marina", "bedrooms": 2, "urgent": True, "reply_draft": "Hi Sara, thanks..."}


def test_good_reply_is_parsed_and_routed():
    usage = Usage()
    t = triage_llm(Enquiry(message=MSG), FakeClient(GOOD), usage)
    assert t.method == "llm" and t.intent == "buy" and t.route == "sales" and t.priority == "high"
    assert t.fields.phone == "971501234567" and t.fields.budget_aed == 2_200_000
    assert usage.calls == 1 and usage.total_tokens == 150


def test_invented_phone_is_dropped():
    t = parse_reply('{"intent":"buy","phone":"0509999999","reply_draft":"x"}', Enquiry(message="I want to buy"))
    assert t.fields.phone is None


def test_area_outside_list_becomes_null_and_aliases_map():
    t = parse_reply('{"intent":"rent","area":"Jumeirah Village Circle","reply_draft":"x"}', Enquiry(message="rent in JVC"))
    assert t.fields.area == "JVC"
    t = parse_reply('{"intent":"rent","area":"Abu Dhabi","reply_draft":"x"}', Enquiry(message="rent"))
    assert t.fields.area is None


def test_spam_gets_no_reply():
    t = parse_reply('{"intent":"spam","reply_draft":"Thanks!"}', Enquiry(message="seo offer"))
    assert t.reply_draft == "" and t.route == "ignore"


@pytest.mark.parametrize("bad", ["not json", '{"intent":"party"}'])
def test_bad_json_raises(bad):
    with pytest.raises(ValueError):
        parse_reply(bad, Enquiry(message="hello there"))


def test_fallback_to_rules_when_llm_fails():
    t = triage_llm(Enquiry(message=MSG), BrokenClient(), Usage())
    assert t.method == "rules_fallback" and t.intent == "buy"
    with pytest.raises(RuntimeError):
        triage_llm(Enquiry(message=MSG), BrokenClient(), Usage(), fallback=False)
