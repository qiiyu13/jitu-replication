"""Improved option text, applied equally to all routers. Usage: v2.py cal | test.
Two catalogs only, to fit the API budget. routers.py stays frozen."""
import json, sys
sys.path.insert(0, "src")
split = sys.argv[1]
from concurrent.futures import ThreadPoolExecutor as TP
import analyze as A, engine as e, routers as R, orclient as o
from catalog import catalogs, METRICS
NONE = "none_of_these"; CATS = {k: v for k, v in catalogs().items() if k in ("distinct-16", "lookalike-48")}
SYS = ["jev", "msd", "clef", "haiku55"]; LIMIT = 1.88
I_M = "Which catalog metric does this business question ask for? The question may be in Indonesian or English. If it states no qualifier such as delivered, on-time or with freight, pick the metric without that qualifier. Pick none_of_these only when no listed metric measures the thing asked about."
I_O = "What kind of data operation does this business question ask for? The question may be in Indonesian or English. A total over a span, such as since May or the last 30 days, is value unless a time breakdown is requested."
I_D = R.I_DIM
OPS = {"value": "One number, or one total over a period such as since May or the last 30 days",
       "compare": "Two values side by side, for two periods or two entities: vs, against, compared with, stack up, dibanding, bandingkan",
       "rank": "Order entities and return the highest or lowest: top, bottom, which states, teratas, terendah, paling tinggi",
       "trend": "A series over time, only when a trend or a time breakdown is requested: trend, by month, by week, tren, per bulan, per minggu, pergerakan",
       NONE: R.OPS[NONE]}
def crit(ids):
    c = {i: f"{METRICS[i]['label']}: {METRICS[i]['desc']} (Indonesian: {'; '.join(METRICS[i]['aliases'][2:4])})" for i in ids}
    c[NONE] = R.crit_metric([])[NONE]; return c
def call(s, q, ins, c):
    return R.decide(R.DECISION[s], q, ins, c) if s in R.DECISION else R.llm(s, q, ins, c)
def job(a):
    s, c, q = a; sl = R.shortlist(q["q"], CATS[c]); r = dict(system=s, cat=c, qid=q["qid"], shortlist_hit=bool(q["gold"]) and q["gold"]["metric"] in sl)
    if any(k == "state" and q["scope"] and v not in q["scope"] for k, v in e.entities(q["q"])): r["denied"] = True; return r
    if o.spent() > LIMIT: raise SystemExit("budget guard")
    r["slots"] = dict(metric=call(s, q["q"], I_M, crit(sl)), op=call(s, q["q"], I_O, OPS), dim=call(s, q["q"], I_D, R.DIMS)); return r
Q = [q for q in A.Q.values() if q["split"] == split]
with TP(10) as ex: P = list(ex.map(job, [(s, c, q) for s in SYS for c in CATS for q in Q]))
json.dump(P, open(f"results/preds_v2_{split}.json", "w"))
print("spent", o.spent())
