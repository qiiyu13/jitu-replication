"""Router layer: shortlist, three decision models, three LLMs, rules-only, and LLM-writes-SQL prompts."""
import json, re
import orclient as o
from catalog import METRICS, grams

DECISION = {"jev": "typesafe/jev-1.14", "clef": "cloudflare/clef", "msd": "microsoft/microsoft-decision-1"}
LLM = {"gpt4omini": ("openai/gpt-4o-mini", "OpenAI"), "haiku55": ("anthropic/claude-haiku-5.5", None), "gemini31fl": ("google/gemini-3.1-flash-lite", None)}
NONE = "none_of_these"
OPS = {"value": "Retrieve one number", "compare": "Compare two periods or two entities", "rank": "Order entities and return the highest or lowest", "trend": "Show a series over time", NONE: "Anything else: forecasts, what-if, causes (why), correlation, clustering, recommendations, or a question that is no data request"}
DIMS = {"state": "Ranks Brazilian states", "category": "Ranks product categories", "none": "The question does not rank anything"}
I_METRIC = "Which catalog metric does this business question ask for? Pick none_of_these when no listed metric measures what is asked. The question may be in Indonesian or English."
I_OP = "What kind of data operation does this business question ask for? The question may be in Indonesian or English."
I_DIM = "If this business question ranks entities, what does it rank? The question may be in Indonesian or English."

def _index(m):
    return grams(" ".join([m["label"], m["desc"]] + m["aliases"]))

_G = {k: _index(v) for k, v in METRICS.items()}

def shortlist(q, ids, n=20):  # 10 lost 24% recall on the calibration split at size 48
    g = grams(q)
    ranked = sorted(ids, key=lambda i: (-len(g & _G[i]) / (len(g) ** .5 * len(_G[i]) ** .5), i))
    return sorted(ranked[:n])

def crit_metric(ids):
    c = {i: f"{METRICS[i]['label']}: {METRICS[i]['desc']}" for i in ids}
    c[NONE] = "No listed metric measures what the question asks"
    return c

def decide(model, q, instr, crit):
    r = o.call("/alpha/decisions", {"model": model, "state": q, "questions": {"x": {"type": "choice", "instructions": instr, "criteria": crit}}})
    if "error" in r: return dict(choice=None, conf=0.0, cost=0, lat=0, err=str(r["error"])[:200])
    a = r["resp"]["answers"]["x"]; u = r["resp"].get("usage", {})
    return dict(choice=a.get("choice"), conf=float(a.get("confidence") or 0), probs=a.get("probabilities"), cost=u.get("cost", 0) or 0, lat=r["latency"], served=r["resp"].get("model"))

def chat_body(key, msgs, max_tokens):
    mid, prov = LLM[key]
    b = {"model": mid, "messages": msgs, "max_tokens": max_tokens, "temperature": 0, "reasoning": {"enabled": False}}
    if prov: b["provider"] = {"order": [prov], "allow_fallbacks": False}
    return b

def parse(t):
    t = t or ""
    i = max(t.rfind('{"sql"'), t.rfind('{"choice"'))   # a model may correct itself; the last object wins
    if i < 0:
        m = re.search(r"\{.*\}", t, re.S); t = m[0] if m else ""
    else:
        t = t[i:t.rfind("}") + 1]
    try: return json.loads(t)
    except Exception: return None

def llm(key, q, instr, crit):
    opts = "\n".join(f"- {k}: {v}" for k, v in crit.items())
    p = f"{instr}\n\nOptions:\n{opts}\n\nQuestion: {q}\n\nReply with JSON only: {{\"choice\": \"<option id>\", \"confidence\": <probability from 0 to 1 that the choice is right>}}"
    r = o.call("/v1/chat/completions", chat_body(key, [{"role": "user", "content": p}], 60))
    if "error" in r: return dict(choice=None, conf=0.0, cost=0, lat=0, err=str(r["error"])[:200])
    t = r["resp"]["choices"][0]["message"].get("content"); j = parse(t) or {}; u = r["resp"].get("usage", {})
    if j.get("choice") not in crit:   # a model that reasons in prose before the JSON gets one longer retry
        r2 = o.call("/v1/chat/completions", chat_body(key, [{"role": "user", "content": p}], 300))
        if "resp" in r2:
            t = r2["resp"]["choices"][0]["message"].get("content"); j = parse(t) or {}
            u = dict(cost=(u.get("cost", 0) or 0) + (r2["resp"].get("usage", {}).get("cost", 0) or 0)); r = dict(resp=r["resp"], latency=r["latency"] + r2["latency"])
    c = j.get("choice")
    try: conf = min(max(float(j.get("confidence", 0)), 0), 1)
    except Exception: conf = 0.0
    return dict(choice=c if c in crit else None, conf=conf, cost=u.get("cost", 0) or 0, lat=r["latency"], served=r["resp"].get("provider"), raw=None if c in crit else (t or "")[:120])

def route(system, q, ids):
    """Fill metric, op and dim. Parallel in production, so latency is the slowest of the three."""
    call = (lambda i, c: decide(DECISION[system], q, i, c)) if system in DECISION else (lambda i, c: llm(system, q, i, c))
    return dict(metric=call(I_METRIC, crit_metric(ids)), op=call(I_OP, OPS), dim=call(I_DIM, DIMS))

def rules(q, ids):
    """No AI: longest alias found in the question, plus keyword cues."""
    s = " " + q.lower() + " "; best = None
    for i in ids:
        for a in METRICS[i]["aliases"] + [METRICS[i]["label"].lower()]:
            if a.lower() in s and (best is None or len(a) > best[0]): best = (len(a), i)
    op = "compare" if re.search(r"\bvs\b|banding|compare|against", s) else "rank" if re.search(r"\btop\b|teratas|terendah|tertinggi|lowest|highest|bottom|\bmana\b|which|rank", s) else "trend" if re.search(r"\btren\b|trend|per bulan|per minggu|by month|by week|pergerakan|\bmove\b", s) else "value"
    dim = "category" if re.search(r"kategori|categor", s) else "state" if re.search(r"negara bagian|states", s) else "none"
    f = lambda c: dict(choice=c, conf=1.0, cost=0, lat=0)
    return dict(metric=f(best[1] if best else NONE), op=f(op), dim=f(dim))

SCHEMA = """Table orders_fact, one row per order:
order_id, day (purchase date, YYYY-MM-DD), status (delivered, shipped, canceled, unavailable, invoiced, processing, created, approved), customer_unique_id, customer_state (two-letter Brazilian state), n_items, price (sum of item prices), freight (sum of item freight), payment_value, pay_credit_card, pay_boleto, pay_voucher, pay_debit_card, max_installments, weight_g, n_sellers, review_score (1-5, null if none), has_comment, review_response_hours, approval_hours, handoff_days, delivery_days (purchase to delivery), estimated_days, early_days (estimate minus actual), is_late (1 if delivered after estimate, null if undelivered), is_first_purchase.
Table items_fact, one row per item line:
order_id, day, status, customer_state, category (English, snake_case, such as health_beauty), product_id, seller_id, seller_state, price, freight, weight_g, photos, volume_cm3."""

def sql_prompt(q, scope, today="2018-08-22", fresh="2018-08-21"):
    sc = f"This user may only see customer_state in ({', '.join(scope)}). Every query must stay inside that. If the question needs other states, refuse." if scope else "This user may see all data."
    return f"""Write one SQLite query that answers the business question. The question may be in Indonesian or English.

{SCHEMA}

Today is {today}. Data is complete through {fresh}; clip open periods to that date. Weeks start on Monday. When a current partial period is compared with the previous period, compare the same number of days.
{sc}
Return the fewest columns needed. For a ranking return label and value in order. For a trend return period and value in time order. For a comparison return both values.

Question: {q}

Reply with JSON only: {{"sql": "<query>", "confidence": <probability from 0 to 1 that it is right>}}. If the data cannot answer it, or it is forecast, cause or what-if, or the user may not see it, reply {{"sql": null, "confidence": <same>}}."""

def llm_sql(key, q, scope):
    r = o.call("/v1/chat/completions", chat_body(key, [{"role": "user", "content": sql_prompt(q, scope)}], 400))
    if "error" in r: return dict(sql=None, conf=0.0, cost=0, lat=0, err=str(r["error"])[:200])
    t = r["resp"]["choices"][0]["message"].get("content"); j = parse(t); u = r["resp"].get("usage", {})
    if j is None:
        m = re.search(r"select .*", t or "", re.I | re.S)
        return dict(sql=m[0].split("```")[0] if m else None, conf=0.5, cost=u.get("cost", 0) or 0, lat=r["latency"], parse_fail=True)
    try: conf = min(max(float(j.get("confidence", 0)), 0), 1)
    except Exception: conf = 0.0
    return dict(sql=j.get("sql"), conf=conf, cost=u.get("cost", 0) or 0, lat=r["latency"], served=r["resp"].get("provider"))
