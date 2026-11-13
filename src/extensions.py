"""Three post-hoc extensions on cached router outputs. No API calls; frozen thresholds are unchanged.
1 clarify: simulated user answers chips. 2 tradeoff: risk-coverage by threshold. 3 slotgate: one threshold per slot."""
import hashlib, json, sys
sys.path.insert(0, "src")
import analyze as A
from analyze import Q, NONE, metrics, score
DEC = ["jev", "clef", "msd"]; LLM = ["haiku55", "gpt4omini", "gemini31fl"]
FLOOR, CHIPS, ROUNDS = 0.10, 3, 2   # fixed in SPEC 2.2 and 2.3 before this analysis
TH = json.load(open("results/thresholds.json"))["th"]
def load(split):
    P = [json.loads(l) for l in open(f"results/preds_{split}.jsonl")]
    return [(p, score(p)) for p in P]
def chips(slot, drop=(NONE,)):
    pr = slot.get("probs") or {}
    c = sorted(((v, k) for k, v in pr.items() if k not in drop and v >= FLOOR), reverse=True)
    return [k for _, k in c[:CHIPS]]
def flip(*k, rate):
    return rate > 0 and int(hashlib.sha256(repr(k).encode()).hexdigest(), 16) % 1000 < rate * 1000
def clarify(p, r, tau, err=0.0):
    """Returns outcome dict. Simulated user picks the gold chip, else None of these; err makes them pick wrongly."""
    q = Q[p["qid"]]; base = dict(r)
    if p.get("denied"): return dict(base, asked=0, resolved=False)
    s = json.loads(json.dumps(p["slots"])); gold = q["gold"] if q["kind"] == "answerable" else None
    asked = 0; hit = None
    limit = tau if isinstance(tau, dict) else dict(metric=tau, op=tau, dim=tau)
    def low(k): return s[k]["choice"] in (None, NONE) or s[k]["conf"] < limit[k]
    order = sorted(["metric", "op"], key=lambda k: s[k]["conf"])
    for k in order + ["dim"]:
        if k == "dim" and s["op"]["choice"] != "rank": continue
        if not low(k): continue
        ch = chips(s[k], (NONE, "none")); asked += 1
        if asked > ROUNDS or not ch:
            return dict(base, cand=False, correct=False, asked=min(asked, ROUNDS), resolved=False, clarify_abstain=True)
        g = gold[k] if gold else None
        if g in ch: hit = True if hit is None else hit
        else: hit = False
        pick = g if g in ch else None
        if flip(p["system"], p["cat"], p["qid"], k, rate=err):
            pick = next((c for c in ch if c != g), pick)
        if pick is None:
            return dict(base, cand=False, correct=False, asked=asked, resolved=False, clarify_abstain=True, hit=False)
        s[k]["choice"] = pick; s[k]["conf"] = 1.0
    f = A.build(q, s)
    if not isinstance(f, dict): return dict(base, cand=False, correct=False, asked=asked, resolved=False)
    res = A.exec_form(f, q["scope"]); ok = q["kind"] == "answerable" and A.e.same(res, A.GOLD[p["qid"]])
    return dict(base, cand=True, conf=1.0, correct=ok, asked=asked, resolved=asked > 0, top3=hit)
def rep(rows):
    m = metrics(rows, 0); return {k: m[k] for k in ("answers", "wrong", "cw", "acc", "cov", "leak", "unans_abstain")}
def main():
    out = {}
    TEST = load("test"); CAL = load("cal")
    print("1 CLARIFY, test split, frozen tau, simulated user")
    out["clarify"] = {}
    for s in DEC:
        t = TH[s]["tau"]; X = [(p, r) for p, r in TEST if p["system"] == s]
        base = [dict(r) for _, r in X]
        gate = metrics(base, t)
        for err in (0, .1):
            Y = [clarify(p, r, t, err) for p, r in X]
            m = rep(Y); allowed = [y for y in Y if y["kind"] != "unauthorized"]
            m.update(clarify_rate=sum(y["asked"] > 0 for y in allowed) / len(allowed), rounds=sum(y["asked"] for y in allowed) / max(1, sum(y["asked"] > 0 for y in allowed)),
                     top3=sum(y.get("top3") is True for y in allowed if y["kind"] == "answerable" and y["asked"]) / max(1, sum(y["kind"] == "answerable" and y["asked"] > 0 for y in allowed)))
            m["lang"] = {L: rep([y for y in Y if y["lang"] == L]) for L in ("id", "en")}
            m["cw_ci"] = A.boot(Y, 0); m["cov_ci"] = A.boot(Y, 0, lambda v: v["cov"])
            out["clarify"][f"{s}|err{err}"] = m
            print(f"{s:6s} err={err:.1f} gate cw {gate['cw']:.3f} cov {gate['cov']:.3f} -> cw {m['cw']:.3f} {[round(x,3) for x in m['cw_ci']]} acc {m['acc']:.3f} cov {m['cov']:.3f} unans {m['unans_abstain']:.3f} leak {m['leak']:.3f} asked {m['clarify_rate']:.3f} rounds {m['rounds']:.2f} top3 {m['top3']:.3f}")
    print("\n2 TRADEOFF, thresholds picked on calibration only; test values are exploratory")
    out["tradeoff"] = {}
    for s in DEC + LLM:
        C = [r for p, r in CAL if p["system"] == s]; T = [r for p, r in TEST if p["system"] == s]
        grid = sorted({r["conf"] for r in C if r["cand"]}); curve = []
        for t in grid:
            m = metrics(C, t)
            if m["cw"] is not None: curve.append((t, m["cov"], m["cw"], m["acc"]))
        out["tradeoff"][s] = dict(curve=curve, targets={})
        for tgt in (.05, .06, .07, .10):
            ok = [c for c in curve if c[2] <= tgt]
            t = ok[0][0] if ok else 2.0
            m = metrics(T, t); out["tradeoff"][s]["targets"][str(tgt)] = dict(tau=t, cal_cov=ok[0][1] if ok else 0, test=dict(cw=m["cw"], cov=m["cov"], acc=m["acc"]))
            print(f"{s:11s} target {tgt:.2f} tau {t:.3f} | test cw {('-' if m['cw'] is None else round(m['cw'],3))} cov {m['cov']:.3f} acc {m['acc']:.3f}")
    print("\n3 SLOT GATE, grid fitted on calibration for target 5%, one test look")
    out["slotgate"] = {}
    G = [0, .5, .6, .7, .8, .85, .9, .95, .98, .99, 1.0]
    def apply(X, tm, to, td):
        R = []
        for p, r in X:
            y = dict(r)
            if "slots" in p and y["cand"]:
                s = p["slots"]; keep = s["metric"]["conf"] >= tm and s["op"]["conf"] >= to and (s["op"]["choice"] != "rank" or s["dim"]["conf"] >= td)
                y["cand"] = keep
            R.append(y)
        return R
    for s in DEC + LLM:
        C = [(p, r) for p, r in CAL if p["system"] == s]; T = [(p, r) for p, r in TEST if p["system"] == s]
        best = None
        for tm in G:
            for to in G:
                for td in G:
                    m = metrics(apply(C, tm, to, td), 0)
                    if m["cw"] is not None and m["cw"] <= .05 and (best is None or m["cov"] > best[0]): best = (m["cov"], tm, to, td)
        if best is None:
            print(s, "no setting met 5%"); out["slotgate"][s] = None; continue
        m = metrics(apply(T, *best[1:]), 0); one = metrics([r for _, r in T], TH[s]["tau"])
        out["slotgate"][s] = dict(taus=best[1:], cal_cov=best[0], test=dict(cw=m["cw"], cov=m["cov"], acc=m["acc"]), single=dict(cw=one["cw"], cov=one["cov"], acc=one["acc"]))
        fmt = lambda v: "-" if v is None else f"{v:.3f}"
        print(f"{s:11s} taus m/o/d {best[1:]} cal cov {best[0]:.3f} | test cw {fmt(m['cw'])} cov {m['cov']:.3f} acc {m['acc']:.3f} | single cw {fmt(one['cw'])} cov {one['cov']:.3f} acc {one['acc']:.3f}")
    json.dump(out, open("results/extensions.json", "w"), indent=1, default=str)

if __name__ == "__main__":
    main()
