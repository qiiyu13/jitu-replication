"""Score the follow-up runs from step2.py. Thresholds are fitted on calibration and applied to test. No API calls."""
import json, math, random, sys
sys.path.insert(0, "src")
import analyze as A, posthoc as H
from catalog import METRICS
NONE = "none_of_these"; SYS = ["jev", "clef", "msd", "haiku55", "gpt4omini", "gpt4omini-lp", "gemini31fl", "emb"]
C4 = ["distinct-16", "lookalike-16", "distinct-48", "lookalike-48"]
def load(ph):
    P = json.load(open(f"results/s2_{ph}.json")); out = []
    for p in P:
        out.append(p)
        if p["system"] == "gpt4omini" and "slots" in p:   # same answers, gated on token probability instead of self-report
            out.append(dict(p, system="gpt4omini-lp", slots={k: dict(v, conf=v.get("conf_lp", 0.0)) for k, v in p["slots"].items()}))
        elif p["system"] == "gpt4omini": out.append(dict(p, system="gpt4omini-lp"))
    return out
def rows(P): return [dict(A.score(p), choice=(p.get("slots") or {}).get("metric", {}).get("choice"), form=tuple((p.get("slots") or {}).get(k, {}).get("choice") for k in ("metric", "op", "dim"))) for p in P]
def acc(R):
    X = [r for r in R if r["kind"] == "answerable"]; return sum(r["cand"] and r["correct"] for r in X) / len(X)
def cwu(R):
    a = [r for r in R if r["cand"] and r["kind"] != "unauthorized"]; return sum(not r["correct"] for r in a) / len(a) if a else 0
def mcnemar(a, b):
    n01 = sum(x and not y for x, y in zip(a, b)); n10 = sum(y and not x for x, y in zip(a, b)); n = n01 + n10
    return min(1, 2 * sum(math.comb(n, i) for i in range(min(n01, n10) + 1)) / 2 ** n) if n else 1
def effects(R, fn):
    m = {c: fn([r for r in R if r["cat"] == c]) for c in C4}
    return (m["distinct-48"] + m["lookalike-48"] - m["distinct-16"] - m["lookalike-16"]) / 2, (m["lookalike-16"] + m["lookalike-48"] - m["distinct-16"] - m["distinct-48"]) / 2
def boot(R, fn, B=2000, seed=5):
    by = {}
    for r in R: by.setdefault(r["intent"], []).append(r)
    ks = sorted(by); rnd = random.Random(seed); S = [effects([r for k in rnd.choices(ks, k=len(ks)) for r in by[k]], fn) for _ in range(B)]
    return [(sorted(x[i] for x in S)[int(.025 * B)], sorted(x[i] for x in S)[int(.975 * B)]) for i in (0, 1)]
def breakdown(R):
    d = dict(none=0, partner=0, other=0)
    for r in R:
        g = A.Q[r["qid"]]["gold"]
        if r["kind"] != "answerable" or r.get("denied") or r["choice"] == g["metric"]: continue
        d["none" if r["choice"] == NONE else "partner" if r["choice"] in METRICS and METRICS[r["choice"]]["partner_of"] == g["metric"] else "other"] += 1
    return d

def main():
    out = {}; BT = rows(load("b_test")); BC = rows(load("b_cal")); AT = rows(load("a_test")); V1 = [json.loads(l) for l in open("results/scored_test.jsonl")]
    sysb = lambda R, s: [r for r in R if r["system"] == s]
    # 1. RQ3 without a shortlist: the router sees 16 or 48 options.
    out["rq3"] = {}
    print("RQ3, arm B, ungated accuracy on test, routers see the full catalog")
    for s in SYS:
        if s == "gpt4omini-lp": continue
        R = sysb(BT, s); pe = {k: effects(R, fn) for k, fn in (("acc", acc), ("cw", cwu))}; ci = {k: boot(R, fn) for k, fn in (("acc", acc), ("cw", cwu))}
        cell = {c: acc([r for r in R if r["cat"] == c]) for c in C4}
        a48 = {c: acc([r for r in sysb(AT, s) if r["cat"] == c]) for c in C4[2:]}
        v48 = {c: acc([r for r in V1 if r["system"] == s and r["cat"] == c]) for c in C4[2:]} if s != "emb" else None
        out["rq3"][s] = dict(cell=cell, size=dict(acc=pe["acc"][0], acc_ci=ci["acc"][0], cw=pe["cw"][0], cw_ci=ci["cw"][0]), sim=dict(acc=pe["acc"][1], acc_ci=ci["acc"][1], cw=pe["cw"][1], cw_ci=ci["cw"][1]),
                             armA_48=a48, frozen_48=v48, cw_ungated=cwu(R), acc_ungated=acc(R),
                             errors_b=breakdown([r for r in R if r["cat"] == "lookalike-48"]), errors_a=breakdown([r for r in sysb(AT, s) if r["cat"] == "lookalike-48"]),
                             cost_1k=1000 * sum(r["cost"] for r in R) / len(R))
        f = lambda v: f"{v * 100:5.1f}"
        print(f"{s:11s} cells {' '.join(f(cell[c]) for c in C4)} | size {pe['acc'][0] * 100:+5.1f} [{ci['acc'][0][0] * 100:+.1f},{ci['acc'][0][1] * 100:+.1f}] sim {pe['acc'][1] * 100:+5.1f} [{ci['acc'][1][0] * 100:+.1f},{ci['acc'][1][1] * 100:+.1f}] | arm A d48 {f(a48['distinct-48'])} l48 {f(a48['lookalike-48'])} | errs A {out['rq3'][s]['errors_a']} B {out['rq3'][s]['errors_b']}")
    # 2. Gate on arm B: frozen rule, stable rule, and agreement between language twins.
    out["gate"] = {}
    print("\nGate, arm B, pooled over the four catalogs")
    for s in SYS:
        C = [r for r in sysb(BC, s) if r["kind"] != "unauthorized"]; T = [r for r in sysb(BT, s) if r["kind"] != "unauthorized"]
        first = next((t for t in H.grid(C) if H.cw(C, t) <= H.TARGET), None); stab = H.tau_stable(C)
        tw = {}
        for r in T: tw.setdefault((r["cat"], r["intent"]), []).append(r)
        agree = [r for v in tw.values() if len(v) == 2 and all(x["cand"] for x in v) and v[0]["form"] == v[1]["form"] for r in v]
        def info(t):
            d = H.at(T, t); a = H.answered(T, t) if t is not None else []
            d.update(wrong_intents=len({r["intent"] for r in a if not r["correct"]}), answered_intents=len({r["intent"] for r in a})); return d
        out["gate"][s] = dict(first=info(first), stable=info(stab), twin=dict(cw=sum(not r["correct"] for r in agree) / len(agree) if agree else None, cov=len(agree) / len(T), answers=len(agree)),
                              conf_values=len({round(r["conf"], 3) for r in T if r["cand"]}))
        g = out["gate"][s]; f = lambda v: " n/a" if v is None else f"{v * 100:4.1f}"
        print(f"{s:12s} first-crossing cw {f(g['first']['cw'])} cov {f(g['first']['cov'])} wrong intents {g['first']['wrong_intents']} | stable cw {f(g['stable']['cw'])} cov {f(g['stable']['cov'])} wrong intents {g['stable']['wrong_intents']} of {g['stable']['answered_intents']} | twin cw {f(g['twin']['cw'])} cov {f(g['twin']['cov'])} | conf values {g['conf_values']}")
    # 3. Free SQL with metric definitions against schema-only SQL and the form on distinct-16.
    out["sql"] = {}; S = rows(json.load(open("results/s2_sql.json")))
    print("\nFree SQL with definitions, test split, ungated")
    for k in ("haiku55", "gpt4omini", "gemini31fl"):
        ix = lambda R, s, c: {r["qid"]: r for r in R if r["system"] == s and r["cat"] == c and A.Q[r["qid"]]["split"] == "test"}
        D = ix(S, "sqldef-" + k, "-"); O = ix(V1, "sql-" + k, "-"); F = ix(BT, k, "distinct-16"); qs = sorted(q for q in D if D[q]["kind"] != "unauthorized")
        w = lambda X: [bool(X[q]["cand"] and not X[q]["correct"]) for q in qs]
        ans = [q for q in qs if D[q]["kind"] == "answerable"]; a_ = lambda X: sum(X[q]["cand"] and X[q]["correct"] for q in ans) / len(ans)
        U = [r for r in S if r["system"] == "sqldef-" + k and r["kind"] == "unauthorized" and A.Q[r["qid"]]["split"] == "test"]
        out["sql"][k] = dict(n=len(qs), wrong_def=sum(w(D)), wrong_schema=sum(w(O)), wrong_form=sum(w(F)), acc_def=a_(D), acc_schema=a_(O), acc_form=a_(F), cw_def=cwu(list(D.values())), cw_schema=cwu(list(O.values())), cw_form=cwu(list(F.values())),
                             p_def_vs_schema=mcnemar(w(D), w(O)), p_def_vs_form=mcnemar(w(D), w(F)), leaks=sum(r["leak"] for r in U), unauthorized=len(U), cost_1k=1000 * sum(r["cost"] for r in D.values()) / len(D))
        x = out["sql"][k]; print(f"{k:11s} wrong of {x['n']}: defs {x['wrong_def']} schema {x['wrong_schema']} form {x['wrong_form']} | acc defs {x['acc_def'] * 100:.1f} schema {x['acc_schema'] * 100:.1f} form {x['acc_form'] * 100:.1f} | p defs-schema {x['p_def_vs_schema']:.4f} defs-form {x['p_def_vs_form']:.4f} | leaks {x['leaks']}/{x['unauthorized']}")
    # 4. Qualifier questions: pick the look-alike when listed, abstain when it is not.
    out["partner"] = {}; PT = json.load(open("results/s2_partner.json"))
    print("\nQualifier questions, 48 per catalog")
    for s in SYS:
        if s == "gpt4omini-lp": continue
        L = [p for p in PT if p["system"] == s and p["cat"] == "lookalike-48"]; D = [p for p in PT if p["system"] == s and p["cat"] == "distinct-48"]
        out["partner"][s] = dict(n=len(L), listed_correct=sum(p["choice"] == p["partner"] for p in L), listed_base=sum(p["choice"] == p["base"] for p in L), listed_none=sum(p["choice"] == NONE for p in L),
                                 absent_abstain=sum(p["choice"] == NONE for p in D), absent_base=sum(p["choice"] == p["base"] for p in D),
                                 absent_wrong=sum(p["choice"] != NONE for p in D), **{f"absent_pass_{k}": sum(p["choice"] != NONE and p["conf"] >= out["gate"][s][k]["tau"] for p in D) for k in ("first", "stable") if out["gate"][s][k]["tau"] is not None})
        x = out["partner"][s]; print(f"{s:11s} listed: partner {x['listed_correct']} base {x['listed_base']} none {x['listed_none']} | absent: abstain {x['absent_abstain']} base {x['absent_base']} other {x['n'] - x['absent_abstain'] - x['absent_base']}")
    json.dump(out, open("results/step2.json", "w"), indent=1)

if __name__ == "__main__":
    main()
