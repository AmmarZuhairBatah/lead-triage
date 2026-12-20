# Eval results: test set (30 enquiries)

| Metric | Rules baseline | LLM (allam-2-7b) |
|---|---|---|
| Answered | 30 | 30 |
| Intent correct | 20/30 (67%) | 29/30 (97%) |
|   English enquiries | 12/19 (63%) | 18/19 (95%) |
|   Arabic enquiries | 8/11 (73%) | 11/11 (100%) |
| Field: name | 24/30 (80%) | 27/30 (90%) |
| Field: phone | 30/30 (100%) | 30/30 (100%) |
| Field: email | 30/30 (100%) | 30/30 (100%) |
| Field: budget_aed | 28/30 (93%) | 26/30 (87%) |
| Field: area | 30/30 (100%) | 24/30 (80%) |
| Field: bedrooms | 29/30 (97%) | 20/30 (67%) |
| Field: urgent | 27/30 (90%) | 28/30 (93%) |
| Whole lead correct (intent + all 7 fields) | 11/30 (37%) | 11/30 (37%) |
| Reply passes checks | 23/30 (77%) | 27/30 (90%) |
| Avg seconds per enquiry | 0.00 | 10.29 |
| Avg tokens per enquiry | 0 | 1031 |
| Unusable LLM answers | 0 | 0 |

Reply checks: a reply exists (none for spam), same language as the enquiry, no 4+ digit number the customer didn't give, uses their first name if known.

**Rules baseline misses:** t03 intent; t04 intent; t05 intent; t06 name,urgent; t08 name,intent; t10 name; t12 name,urgent; t14 name; t15 bedrooms; t16 intent; t17 name; t18 budget_aed; t20 intent; t21 budget_aed; t23 intent; t25 urgent; t27 intent; t28 intent; t30 intent

**Rules baseline reply fails:** t05 ; t08 uses_name; t12 uses_name; t14 uses_name; t17 uses_name; t20 ; t28 

**LLM (allam-2-7b) misses:** t02 name,budget_aed,urgent; t03 area,bedrooms; t04 intent; t06 area,bedrooms; t07 name; t08 bedrooms; t11 budget_aed; t12 budget_aed,bedrooms; t13 area,bedrooms; t14 bedrooms; t15 bedrooms; t18 budget_aed,urgent; t21 name; t23 area; t24 bedrooms; t25 bedrooms; t26 bedrooms; t27 area; t30 area

**LLM (allam-2-7b) reply fails:** t02 no_new_numbers; t08 no_phone_or_placeholder; t11 no_new_numbers
