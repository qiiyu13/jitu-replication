# Blind labelling task

You label business questions for an e-commerce database, in Indonesian or English. Judge each question only from its text. Do not read anything else in this project: no files outside `audit/`.

Reference date: today is 2018-08-22 and data ends 2018-08-21. Weeks start Monday. An open period ends at 2018-08-21. When a partial current period is compared with an earlier one, the earlier period covers the same number of days.

For each question output one JSON line with these keys:
- `qid`: copied exactly
- `answerable`: true if one listed metric and one operation can answer it, else false
- `reason`: if not answerable, `not_in_catalog` or `out_of_scope_operation` (forecast, cause, what-if, correlation, clustering, recommendation); else null
- `metric`: the single best id from `audit/metrics.txt`, or null. Pick the metric with no extra qualifier unless the question states one.
- `op`: `value`, `compare`, `rank`, `trend`, or null
- `states`: list of two-letter Brazilian state codes named, else []
- `categories`: list of product categories named, in English snake_case, else []
- `period`: [start, end] as ISO dates, or null if no date is stated
- `compare_period`: [start, end] for the second period of a period comparison, else null
- `dim`: for rank: `state` or `category`, else null
- `k`: for rank: the number asked for (1 if unstated), else null
- `dir`: for rank: `top` or `bottom`, else null
- `grain`: for trend: `day`, `week` or `month`, else null
- `odd`: true if the question reads as unnatural or ungrammatical, else false
- `ambiguous`: true if two labels are genuinely defensible, else false
- `note`: short note or empty

Label every question in the batch. Write one line per question with no other text.
