"""Compare v1 and v2 option text on the same two catalogs. Fits on calibration; test uses those settings."""
import json, sys
sys.path.insert(0, "src")
import analyze as A
SYS = ["jev", "msd", "clef", "haiku55"]; C2 = ("distinct-16", "lookalike-48"); G = [0, .5, .6, .7, .8, .85, .9, .95, .98, .99, 1.0]
def rows(P, s): return [(p, A.score(p)) for p in P if p["system"] == s and p["cat"] in C2]
def v1(split): return [json.loads(l) for l in open(f"results/preds_{split}.jsonl")]
def v2(split): return json.load(open(f"results/preds_v2_{split}.json"))
def slot(X, t):
    o = []
    for p, r in X:
        y = dict(r)
        if "slots" in p and y["cand"]:
            s = p["slots"]; y["cand"] = s["metric"]["conf"] >= t[0] and s["op"]["conf"] >= t[1] and (s["op"]["choice"] != "rank" or s["dim"]["conf"] >= t[2])
        o.append(y)
    return o
def fit(X):
    R = [r for _, r in X]; one = 2.0
    for t in sorted({r["conf"] for r in R if r["cand"]}):
        m = A.metrics(R, t)
        if m["cw"] is not None and m["cw"] <= .05: one = t; break
    best = None
    for a in G:
        for b in G:
            for c in G:
                m = A.metrics(slot(X, (a, b, c)), 0)
                if m["cw"] is not None and m["cw"] <= .05 and (best is None or m["cov"] > best[0]): best = (m["cov"], a, b, c)
    return one, best[1:] if best else None
def line(lab, m, cost, tag):
    ok = m["acc"] * sum(1 for _ in ()) if False else None
    print(f"{lab:9s} {tag:10s} CW {('-' if m['cw'] is None else f'{m['cw']*100:.1f}'):>5s} acc {m['acc']*100:5.1f} cov {m['cov']*100:5.1f} $/1k {cost:.3f}")
split = sys.argv[1]; out = {}
for s in SYS:
    for ver, load in (("v1", v1), ("v2", v2)):
        Cal = rows(load("cal"), s); one, sl = fit(Cal)
        X = rows(load(split), s); R = [r for _, r in X]
        cost = 1000 * sum(r["cost"] for r in R) / len(R)
        ans = sum(r["kind"] == "answerable" for r in R)
        for tag, m in (("ungated", A.metrics(R, 0)), ("single", A.metrics(R, one)), ("perslot", A.metrics(slot(X, sl), 0) if sl else None)):
            if m is None: print(s, ver, tag, "no setting met 5%"); continue
            line(s + " " + ver, m, cost, tag)
            correct = m["acc"] * ans
            out[f"{s}|{ver}|{tag}"] = dict(cw=m["cw"], acc=m["acc"], cov=m["cov"], cost_1k=cost, leak=m["leak"], unans=m["unans_abstain"], cost_per_1k_correct=(sum(r["cost"] for r in R) / correct * 1000) if correct else None, tau=one if tag == "single" else sl)
json.dump(out, open(f"results/v2_{split}.json", "w"), indent=1)
print("per catalog, ungated accuracy on this split")
pc = {}
for s in SYS:
    for ver, load in (("v1", v1), ("v2", v2)):
        P = load(split)
        for c in C2:
            R = [A.score(p) for p in P if p["system"] == s and p["cat"] == c]
            m = A.metrics(R, 0); pc[f"{s}|{ver}|{c}"] = dict(acc=m["acc"], cw=m["cw"])
        print(s, ver, {c: round(pc[f"{s}|{ver}|{c}"]["acc"] * 100, 1) for c in C2})
json.dump(pc, open(f"results/v2_percat_{split}.json", "w"), indent=1)
