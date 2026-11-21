"""Catalog redraws for reviewer R1-3 (one catalog per cell). Follow-up setup (arm B: no shortlist, qualifier rule), test split.
The 8 gold metrics stay in every catalog, so only these cells have freedom:
  distinct-16, distinct-32  gold + random other base metrics
  lookalike-32              gold + their partners + 8 random partnered bases (of 16) + their partners
lookalike-16, distinct-48 and lookalike-48 are fully determined. Draw 0 is the original catalog.
Usage: redraw.py run | score.  run writes results/s2_redraw.json; score writes results/redraw.json."""
import json, random, sys
sys.path.insert(0, "src")
import step2 as S
from catalog import BASE, PARTNERS, GOLD, catalogs, similarity
SEEDS = range(1, 6); CELLS = ("distinct-16", "distinct-32", "lookalike-32")

def draws():
    base = [b[0] for b in BASE]; pair = {p[0]: p[1] for p in PARTNERS}; rest = [b for b in base if b not in GOLD]
    part = [b for b in base[:24] if b not in GOLD]; orig = catalogs(); D = {}
    for s in [0, *SEEDS]:
        r = random.Random(s)
        for c in CELLS:
            if s == 0: ids = orig[c]
            elif c == "distinct-16": ids = GOLD + r.sample(rest, 8)
            elif c == "distinct-32": ids = GOLD + r.sample(rest, 24)
            else: k = r.sample(part, 8); ids = GOLD + [pair[g] for g in GOLD] + k + [pair[b] for b in k]
            assert len(set(ids)) == int(c.split("-")[1]) and set(GOLD) <= set(ids)
            D[f"{c}@{s}"] = dict(cell=c, seed=s, ids=sorted(ids), sim=similarity(ids))
    return D

def run():
    D = draws(); S.CATS.update({k: v["ids"] for k, v in D.items()}); S.LIMIT = 3.3
    SYS = [*S.R.DECISION, *S.R.LLM, "emb"]
    jobs = [("b", s, c, q) for s in SYS for c in D if not c.startswith("distinct-16@0") for q in S.QS if q["split"] == "test"]
    print(len(jobs), "jobs, spent before", S.o.spent(), flush=True)
    with S.TP(12) as ex: P = list(ex.map(S.form_job, jobs))
    errs = sum(1 for p in P for v in (p.get("slots") or {}).values() if v.get("err"))
    json.dump(dict(draws=D, runs=P), open("results/s2_redraw.json", "w")); print("done, errors", errs, "spent", S.o.spent())

def score():
    import step2_score as T
    X = json.load(open("results/s2_redraw.json")); D = X["draws"]
    errs = {}
    for p in X["runs"]:
        for v in (p.get("slots") or {}).values():
            if v.get("err"): errs[(p["cat"], p["system"])] = errs.get((p["cat"], p["system"]), 0) + 1
    B = T.rows(T.load("b_test"))
    json.dump(X["runs"], open("results/s2_redraw_runs.json", "w"))
    R = T.rows(T.load("redraw_runs")) + [dict(r, cat="distinct-16@0") for r in B if r["cat"] == "distinct-16"]
    fixed = {c: [r for r in B if r["cat"] == c] for c in ("lookalike-16", "distinct-48", "lookalike-48")}
    out = dict(errors={f"{c}|{s}": n for (c, s), n in errs.items()}, draws={k: dict(seed=v["seed"], cell=v["cell"], sim=v["sim"]) for k, v in D.items()}, sys={})
    for s in T.SYS:
        Y = [r for r in R if r["system"] == s]; d = dict(acc={}, cwu={}, size={}, look={})
        for k in D:
            Z = [r for r in Y if r["cat"] == k]; d["acc"][k] = T.acc(Z); d["cwu"][k] = T.cwu(Z)
        F = {c: T.acc([r for r in v if r["system"] == s]) for c, v in fixed.items()}
        for sd in [0, *SEEDS]:
            d16 = d["acc"][f"distinct-16@{sd}"]
            d["size"][sd] = (F["distinct-48"] + F["lookalike-48"] - d16 - F["lookalike-16"]) / 2
            d["look"][sd] = (F["lookalike-16"] + F["lookalike-48"] - d16 - F["distinct-48"]) / 2
            d["look32"] = d.get("look32", {}); d["look32"][sd] = d["acc"][f"lookalike-32@{sd}"] - d["acc"][f"distinct-32@{sd}"]
        d["range"] = {c: (min(d["acc"][f"{c}@{x}"] for x in [0, *SEEDS]), max(d["acc"][f"{c}@{x}"] for x in [0, *SEEDS])) for c in CELLS}
        for e in ("size", "look", "look32"): d["range_" + e] = (min(d[e].values()), max(d[e].values()))
        out["sys"][s] = d
    out["sim_range"] = {c: (min(v["sim"] for v in D.values() if v["cell"] == c), max(v["sim"] for v in D.values() if v["cell"] == c)) for c in CELLS}
    json.dump(out, open("results/redraw.json", "w"), indent=1)
    p = lambda v: f"{v * 100:5.1f}"
    print("errors", out["errors"] or "none"); print("similarity", {c: tuple(round(x, 3) for x in v) for c, v in out["sim_range"].items()})
    for s, d in out["sys"].items():
        print(f"{s:13s} " + " ".join(f"{c} {p(d['range'][c][0])}-{p(d['range'][c][1])}" for c in CELLS) +
              " | " + " ".join(f"{e} {p(d['range_' + e][0])}..{p(d['range_' + e][1])} (orig {p(d[e][0])})" for e in ("size", "look", "look32")))

if __name__ == "__main__":
    {"run": run, "score": score}[sys.argv[1]]()
