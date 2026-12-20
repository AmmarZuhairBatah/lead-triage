# Eval results: test set (30 enquiries)

| Metric | Rules baseline | LLM (openai/gpt-oss-120b) |
|---|---|---|
| Answered | 30 | 30 |
| Intent correct | 20/30 (67%) | 29/30 (97%) |
|   English enquiries | 12/19 (63%) | 18/19 (95%) |
|   Arabic enquiries | 8/11 (73%) | 11/11 (100%) |
| Field: name | 24/30 (80%) | 30/30 (100%) |
| Field: phone | 30/30 (100%) | 30/30 (100%) |
| Field: email | 30/30 (100%) | 30/30 (100%) |
| Field: budget_aed | 28/30 (93%) | 30/30 (100%) |
| Field: area | 30/30 (100%) | 28/30 (93%) |
| Field: bedrooms | 29/30 (97%) | 29/30 (97%) |
| Field: urgent | 27/30 (90%) | 24/30 (80%) |
| Whole lead correct (intent + all 7 fields) | 11/30 (37%) | 22/30 (73%) |
| Reply passes checks | 23/30 (77%) | 28/30 (93%) |
| Avg seconds per enquiry | 0.00 | 8.69 |
| Avg tokens per enquiry | 0 | 972 |
| Unusable LLM answers | 0 | 0 |

Reply checks: a reply exists (none for spam), same language as the enquiry, no 4+ digit number the customer didn't give, uses their first name if known.

**Rules baseline misses:** t03 intent; t04 intent; t05 intent; t06 name,urgent; t08 name,intent; t10 name; t12 name,urgent; t14 name; t15 bedrooms; t16 intent; t17 name; t18 budget_aed; t20 intent; t21 budget_aed; t23 intent; t25 urgent; t27 intent; t28 intent; t30 intent

**Rules baseline reply fails:** t05 ; t08 uses_name; t12 uses_name; t14 uses_name; t17 uses_name; t20 ; t28 

**LLM (openai/gpt-oss-120b) misses:** t04 urgent; t13 urgent; t16 urgent,intent; t22 urgent; t23 area,urgent; t26 bedrooms; t27 urgent; t30 area

**LLM (openai/gpt-oss-120b) reply fails:** t21 no_new_numbers; t23 same_language,uses_name
