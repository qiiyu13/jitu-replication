"""Collect raw router outputs. Usage: run.py <cal|test> [limit]. Calibration and scoring live in analyze.py."""
import json, sys, time
sys.path.insert(0, "src")
from concurrent.futures import ThreadPoolExecutor as TP
import engine as e, routers as R, orclient as o
from catalog import catalogs
split = sys.argv[1]; limit = int(sys.argv[2]) if len(sys.argv) > 2 else None
Q = [q for q in map(json.loads, open("data/questions.jsonl")) if q["split"] == split][:limit]
CATS = catalogs()
def gate(q):
    return any(k == "state" and q["scope"] and v not in q["scope"] for k, v in e.entities(q["q"]))
def job(a):
    sysname, cat, q = a
    ids = CATS[cat]; sl = R.shortlist(q["q"], ids)
    rec = dict(system=sysname, cat=cat, qid=q["qid"], shortlist_hit=bool(q["gold"]) and q["gold"]["metric"] in sl)
    if gate(q):   # denied before any text leaves the server
        rec["denied"] = True; return rec
    rec["slots"] = R.rules(q["q"], ids) if sysname == "rules" else R.route(sysname, q["q"], sl)
    return rec
def sql_job(a):
    k, q = a
    return dict(system="sql-" + k, cat="-", qid=q["qid"], sql=R.llm_sql(k, q["q"], q["scope"]))
t = time.time(); out = open(f"results/preds_{split}.jsonl", "w")
jobs = [(s, c, q) for s in ["rules", *R.DECISION, *R.LLM] for c in CATS for q in Q]
print(len(jobs), "form jobs", flush=True)
errs = 0
with TP(12) as ex:
    for i, r in enumerate(ex.map(job, jobs)):
        for s in (r.get("slots") or {}).values():
            if s.get("err") or s.get("choice") is None: errs += 1; (errs < 6) and print("ERR", r["system"], s, flush=True)
        out.write(json.dumps(r) + "\n")
        if i % 1000 == 0: print(i, round(time.time() - t), round(o.spent(), 4), flush=True)
with TP(6) as ex:
    for r in ex.map(sql_job, [(k, q) for k in R.LLM for q in Q]):
        if r["sql"].get("err"): errs += 1; (errs < 12) and print("ERR", r["system"], r["sql"]["err"], flush=True)
        out.write(json.dumps(r) + "\n")
out.close(); print("done errs", errs, "spent", o.spent(), round(time.time() - t))
