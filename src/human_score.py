"""Score router runs on the human-written questions. Gold = data/human/label_model.csv (drafted by Claude Opus 5.5 before any router
output was inspected; reviewed and accepted unchanged by both authors). No API calls. Writes results/human.json.
A question is answerable on a catalog when its labelled metric (or an accepted alternative) is listed there; otherwise the
correct response is none_of_these. An answer is correct when metric, operation and, for rank, the dimension match.
Compound questions: matching the labelled part or an accepted alternative is correct. Thresholds: arm B taus from step2.json."""
import collections, csv, json, random, sys
sys.path.insert(0, "src")
import engine as e
from step2 import CATS
import revision as V
NONE = "none_of_these"; T5 = 0.05
SYS = ["jev", "clef", "msd", "haiku55", "gpt4omini", "gpt4omini-lp", "gemini31fl", "emb"]
# alternatives named in the label notes
ALT = {"h02-1": [("revenue", "rank", "category")], "h04-1": [("revenue", "rank", "category")],
       "h02-4": [("late_delivery_rate", "rank", "state")], "h04-2": [("avg_delivery_days", "rank", "state")],
       "h04-7": [("revenue", "trend", None)], "h06-3": [("late_delivery_rate", "value", None)],
       "h06-4": [("orders", "trend", None), ("items_sold", "trend", None)], "h08-6": [("orders", "trend", None), ("items_sold", "trend", None)],
       "h11-4": [("revenue_per_customer", "trend", None), ("avg_order_value", "value", None)],
       "h12-6": [("avg_delivery_days", "value", None), ("delivered_share", "value", None)]}

def gold():
    G = {}
    for r in csv.DictReader(open("data/human/label_model.csv", encoding="utf-8")):
        v = list(r.values()); y = v[2] == "Y"
        forms = [(v[3], v[4], v[5] if v[5] in ("state", "category") else None)] + ALT.get(v[0], []) if y else []
        G[v[0]] = dict(answerable=y, forms=forms, compound=v[7] == "Y", reason=v[8])
    return G

def rows():
    G = gold(); Q = {q["qid"]: q for q in json.load(open("data/human/questions.json"))}; R = []
    for p in json.load(open("results/human_runs.json")):
        q = Q[p["qid"]]; g = G[q["intent"]]; s = p["slots"]
        variants = [(p["system"], s, "conf")] + ([("gpt4omini-lp", s, "conf_lp")] if p["system"] == "gpt4omini" else [])
        for name, s, ck in variants:
            m, op, dim = (s[k]["choice"] for k in ("metric", "op", "dim"))
            use = ["metric", "op"] + (["dim"] if op == "rank" else [])
            conf = min((s[k].get(ck) or 0.0) for k in use)
            f = dict(metric=m, op=op, dim=dim if op == "rank" else None, entities=e.entities(q["q"]))
            cand = m not in (None, NONE) and op not in (None, NONE) and (op != "rank" or dim in ("state", "category")) and e.supported(f)
            listed = [x for x in g["forms"] if x[0] in CATS[p["cat"]]]
            correct = cand and any(m == a and op == b and (c is None or dim == c) for a, b, c in listed)
            metric_ok = m in {a for a, _, _ in listed}
            R.append(dict(system=name, cat=p["cat"], qid=p["qid"], intent=q["intent"], lang=q["lang"], answerable=bool(listed), labelled_answerable=g["answerable"],
                          compound=g["compound"], reason=g["reason"], cand=cand, conf=conf, correct=correct, metric_ok=metric_ok, choice=m, op=op))
    return R

ans = lambda X, t: [r for r in X if r["cand"] and r["conf"] >= t]
def cw(X, t=0.0):
    a = ans(X, t); return sum(not r["correct"] for r in a) / len(a) if a else None
def acc(X, t=0.0):
    A = [r for r in X if r["answerable"]]; return sum(r["correct"] and r["conf"] >= t for r in A) / len(A) if A else None
def boot(X, fn, B=2000, seed=21):
    by = collections.defaultdict(list)
    for r in X: by[r["intent"]].append(r)
    ks = sorted(by); rnd = random.Random(seed)
    v = sorted(x for x in (fn([r for k in rnd.choices(ks, k=len(ks)) for r in by[k]]) for _ in range(B)) if x is not None)
    return (v[int(.025 * len(v))], v[int(.975 * len(v)) - 1]) if v else (None, None)

def main():
    R = rows(); TAU = json.load(open("results/step2.json"))["gate"]; out = dict(note="gold drafted by Claude Opus 5.5, reviewed and accepted by both authors", sys={})
    out["n"] = dict(questions=len({r["intent"] for r in R}), labelled_answerable=len({r["intent"] for r in R if r["labelled_answerable"]}),
                    answerable_by_cat={c: len({r["intent"] for r in R if r["cat"] == c and r["answerable"]}) for c in CATS})
    for s in SYS:
        X = [r for r in R if r["system"] == s]; d = dict(cells={}, gate={})
        for c in CATS:
            Y = [r for r in X if r["cat"] == c]; d["cells"][c] = dict(acc=acc(Y), cw=cw(Y))
        D = [r for r in X if r["cat"] == "distinct-48"]
        A = [r for r in D if r["answerable"]]; d["metric_d48"] = sum(r["metric_ok"] for r in A) / len(A)
        mb = [r for r in A if not r["metric_ok"]]; ob = [r for r in A if r["metric_ok"] and not r["correct"]]; sp = [r for r in A if not r["compound"]]
        d["fail_d48"] = dict(n=len(A), metric_wrong=len(mb), metric_none=sum(r["choice"] == NONE for r in mb), op_wrong=len(ob),
                             op_compare=sum(r["op"] == "compare" for r in ob), single_acc=sum(r["correct"] for r in sp) / len(sp), single_n=len(sp))
        d["acc_d48"] = acc(D); d["acc_d48_ci"] = boot(D, acc); W = {q["qid"]: q["writer"] for q in json.load(open("data/human/questions_raw.json"))}; d["acc_d48_ci_writer"] = boot([dict(r, intent=W[r["intent"]]) for r in D], acc); d["cw_d48"] = cw(D)
        d["lang_d48"] = {L: acc([r for r in D if r["lang"] == L]) for L in ("id", "en")}
        for g in ("stable", "first"):
            t = TAU[s][g]["tau"]
            if t is None: d["gate"][g] = None; continue
            a = ans(X, t); d["gate"][g] = dict(tau=t, cw=cw(X, t), cw_ci=boot(X, lambda Z: cw(Z, t)), cov=len(a) / len(X), answers=len(a), acc=acc(X, t), wrong=sum(not r["correct"] for r in a))
        tw = collections.defaultdict(list)
        for r in X: tw[(r["cat"], r["intent"])].append(r)
        ag = {(r["cat"], r["qid"]) for v in tw.values() if len(v) == 2 and all(x["cand"] for x in v) and (v[0]["choice"], v[0]["op"]) == (v[1]["choice"], v[1]["op"]) for r in v}
        A = [r for r in X if (r["cat"], r["qid"]) in ag]
        d["gate"]["twin"] = dict(cw=sum(not r["correct"] for r in A) / len(A) if A else None, cov=len(A) / len(X), answers=len(A),
                                 cw_ci=boot(X, lambda Z: (lambda a: sum(not r["correct"] for r in a) / len(a) if a else None)([r for r in Z if (r["cat"], r["qid"]) in ag])))
        for g in d["gate"].values():   # same verdict rule as revision.py
            if g: g["wrong"] = g.get("wrong", round((g["cw"] or 0) * g["answers"])); g["ci_wide"] = V.wide(tuple(g["cw_ci"]), g["wrong"], g["answers"]); g["verdict"] = V.verdict(g["ci_wide"])
        U = [r for r in X if not r["labelled_answerable"]]
        d["abstain_unanswerable"] = sum(not r["cand"] for r in U) / len(U)
        d["abstain_by_reason"] = {k: sum(not r["cand"] for r in U if r["reason"] == k) / sum(r["reason"] == k for r in U) for k in sorted({r["reason"] for r in U})}
        t = TAU[s]["stable"]["tau"]
        d["unanswerable_passing_stable"] = sum(r["cand"] and t is not None and r["conf"] >= t for r in U) / len(U)
        out["sys"][s] = d
    json.dump(out, open("results/human.json", "w"), indent=1)
    p = lambda v: "  n/a" if v is None else f"{v * 100:5.1f}"; pc = lambda c: f"[{p(c[0])},{p(c[1])}]"
    print(out["note"]); print(out["n"])
    print(f"{'router':13s} {'acc d48':>8s} {'95% CI':>15s}  id    en   | cells d16 l16 d48 l48 acc | ungated cw d48 | abstain on unanswerable")
    for s, d in out["sys"].items():
        print(f"{s:13s} {p(d['acc_d48'])} {pc(d['acc_d48_ci'])} {p(d['lang_d48']['id'])} {p(d['lang_d48']['en'])} |" + "".join(p(d['cells'][c]['acc']) for c in CATS) + f" | {p(d['cw_d48'])} | {p(d['abstain_unanswerable'])}  " + " ".join(f"{k[:8]} {p(v)}" for k, v in d["abstain_by_reason"].items()))
    print("\ngates, pooled over catalogs: cw [CI] cov")
    for s, d in out["sys"].items():
        print(f"{s:13s} " + " | ".join(f"{g} " + ("n/a" if d['gate'][g] is None else f"{p(d['gate'][g]['cw'])} {pc(d['gate'][g]['cw_ci'])} cov {p(d['gate'][g]['cov'])}") for g in ("stable", "first", "twin")) + f" | unanswerable passing stable {p(d['unanswerable_passing_stable'])}")

if __name__ == "__main__":
    main()
