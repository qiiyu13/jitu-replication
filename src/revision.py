"""Reanalysis for the first-round review. Cached outputs only, no API calls. Writes results/revision.json.
Descriptive: chosen after both studies were seen.
  1. One rule for "met the 5% target" in both studies: met if the 95% upper bound <= 5%, missed if the lower bound > 5%, else inconclusive.
  2. The four MASSIVE expectations rechecked under that rule.
  3. Confidence ranking (AUROC of confidence for right vs wrong answers) and oracle coverage at 5% on test, against the fitted gate.
  4. Trigram similarity of the MASSIVE catalogs, measured as in Table 1.
  5. Olist size contrast at near-equal similarity: distinct-32 (0.449) against distinct-48 (0.454)."""
import collections, json, random, sys
sys.path.insert(0, "src")
import posthoc as H, massive as M, step2_score as S2
from catalog import catalogs, similarity
T5 = 0.05; FORM = H.FORM

def cp(k, n):
    """Exact Clopper-Pearson 95% interval for k wrong of n answers."""
    from scipy.stats import beta
    return (0.0 if k == 0 else beta.ppf(.025, k, n - k + 1), 1.0 if k == n else beta.ppf(.975, k + 1, n - k))

def wide(ci, k, n):
    """Wider of the intent bootstrap and the exact binomial interval: the bootstrap collapses to [0, 0] when no answer is wrong."""
    if not n: return (None, None)
    c = cp(k, n); return (min(ci[0], c[0]), max(ci[1], c[1])) if ci[0] is not None else c

def verdict(ci):
    lo, hi = ci
    if lo is None: return "no answers"
    return "met" if hi <= T5 else "missed" if lo > T5 else "inconclusive"

def boot(X, fn, key="intent", B=2000, seed=11):
    by = collections.defaultdict(list)
    for r in X: by[r[key]].append(r)
    ks = sorted(by); rnd = random.Random(seed)
    v = sorted(x for x in (fn([r for k in rnd.choices(ks, k=len(ks)) for r in by[k]]) for _ in range(B)) if x is not None)
    return (v[int(.025 * len(v))], v[int(.975 * len(v)) - 1]) if v else (None, None)

def cw_at(t):
    def f(X):
        a = [r for r in X if r["cand"] and r["conf"] >= t]; return sum(not r["correct"] for r in a) / len(a) if a else None
    return f

def auroc(X):
    """P(conf of a right answer > conf of a wrong answer) among answers given; ties count half."""
    a = [r for r in X if r["cand"]]; nP = sum(r["correct"] for r in a); nN = len(a) - nP
    if not nP or not nN: return None
    # Mann-Whitney U from midranks, O(n log n)
    a.sort(key=lambda r: r["conf"]); rs = 0.0; i = 0
    while i < len(a):
        j = i
        while j < len(a) and a[j]["conf"] == a[i]["conf"]: j += 1
        rs += (i + j + 1) / 2 * sum(r["correct"] for r in a[i:j]); i = j
    return (rs - nP * (nP + 1) / 2) / (nP * nN)

def oracle_cov(X):
    """Largest coverage any threshold reaches on this very split with confident-wrong <= 5%. An upper bound, not a usable gate."""
    best = 0.0
    for t in sorted({r["conf"] for r in X if r["cand"]}):
        a = [r for r in X if r["cand"] and r["conf"] >= t]
        if sum(not r["correct"] for r in a) / len(a) <= T5: best = max(best, len(a) / len(X))
    return best

def twin_rows(T, key):
    tw = collections.defaultdict(list)
    for r in T: tw[(r["cat"], r[key])].append(r)
    return [r for v in tw.values() if len(v) == 2 and all(x["cand"] for x in v) and v[0]["agree_key"] == v[1]["agree_key"] for r in v]

def main():
    out = dict(rule="met: upper <= 5%; missed: lower > 5%; else inconclusive")
    # 1a. Study 1, frozen gate (CIs already in summary_test.json).
    O = json.load(open("results/summary_test.json"))["overall"]
    out["olist_frozen"] = {}
    for s in FORM:
        g = O[s]["gated"]; ci = wide(O[s]["cw_ci"], g["wrong"], g["answers"]); out["olist_frozen"][s] = dict(cw=g["cw"] if g["answers"] else None, n=g["answers"], ci=ci, verdict=verdict(ci))
    # 1b. Study 1 follow-up gates (step2.json has no CIs).
    G = json.load(open("results/step2.json"))["gate"]; BT = S2.rows(S2.load("b_test")); out["olist_followup"] = {}
    for s in FORM + ["gpt4omini-lp"]:
        T = [dict(r, agree_key=r["form"]) for r in BT if r["system"] == s and r["kind"] != "unauthorized"]; d = {}
        for g in ("first", "stable"):
            t = G[s][g]["tau"]
            if t is None: d[g] = dict(cw=None, ci=(None, None), verdict="no answers"); continue
            ci = wide(boot(T, cw_at(t)), G[s][g]["wrong"], G[s][g]["answers"]); d[g] = dict(n=G[s][g]["answers"], cw=G[s][g]["cw"], cov=G[s][g]["cov"], ci=ci, verdict=verdict(ci))
        ag = {(r["cat"], r["qid"]) for r in twin_rows(T, "intent")}
        A_ = [r for r in T if (r["cat"], r["qid"]) in ag]; ci = wide(boot(T, lambda X: cw_at(0)([r for r in X if (r["cat"], r["qid"]) in ag])), sum(not r["correct"] for r in A_), len(A_))
        d["twin"] = dict(n=len(A_), cw=G[s]["twin"]["cw"], cov=G[s]["twin"]["cov"], ci=ci, verdict=verdict(ci)); out["olist_followup"][s] = d
    # 1c. MASSIVE (CIs already in massive.json).
    MS = json.load(open("results/massive.json"))["sys"]; out["massive"] = {}
    D = json.load(open("data/massive/sample.json")); MT = M.rows("test", D)
    for s in FORM + ["gpt4omini-lp"]:
        g = MS[s]["gate"]; X = [dict(r, agree_key=r["choice"]) for r in MT if r["system"] == s]; d = {}
        t = g["stable"]["tau"]; A_ = [r for r in X if r["cand"] and t is not None and r["conf"] >= t]
        ci = wide(tuple(g["stable"]["cw_ci"]), sum(not r["correct"] for r in A_), len(A_)); d["stable"] = dict(cw=g["stable"]["cw"], cov=g["stable"]["cov"], n=len(A_), ci=ci, verdict=verdict(ci))
        A_ = twin_rows(X, "intent"); ci = wide(tuple(g["twin"]["cw_ci"]), sum(not r["correct"] for r in A_), len(A_)); d["twin"] = dict(cw=g["twin"]["cw"], cov=g["twin"]["cov"], n=len(A_), ci=ci, verdict=verdict(ci))
        out["massive"][s] = d
    # 2. Expectations on MASSIVE.
    E = {}
    E["e1_size"] = {s: dict(ci=MS[s]["size_ci"], held=MS[s]["size_ci"][0] > -.05) for s in ("jev", "clef")}
    e2 = {}
    for s in FORM:
        nm = [r for r in MT if r["system"] == s and r["role"] == "sibling" and not r["answerable"]]
        f = lambda X: sum(r["cand"] for r in X) / len(X); ci = boot(nm, f, seed=12)
        e2[s] = dict(answered=f(nm), ci=ci, verdict="held" if ci[0] > .5 else "failed" if ci[1] < .5 else "inconclusive")
    E["e2_near_miss_answered_more"] = e2
    E["e3_agreement_under_5"] = {s: out["massive"][s]["twin"]["verdict"] for s in FORM}
    E["e4_clef_haiku_meet_with_more_cov_than_jev"] = {s: dict(verdict=out["massive"][s]["stable"]["verdict"], cov=out["massive"][s]["stable"]["cov"]) for s in ("jev", "clef", "haiku55")}
    out["expectations"] = E
    # 3. Confidence ranking quality and oracle coverage, ungated outputs, pooled over catalogs.
    V1 = [json.loads(l) for l in open("results/scored_test.jsonl")]; out["ranking"] = {}
    for s in FORM + ["gpt4omini-lp"]:
        d = {}
        if s in FORM:
            X = H.allowed(V1, s); d["olist"] = dict(auroc=auroc(X), auroc_ci=boot(X, auroc, seed=13), oracle_cov=oracle_cov(X), ungated_acc=O[s]["nogate"]["acc"])
        X = [r for r in MT if r["system"] == s]
        d["massive"] = dict(auroc=auroc(X), auroc_ci=boot(X, auroc, seed=13), oracle_cov=oracle_cov(X), stable_cov=MS[s]["gate"]["stable"]["cov"], ungated_acc=MS[s]["acc"])
        out["ranking"][s] = d
    # 4. MASSIVE catalog similarity, same measure as Table 1.
    import catalog as C
    for c, ids in D["catalogs"].items():
        for i in ids: C.METRICS.setdefault("M:" + i, dict(label=M.label(i), desc=M.DESC[i]))
    out["massive_similarity"] = {c: similarity(["M:" + i for i in ids]) for c, ids in D["catalogs"].items()}
    out["olist_similarity"] = {c: similarity(ids) for c, ids in catalogs().items()}
    # 5. Olist distinct-32 vs distinct-48, frozen run, ungated accuracy and accuracy given a shortlist hit.
    out["size_at_fixed_sim"] = {}
    for s in FORM:
        A = [r for r in V1 if r["system"] == s and r["kind"] == "answerable" and r["cat"] in ("distinct-32", "distinct-48")]
        def diff(X, hit=False):
            m = {}
            for c in ("distinct-32", "distinct-48"):
                Y = [r for r in X if r["cat"] == c and (r["hit"] or not hit)]
                if not Y: return None
                m[c] = sum(r["cand"] and r["correct"] for r in Y) / len(Y)
            return m["distinct-48"] - m["distinct-32"]
        out["size_at_fixed_sim"][s] = dict(acc=diff(A), ci=boot(A, diff, seed=14), acc_given_hit=diff(A, True), ci_given_hit=boot(A, lambda X: diff(X, True), seed=14))
    json.dump(out, open("results/revision.json", "w"), indent=1)
    p = lambda v: " n/a" if v is None else f"{v * 100:5.1f}"; pc = lambda c: f"[{p(c[0])},{p(c[1])}]"
    print("VERDICTS (cw, ci, verdict)")
    for s in FORM + ["gpt4omini-lp"]:
        row = []
        if s in out["olist_frozen"]: x = out["olist_frozen"][s]; row.append(f"olist-frozen {p(x['cw'])}{pc(x['ci'])} {x['verdict']} n={x.get('n')}")
        for g in ("stable", "twin"): x = out["olist_followup"][s][g]; row.append(f"olist-{g} {p(x['cw'])}{pc(x['ci'])} {x['verdict']} n={x.get('n')}")
        for g in ("stable", "twin"): x = out["massive"][s][g]; row.append(f"massive-{g} {p(x['cw'])}{pc(x['ci'])} {x['verdict']} n={x.get('n')}")
        print(f"{s:12s} " + " | ".join(row))
    print("\nEXPECTATIONS"); [print(k, json.dumps(v)) for k, v in E.items()]
    print("\nRANKING (auroc, oracle cov@5%, gate cov, ungated acc)")
    for s, d in out["ranking"].items(): print(f"{s:12s}", " | ".join(f"{k} auroc {v['auroc']:.3f} {pc(v['auroc_ci'])} oracle {p(v['oracle_cov'])} acc {p(v['ungated_acc'])}" + (f" stable {p(v['stable_cov'])}" if 'stable_cov' in v else "") for k, v in d.items()))
    print("\nSIMILARITY massive", {k: round(v, 3) for k, v in out["massive_similarity"].items()}, "olist", {k: round(v, 3) for k, v in out["olist_similarity"].items()})
    print("\nSIZE 32->48 at fixed similarity"); [print(f"{s:12s} acc {p(v['acc'])} {pc(v['ci'])} | given hit {p(v['acc_given_hit'])} {pc(v['ci_given_hit'])}") for s, v in out["size_at_fixed_sim"].items()]

def demo():
    assert wide((0.0, 0.0), 0, 11)[1] > .2 and abs(cp(1, 10)[1] - .445) < .001
    assert verdict((0.0, .049)) == "met" and verdict((.051, .2)) == "missed" and verdict((.03, .08)) == "inconclusive"
    X = [dict(cand=True, conf=c, correct=k) for c, k in [(.9, True), (.8, True), (.7, False), (.6, True)]]
    assert abs(auroc(X) - 2 / 3) < 1e-9 and oracle_cov(X) == .5

if __name__ == "__main__":
    demo(); main()
