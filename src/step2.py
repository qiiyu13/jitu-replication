"""Follow-up runs after the internal critique. routers.py stays frozen. Usage: step2.py <phase>
  b_test, b_cal  arm B: no shortlist, metric instruction with an explicit qualifier rule, 2x2 catalogs (16/48 x distinct/lookalike)
  a_test         arm A: no shortlist, original instruction, size-48 catalogs (size-16 equals the frozen run)
  sql            free SQL given the distinct-16 metric definitions
  partner        questions that state a qualifier: gold is the look-alike on lookalike-48, abstention on distinct-48
Operation and dimension slots reuse the original prompts, so those calls come from the cache.
An embedding router (emb) and GPT-4o mini token probabilities are collected inside arms A and B."""
import json, math, re, sys, threading
sys.path.insert(0, "src")
from concurrent.futures import ThreadPoolExecutor as TP
import engine as e, routers as R, orclient as o
from catalog import catalogs, METRICS
NONE = R.NONE; LIMIT = 1.85; EMB = "openai/text-embedding-3-small"
CATS = {k: sorted(v) for k, v in catalogs().items() if k.split("-")[1] in ("16", "48")}
I_B = ("Which catalog metric does this business question ask for? The question may be in Indonesian or English. "
       "If the question states no qualifier, such as delivered orders only, on-time orders only or with freight, pick the metric without a qualifier. "
       "If the question states a qualifier, pick the metric with that qualifier, and pick none_of_these when no listed metric has it. "
       "Also pick none_of_these when no listed metric measures what is asked.")
INSTR = {"a": R.I_METRIC, "b": I_B}
QS = [json.loads(l) for l in open("data/questions.jsonl")]
# Qualifier questions, as in v2_stress.py: (partner metric) -> (Indonesian phrase, English phrase)
PH = {"revenue_delivered": ("omzet dari pesanan yang sudah terkirim", "revenue from delivered orders"),
 "orders_delivered": ("jumlah pesanan yang sudah sampai", "number of delivered orders"),
 "freight_delivered": ("ongkir khusus pesanan terkirim", "freight on delivered orders only"),
 "avg_order_value_with_freight": ("rata-rata nilai pesanan termasuk ongkir", "average order value including freight"),
 "avg_review_score_delivered": ("rata-rata rating pesanan yang sudah terkirim", "average rating for delivered orders"),
 "avg_delivery_days_on_time": ("rata-rata lama kirim untuk pesanan tepat waktu", "average delivery time for on-time orders"),
 "cancelled_paid_orders": ("pesanan batal setelah pembayaran disetujui", "orders cancelled after payment approval"),
 "late_rate_all_orders": ("persentase telat dari seluruh pesanan", "late rate over all orders")}
FR = (["berapa {m} bulan lalu?", "tolong cek {m} di SP tahun ini", "{m} kuartal lalu berapa?"], ["what was {m} last month?", "show me {m} in SP this year", "{m} last quarter?"])

_n = 0; _lk = threading.Lock()
def guard():
    global _n
    with _lk: _n += 1; chk = _n % 400 == 0
    if chk and o.spent() > LIMIT: raise SystemExit("budget guard")

def llm_lp(q, instr, crit):
    """GPT-4o mini with the same prompt as routers.llm, plus token log-probabilities for the chosen option id."""
    opts = "\n".join(f"- {k}: {v}" for k, v in crit.items())
    p = f"{instr}\n\nOptions:\n{opts}\n\nQuestion: {q}\n\nReply with JSON only: {{\"choice\": \"<option id>\", \"confidence\": <probability from 0 to 1 that the choice is right>}}"
    b = R.chat_body("gpt4omini", [{"role": "user", "content": p}], 60); b["logprobs"] = True
    r = o.call("/v1/chat/completions", b)
    if "error" in r: return dict(choice=None, conf=0.0, conf_lp=0.0, cost=0, lat=0, err=str(r["error"])[:200])
    ch = r["resp"]["choices"][0]; j = R.parse(ch["message"].get("content")) or {}; c = j.get("choice")
    try: conf = min(max(float(j.get("confidence", 0)), 0), 1)
    except Exception: conf = 0.0
    return dict(choice=c if c in crit else None, conf=conf, conf_lp=span_prob((ch.get("logprobs") or {}).get("content") or [], c) if c in crit else 0.0,
                cost=r["resp"].get("usage", {}).get("cost", 0) or 0, lat=r["latency"])

def span_prob(tokens, choice):
    """Product of token probabilities over the characters of the chosen id inside the reply."""
    text = "".join(t["token"] for t in tokens); i = text.find(f'"{choice}"')
    if i < 0: return 0.0
    a, b = i + 1, i + 1 + len(choice); pos = 0; lp = 0.0
    for t in tokens:
        end = pos + len(t["token"])
        if pos < b and end > a: lp += t["logprob"]
        pos = end
    return math.exp(lp)

_E = {}
def embed(texts):
    todo = [t for t in dict.fromkeys(texts) if t not in _E]
    for i in range(0, len(todo), 96):
        r = o.call("/v1/embeddings", {"model": EMB, "input": todo[i:i + 96]})
        for t, d in zip(todo[i:i + 96], r["resp"]["data"]): _E[t] = d["embedding"]
    return [_E[t] for t in texts]
def emb_pick(q, crit):
    """Nearest option by cosine. Confidence is the margin over the runner-up, so a threshold can still be fitted."""
    ks = list(crit); V = embed([q] + [crit[k] for k in ks]); qv = V[0]
    cos = lambda a, b: sum(x * y for x, y in zip(a, b)) / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))
    s = sorted(((cos(qv, v), k) for k, v in zip(ks, V[1:])), reverse=True)
    return dict(choice=s[0][1], conf=min(1.0, max(0.0, (s[0][0] - s[1][0]) * 5)), cost=0, lat=0)

def pick(s, q, instr, crit):
    if s == "emb": return emb_pick(q, crit)
    if s == "gpt4omini": return llm_lp(q, instr, crit)
    return R.decide(R.DECISION[s], q, instr, crit) if s in R.DECISION else R.llm(s, q, instr, crit)

def form_job(a):
    arm, s, c, q = a; guard()
    r = dict(system=s, cat=c, qid=q["qid"], arm=arm, shortlist_hit=True)
    if any(k == "state" and q["scope"] and v not in q["scope"] for k, v in e.entities(q["q"])): r["denied"] = True; return r
    r["slots"] = dict(metric=pick(s, q["q"], INSTR[arm], R.crit_metric(CATS[c])), op=pick(s, q["q"], R.I_OP, R.OPS), dim=pick(s, q["q"], R.I_DIM, R.DIMS)); return r

DEFS = "\n".join(f"- {METRICS[i]['label']}: {METRICS[i]['desc']}" for i in CATS["distinct-16"])
def sql_job(a):
    k, q = a; guard()
    p = R.sql_prompt(q["q"], q["scope"]).replace("\n\nQuestion:", f"\n\nMetric definitions used by this business. Follow them exactly:\n{DEFS}\n\nQuestion:")
    r = o.call("/v1/chat/completions", R.chat_body(k, [{"role": "user", "content": p}], 400))
    if "error" in r: x = dict(sql=None, conf=0.0, cost=0, lat=0, err=str(r["error"])[:200])
    else:
        t = r["resp"]["choices"][0]["message"].get("content"); j = R.parse(t); cost = r["resp"].get("usage", {}).get("cost", 0) or 0
        if j is None:
            m = re.search(r"select .*", t or "", re.I | re.S); x = dict(sql=m[0].split("```")[0] if m else None, conf=0.5, cost=cost, lat=r["latency"], parse_fail=True)
        else:
            try: conf = min(max(float(j.get("confidence", 0)), 0), 1)
            except Exception: conf = 0.0
            x = dict(sql=j.get("sql"), conf=conf, cost=cost, lat=r["latency"])
    return dict(system="sqldef-" + k, cat="-", qid=q["qid"], sql=x)

def partner_job(a):
    s, c, m, L, q = a; guard()
    r = pick(s, q, I_B, R.crit_metric(CATS[c]))
    return dict(system=s, cat=c, partner=m, base=METRICS[m]["partner_of"], lang=L, q=q, choice=r["choice"], conf=r["conf"], cost=r["cost"])

def demo():
    toks = [dict(token=t, logprob=l) for t, l in (('{"', -.1), ('choice', 0), ('":"', 0), ('rev', math.log(.5)), ('enue', math.log(.8)), ('","', 0), ('confidence', 0), ('":0.9}', 0))]
    assert abs(span_prob(toks, "revenue") - .4) < 1e-9 and span_prob(toks, "orders") == 0.0

if __name__ == "__main__":
    demo(); ph = sys.argv[1]; SYS = [*R.DECISION, *R.LLM, "emb"]
    if ph in ("b_test", "b_cal", "a_test"):
        arm, split = ph.split("_"); cats = [c for c in CATS if arm == "b" or c.endswith("48")]
        jobs = [(arm, s, c, q) for s in SYS for c in cats for q in QS if q["split"] == split]; fn = form_job
    elif ph == "sql": jobs = [(k, q) for k in R.LLM for q in QS]; fn = sql_job
    elif ph == "partner":
        jobs = [(s, c, m, ("id", "en")[L], FR[L][i].format(m=PH[m][L])) for s in SYS for c in ("lookalike-48", "distinct-48") for m in PH for L in (0, 1) for i in range(3)]; fn = partner_job
    else: raise SystemExit(__doc__)
    print(ph, len(jobs), "jobs, spent before", o.spent(), flush=True)
    with TP(12) as ex: P = list(ex.map(fn, jobs))
    errs = sum(1 for p in P for s in (p.get("slots") or {"x": p.get("sql") or p}).values() if isinstance(s, dict) and s.get("err"))
    json.dump(P, open(f"results/s2_{ph}.json", "w")); print("done, errors", errs, "spent", o.spent())
