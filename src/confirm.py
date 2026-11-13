"""Confirmation on new composed questions. Settings below were written down before any of these questions ran."""
import json, os, sys
os.environ["QFILE"] = "data/questions_confirm.jsonl"
sys.path.insert(0, "src")
from concurrent.futures import ThreadPoolExecutor as TP
import analyze as A, extensions as X, routers as R, engine as e, orclient as o
from catalog import catalogs
E = json.load(open("results/extensions.json"))["slotgate"]
TH = json.load(open("results/thresholds.json"))["th"]
SYSTEMS = ["jev", "clef", "haiku55"]; CATS = catalogs()
new = [q for q in A.Q.values() if q["q"] not in {json.loads(l)["q"] for l in open("data/questions.jsonl")}]
print(len(new), "questions")
def job(a):
    s, c, q = a; ids = CATS[c]; sl = R.shortlist(q["q"], ids)
    r = dict(system=s, cat=c, qid=q["qid"], shortlist_hit=bool(q["gold"]) and q["gold"]["metric"] in sl)
    if any(k == "state" and q["scope"] and v not in q["scope"] for k, v in e.entities(q["q"])): r["denied"] = True; return r
    r["slots"] = R.route(s, q["q"], sl); return r
with TP(12) as ex: P = list(ex.map(job, [(s, c, q) for s in SYSTEMS for c in CATS for q in new]))
json.dump(P, open("results/preds_confirm.json", "w"))
out = {}
fmt = lambda v: "n/a" if v is None else f"{v * 100:.1f}"
for s in SYSTEMS:
    Y = [(p, A.score(p)) for p in P if p["system"] == s]; base = [r for _, r in Y]
    tau = TH[s]["tau"]; sg = E[s]["taus"]; lim = dict(metric=sg[0], op=sg[1], dim=sg[2])
    def slot_rows():
        o_ = []
        for p, r in Y:
            y = dict(r)
            if "slots" in p and y["cand"]:
                x = p["slots"]; y["cand"] = x["metric"]["conf"] >= lim["metric"] and x["op"]["conf"] >= lim["op"] and (x["op"]["choice"] != "rank" or x["dim"]["conf"] >= lim["dim"])
            o_.append(y)
        return o_
    rows = {"single": (base, tau), "ungated": (base, 0), "slot": (slot_rows(), 0)}
    if s in ("jev", "clef"):
        rows["clarify"] = ([X.clarify(p, r, tau) for p, r in Y], 0)
        rows["slot+clarify"] = ([X.clarify(p, r, lim) for p, r in Y], 0)
        rows["slot+clarify err10"] = ([X.clarify(p, r, lim, .1) for p, r in Y], 0)
    out[s] = {}
    for k, (v, t) in rows.items():
        m = A.metrics(v, t); ci = A.boot(v, t); al = [r for r in v if r["kind"] != "unauthorized"]
        asked = sum(r.get("asked", 0) > 0 for r in al) / len(al)
        out[s][k] = dict(cw=m["cw"], acc=m["acc"], cov=m["cov"], leak=m["leak"], unans=m["unans_abstain"], cw_ci=ci, asked=asked)
        print(f"{s:8s} {k:20s} CW {fmt(m['cw'])} [{fmt(ci[0])}, {fmt(ci[1])}] acc {fmt(m['acc'])} cov {fmt(m['cov'])} unans {fmt(m['unans_abstain'])} leak {fmt(m['leak'])} asked {fmt(asked)}")
json.dump(out, open("results/confirm.json", "w"), indent=1, default=str)
print("spent", o.spent())
