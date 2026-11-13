"""Post-hoc checks on cached outputs after an internal critique. No API calls; frozen thresholds are unchanged.
Everything here was computed after the test split was seen, so it is descriptive, not confirmatory."""
import json, random, sys
sys.path.insert(0, "src")
from catalog import METRICS, catalogs
TARGET = 0.05; NONE = "none_of_these"
FORM = ["jev", "clef", "msd", "haiku55", "gpt4omini", "gemini31fl"]
Q = {q["qid"]: q for q in map(json.loads, open("data/questions.jsonl"))}
CAL = [json.loads(l) for l in open("results/scored_cal.jsonl")]
TEST = [json.loads(l) for l in open("results/scored_test.jsonl")]
PRED = [json.loads(l) for l in open("results/preds_test.jsonl")]
TH = json.load(open("results/thresholds.json"))["th"]
ST = json.load(open("results/stats_test.json"))

def allowed(R, s): return [r for r in R if r["system"] == s and r["kind"] != "unauthorized"]
def answered(X, t): return [r for r in X if r["cand"] and r["conf"] >= t]
def cw(X, t):
    a = answered(X, t); return (sum(not r["correct"] for r in a) / len(a)) if a else None
def cov(X, t): return len(answered(X, t)) / len(X)
def grid(X): return sorted({r["conf"] for r in X if r["cand"]})

def tau_stable(X):
    """Lowest threshold such that it and every higher threshold meet the target on calibration."""
    best = None
    for t in reversed(grid(X)):
        if cw(X, t) <= TARGET: best = t
        else: break
    return best

def tau_ucb(X, B=1000, seed=3):
    """Lowest threshold in the stable region whose one-sided 95% intent-bootstrap upper bound meets the target."""
    by = {}
    for r in X: by.setdefault(r["intent"], []).append(r)
    keys = sorted(by); rnd = random.Random(seed)
    samples = [[r for k in rnd.choices(keys, k=len(keys)) for r in by[k]] for _ in range(B)]
    best = None
    for t in reversed(grid(X)):
        v = sorted(c for c in (cw(s, t) for s in samples) if c is not None)
        if cw(X, t) <= TARGET and v and v[int(.95 * (len(v) - 1))] <= TARGET: best = t
        else: break
    return best

def at(X, t):
    if t is None: return dict(tau=None, cw=None, cov=0.0, answers=0, wrong=0)
    a = answered(X, t)
    return dict(tau=t, cw=cw(X, t), cov=cov(X, t), answers=len(a), wrong=sum(not r["correct"] for r in a))

def holm(ps):
    """Holm step-down adjusted p-values, keyed like the input."""
    order = sorted(ps, key=ps.get); m = len(order); out = {}; run = 0
    for i, k in enumerate(order):
        run = max(run, min(1, (m - i) * ps[k])); out[k] = run
    return out

def main():
    out = {}
    # 1. Why the gated confident-wrong rate is fragile: how many intents carry the answers and the errors.
    out["intents"] = {}
    for s in FORM:
        X = allowed(TEST, s); a = answered(X, TH[s]["tau"]); w = [r for r in a if not r["correct"]]
        A = [r for r in X if r["kind"] == "answerable"]
        out["intents"][s] = dict(answers=len(a), wrong=len(w), answered_intents=len({r["intent"] for r in a}), wrong_intents=len({r["intent"] for r in w}),
                                 cov_answerable=len([r for r in a if r["kind"] == "answerable"]) / len(A))
    out["n_intents"] = dict(cal=len({r["intent"] for r in allowed(CAL, "jev")}), test=len({r["intent"] for r in allowed(TEST, "jev")}))
    # 2. Threshold rule: the frozen rule takes the first crossing, which can be a dip in a non-monotone curve.
    out["tau"] = {}
    for s in FORM:
        C = allowed(CAL, s); T = allowed(TEST, s); f = TH[s]["tau"]
        viol = sum(cw(C, t) > TARGET for t in grid(C) if t > f)
        out["tau"][s] = dict(frozen=at(T, f), higher_cal_thresholds_above_target=viol, stable=at(T, tau_stable(C)), ucb=at(T, tau_ucb(C)))
    # 3. Confidence resolution: a gate cannot work on a score with a handful of values.
    out["conf"] = {}
    for s in FORM:
        c = [round(r["conf"], 3) for r in allowed(TEST, s) if r["cand"]]
        top = max(set(c), key=c.count)
        out["conf"][s] = dict(distinct=len(set(c)), mode=top, mode_share=c.count(top) / len(c))
    # 4. What routers chose when the metric was wrong, per catalog (ungated, answerable).
    out["metric_errors"] = {}
    for p in PRED:
        if p["system"] not in FORM or "slots" not in p or Q[p["qid"]]["kind"] != "answerable": continue
        g = Q[p["qid"]]["gold"]["metric"]; ch = p["slots"]["metric"]["choice"]
        d = out["metric_errors"].setdefault(f"{p['system']}|{p['cat']}", dict(n=0, none=0, partner=0, other=0, no_choice=0))
        d["n"] += 1
        if ch == g: continue
        d["none" if ch == NONE else "no_choice" if ch not in METRICS else "partner" if METRICS[ch]["partner_of"] == g else "other"] += 1
    # 5. Options actually shown to the router, and shortlist recall by language.
    out["options_shown"] = {k: min(len(v), 20) for k, v in catalogs().items()}
    out["recall_lang"] = {}
    for c in catalogs():
        for L in ("id", "en"):
            X = [r for r in TEST if r["system"] == "jev" and r["cat"] == c and r["lang"] == L and r["kind"] == "answerable"]
            out["recall_lang"][f"{c}|{L}"] = sum(r["hit"] for r in X) / len(X)
    # 6. Holm correction over every paired test reported in stats_test.json.
    ps = {k: (v[2] if k.startswith("id_") else v[-1]) for k, v in ST.items() if k.startswith(("rq1_", "rq2_", "id_rq"))}
    out["holm"] = dict(raw=ps, adj=holm(ps), m=len(ps))
    json.dump(out, open("results/posthoc.json", "w"), indent=1)
    f = lambda v: " n/a" if v is None else f"{v * 100:4.1f}"
    print("intents allowed: cal", out["n_intents"]["cal"], "test", out["n_intents"]["test"])
    for s in FORM:
        i, t, c = out["intents"][s], out["tau"][s], out["conf"][s]
        print(f"{s:11s} answers {i['answers']:3d} from {i['answered_intents']:2d} intents, wrong {i['wrong']:2d} from {i['wrong_intents']} | frozen tau {t['frozen']['tau']:.2f} cw {f(t['frozen']['cw'])} cov {f(t['frozen']['cov'])}, cal violations above {t['higher_cal_thresholds_above_target']:2d}"
              f" | stable {t['stable']['tau']} cw {f(t['stable']['cw'])} cov {f(t['stable']['cov'])} | ucb {t['ucb']['tau']} cw {f(t['ucb']['cw'])} cov {f(t['ucb']['cov'])} | conf values {c['distinct']}, mode {c['mode']} at {f(c['mode_share'])}%")
    for c in ("lookalike-16", "lookalike-32", "lookalike-48", "distinct-48"):
        print(c, {s: {k: v for k, v in out["metric_errors"][f"{s}|{c}"].items() if k != "n"} for s in FORM})
    print("options shown", out["options_shown"]); print("recall", {k: round(v, 3) for k, v in out["recall_lang"].items()})
    print("holm m =", out["holm"]["m"], {k: (round(out["holm"]["raw"][k], 4), round(v, 4)) for k, v in out["holm"]["adj"].items()})

def demo():
    assert {k: round(v, 6) for k, v in holm({"a": .01, "b": .04, "c": .03}).items()} == {"a": .03, "c": .06, "b": .06}
    X = [dict(cand=True, conf=c, correct=k, intent=i) for i, (c, k) in enumerate([(.5, False), (.6, True), (.7, False), (.8, True), (.9, True)] + [(.95, True)] * 10)]
    assert tau_stable(X) == .8, tau_stable(X)   # a cut at .7 answers 13 with 1 wrong (7.7%), so the stable region starts at .8

if __name__ == "__main__":
    demo(); main()
