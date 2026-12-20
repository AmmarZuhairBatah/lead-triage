# Lead Triage: AI enquiry triage for a real-estate agency (English + Arabic)

**Live demo:** https://lead-triage-gyz6.onrender.com (free tier: first load can take a minute) · **Stack:** n8n · FastAPI · Docker · Groq LLM · Python

## Problem
Agencies get enquiries from web forms, portals and email in English and Arabic. Someone has to read each one, work out what the person wants, copy the details into a sheet or CRM and write a reply. Hot leads wait while spam and complaints get mixed in.

## What it does
1. **n8n** receives an enquiry from its own web form or a `POST /webhook/lead` endpoint (for a website contact form or an email forwarder).
2. n8n calls a **FastAPI** service (`POST /triage`) running in **Docker**.
3. The service makes one LLM call that returns JSON: **intent** (buy, rent, sell, viewing, complaint, spam), **name, phone, email, budget (AED), area, bedrooms, urgency**, and a **reply draft in the customer's language**.
4. Code, not the LLM, checks every field: phone and email must really be in the message, the area must be on the agency's list, language comes from the script, and routing and priority are fixed rules. If the LLM fails, the keyword/regex baseline answers instead, so a lead is never lost.
5. n8n saves the lead to a **leads table** with status `awaiting_approval`. A person approves the reply before anything is sent.

![n8n workflow](screenshots/n8n-workflow.png)

![Enquiry form in n8n](screenshots/n8n-form.png)

## Data
70 synthetic enquiries written for this project (no real customer data): 40 **dev** enquiries used while building the rules and prompt, and 30 **held-out test** enquiries written after the rules and prompt were frozen (`data/TEST_SET_FROZEN.txt`). About 40% are Arabic (Gulf dialect and MSA), with Arabic-Indic digits, monthly vs yearly rent, word numbers ("مليونين"), sign-off names and mixed intents.

## Results
Held-out test set (30 enquiries, never used while building), LLM = `openai/gpt-oss-120b` on Groq:

| Metric | Rules baseline | LLM |
|---|---|---|
| Intent correct | 20/30 (67%) | **29/30 (97%)** |
| Intent, Arabic enquiries | 8/11 (73%) | **11/11 (100%)** |
| Name / budget correct | 24/30 · 28/30 | **30/30 · 30/30** |
| Area / bedrooms correct | 30/30 · 29/30 | 28/30 · 29/30 |
| Urgent flag correct | **27/30 (90%)** | 24/30 (80%) |
| **Whole lead correct** (intent + all 7 fields) | 11/30 (37%) | **22/30 (73%)** |
| Reply passes checks | 23/30 (77%) | **28/30 (93%)** |
| Time / tokens per enquiry | ~0 s · 0 | 8.7 s · ~970 |

What this shows:
- **The rules looked as good as the LLM on the dev set (34/40 vs 33/40 whole-lead) but fell to 37% on new enquiries.** Keyword rules overfit to the wording they were tuned on; the LLM held up at 73%.
- **Model size matters.** A 7B Arabic model (`allam-2-7b`) scored only 11/30 whole-lead on the same test, no better than the rules, mostly missing area and bedrooms.
- **The LLM's weak spot is urgency:** all 6 misses flag a lead as urgent when the label says it isn't (e.g. a viewing "this Thursday"). The prompt says "within about a week" while the labels only mark explicit urgency words, so the definition needs tightening. It never missed a truly urgent lead.
- Reply fails: one English complaint got an Arabic reply (t23), and one is a checker false alarm (budget written in Arabic words, t21).

Full tables and every miss: `results/summary_test_openai_gpt-oss-120b.md`, `results/summary_dev_openai_gpt-oss-120b.md`, `results/summary_test_allam-2-7b.md`. Fields are scored exactly against hand labels. Reply checks: same language as the enquiry, no 4+ digit number the customer didn't give (a possible invented price), no phone number or stray placeholder, uses the customer's name, and no reply for spam. After a first dev run the prompt and checks were fixed once (no promised refunds, no phone numbers in replies, a checker bug), then frozen before the test run.

## Run it
```powershell
copy .env.example .env      # add your free Groq key from https://console.groq.com/keys
docker compose up -d --build
```
- API docs: http://localhost:7860/docs · demo page: http://localhost:7860
- n8n: http://localhost:5678 → create a Data table called `leads` (columns listed below) → import `n8n/lead-triage-workflow.json` → pick the `leads` table in the last node → Publish.

Leads table columns: `received_at, channel, intent, route, priority, language, name, phone, email, budget_aed (number), area, bedrooms (number), urgent (boolean), message, reply_draft, status, answered_by`.

Eval and tests (Python 3.12+):
```powershell
python -m venv .venv; .\.venv\Scripts\pip install -r requirements-dev.txt
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python eval.py --set test
```

## Tools
Python, FastAPI, Pydantic, Groq API, n8n (form trigger, webhook, HTTP request, code, data table), Docker / Docker Compose, pytest.

## Limits
Synthetic enquiries, so real messages will be messier. The area list is a fixed set of 15 Dubai/Sharjah areas. The demo page is rate-limited (20 enquiries a day) to stay on Groq's free tier.
