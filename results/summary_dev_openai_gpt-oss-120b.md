# Eval results: dev set (40 enquiries)

| Metric | Rules baseline | LLM (openai/gpt-oss-120b) |
|---|---|---|
| Answered | 40 | 40 |
| Intent correct | 40/40 (100%) | 40/40 (100%) |
|   English enquiries | 26/26 (100%) | 26/26 (100%) |
|   Arabic enquiries | 14/14 (100%) | 14/14 (100%) |
| Field: name | 37/40 (92%) | 40/40 (100%) |
| Field: phone | 40/40 (100%) | 40/40 (100%) |
| Field: email | 40/40 (100%) | 40/40 (100%) |
| Field: budget_aed | 37/40 (92%) | 40/40 (100%) |
| Field: area | 40/40 (100%) | 39/40 (98%) |
| Field: bedrooms | 40/40 (100%) | 40/40 (100%) |
| Field: urgent | 39/40 (98%) | 34/40 (85%) |
| Whole lead correct (intent + all 7 fields) | 34/40 (85%) | 33/40 (82%) |
| Reply passes checks | 37/40 (92%) | 40/40 (100%) |
| Avg seconds per enquiry | 0.00 | 7.13 |
| Avg tokens per enquiry | 0 | 966 |
| Unusable LLM answers | 0 | 0 |

Reply checks: a reply exists (none for spam), same language as the enquiry, no 4+ digit number the customer didn't give, uses their first name if known.

**Rules baseline misses:** d01 name; d21 budget_aed; d26 name; d31 budget_aed,urgent; d36 name; d39 budget_aed

**Rules baseline reply fails:** d01 uses_name; d26 uses_name; d36 uses_name

**LLM (openai/gpt-oss-120b) misses:** d06 urgent; d10 area; d11 urgent; d12 urgent; d27 urgent; d28 urgent; d35 urgent

**LLM (openai/gpt-oss-120b) reply fails:** none
