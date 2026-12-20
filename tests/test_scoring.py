from triage.scoring import reply_checks, score_one

ITEM = {"id": "x", "message": "Hi I'm Sara, budget 2.2M, call 0501234567",
        "expected": {"intent": "buy", "name": "Sara", "phone": "971501234567", "email": None, "budget_aed": 2200000,
                     "area": None, "bedrooms": None, "urgent": False}}


def pred(**kw):
    p = {"intent": "buy", "reply_draft": "Hi Sara, thanks for your enquiry.",
         "fields": {"name": "sara", "phone": "971501234567", "email": None, "budget_aed": 2200000,
                    "area": None, "bedrooms": None, "urgent": False}}
    p.update(kw)
    return p


def test_all_correct():
    s = score_one(ITEM, pred())
    assert s["all_correct"] and s["reply"]["ok"]


def test_invented_price_fails_reply_check():
    r = reply_checks(ITEM["message"], ITEM["expected"], pred(reply_draft="Hi Sara, we have one at AED 1,950,000."))
    assert not r["no_new_numbers"] and not r["ok"]


def test_wrong_language_fails():
    r = reply_checks(ITEM["message"], ITEM["expected"], pred(reply_draft="مرحبا سارة"))
    assert not r["same_language"]


def test_reformatted_amount_is_not_new():
    msg = "2 bed in Al Barsha, budget 110k"
    exp = dict(ITEM["expected"], name=None)
    assert reply_checks(msg, exp, pred(reply_draft="Thanks, a 2-bed at AED 110,000 a year noted."))["no_new_numbers"]


def test_phone_or_placeholder_in_reply_fails():
    exp = dict(ITEM["expected"], name=None)
    assert not reply_checks("hi", exp, pred(reply_draft="Call me on 050 123 4567"))["ok"]
    assert not reply_checks("hi", exp, pred(reply_draft="My number is 050[REDACTED]"))["ok"]
    assert reply_checks("hi", exp, pred(reply_draft="Best regards, {agent_name}"))["ok"]


def test_monthly_to_yearly_is_not_new():
    exp = dict(ITEM["expected"], name=None)
    msg = "studio in Deira, max AED 3,500 per month"
    assert reply_checks(msg, exp, pred(reply_draft="AED 3,500 per month (AED 42,000 per year)"))["no_new_numbers"]
