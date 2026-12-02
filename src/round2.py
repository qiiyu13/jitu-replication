"""Round-2 review: how the composed and human-written sets differ beyond authorship, and what a deployed pipeline costs.
No API calls. Reads the logged runs; writes results/round2.json. Usage: python3 src/round2.py"""
import collections, csv, json, os, re, sqlite3, statistics as st, sys
sys.path.insert(0, "src")
import analyze as A, human_score as H, step2_score as S2, engine as E, extensions as X
from catalog import METRICS
MODELS = ("jev", "clef", "msd", "haiku55", "gpt4omini", "gemini31fl"); CAT = "distinct-48"
# Colloquial Indonesian markers (particles, clipped forms, chat abbreviations). A lexical proxy for register, nothing more.
COLL = set("nggak ngga gak ga gk yg dgn dg gimana gmn pengen pgn aja sih dong nih tuh kok banget bgt udah udh gitu kalo klo tp utk brp dr jd sm tau kayak kyk bikin cuma doang nyampe bandingin lg sdh blm krn".split())
words = lambda t: re.findall(r"[\w²]+", t.lower())
def alias(q, metric): return any(a.lower() in q.lower() for a in METRICS[metric]["aliases"] + [METRICS[metric]["label"]])

def profile(texts, golds, compound, period):
    """texts: Indonesian questions of the answerable items; golds: (metric, op, dim) per item."""
    n = len(texts); L = [len(words(t)) for t in texts]
    return dict(n=n, words_mean=st.mean(L), words_median=st.median(L), alias=sum(alias(t, g[0]) for t, g in zip(texts, golds)) / n,
                colloquial=sum(bool(COLL & set(words(t))) for t in texts) / n, compound=compound / n, period=period / n,
                markers=dict(collections.Counter(w for t in texts for w in sorted(COLL & set(words(t)))).most_common()),
                metrics=len({g[0] for g in golds}), ops={k: v / n for k, v in sorted(collections.Counter(g[1] for g in golds).items())})

def clarify_h(p, q, forms, tau):
    """extensions.clarify on a human-written question: a slot below tau shows its top options, and the simulated user taps one that fits
    an accepted reading, else 'none of these' (abstain). No model call. Returns (asked, answered, correct)."""
    s = json.loads(json.dumps(p["slots"])); live = list(forms); asked = 0
    low = lambda k: s[k]["choice"] in (None, X.NONE) or s[k]["conf"] < tau
    for k, i in [(k, "metric op".split().index(k)) for k in sorted(["metric", "op"], key=lambda k: s[k]["conf"])] + [("dim", 2)]:
        if k == "dim" and s["op"]["choice"] != "rank": continue
        if not low(k): continue
        ch = X.chips(s[k], (X.NONE, "none")); asked += 1
        pick = next((c for c in ch if any(f[i] == c for f in live)), None)
        if asked > X.ROUNDS or pick is None: return asked if asked <= X.ROUNDS else X.ROUNDS, False, False
        s[k]["choice"] = pick; live = [f for f in live if f[i] == pick]
    m, op, dim = (s[k]["choice"] for k in ("metric", "op", "dim"))
    cand = m not in (None, X.NONE) and op not in (None, X.NONE) and (op != "rank" or dim in ("state", "category")) and E.supported(dict(metric=m, op=op, dim=dim if op == "rank" else None, entities=E.entities(q)))
    return asked, bool(cand), bool(cand and any(m == a and op == b and (c is None or dim == c) for a, b, c in forms))

def main():
    out = {}
    # ---- composed, follow-up setup (arm B), test split
    BT = [r for r in S2.rows(S2.load("b_test")) if r["cat"] == CAT and r["kind"] == "answerable"]
    Q = A.Q; cq = sorted({r["qid"] for r in BT if r["lang"] == "id"})
    cg = lambda qid: (Q[qid]["gold"]["metric"], Q[qid]["gold"]["op"], Q[qid]["gold"].get("dim") if Q[qid]["gold"]["op"] == "rank" else None)
    out["composed"] = profile([Q[i]["q"] for i in cq], [cg(i) for i in cq], 0, sum(bool(Q[i]["gold"].get("period")) for i in cq))
    allc = {r["qid"] for r in S2.rows(S2.load("b_test")) if r["cat"] == CAT and r["lang"] == "id" and r["system"] == "jev" and r["kind"] != "unauthorized"}   # scope questions test the gate, not answerability
    out["composed"]["all"] = len(allc); out["composed"]["answerable_share"] = len(cq) / len(allc)
    # ---- human
    G = H.gold(); HQ = {q["qid"]: q for q in json.load(open("data/human/questions_raw.json"))}
    LAB = next(f for f in ("data/human/label_authors.csv", "data/human/label_model.csv") if os.path.exists(f))   # same file under two names
    per = {r[0]: bool(r[6].strip()) for r in list(csv.reader(open(LAB, encoding="utf-8")))[1:]}
    from step2 import CATS
    ha = sorted(k for k, g in G.items() if any(f[0] in CATS[CAT] for f in g["forms"]))
    out["human"] = profile([HQ[k]["q"] for k in ha], [G[k]["forms"][0] for k in ha], sum(G[k]["compound"] for k in ha), sum(per[k] for k in ha))
    out["human"]["all"] = len(G); out["human"]["answerable_share"] = len(ha) / len(G)
    out["human"]["all_words_mean"] = st.mean(len(words(q["q"])) for q in HQ.values()); out["human"]["all_colloquial"] = sum(bool(COLL & set(words(q["q"]))) for q in HQ.values()) / len(HQ)
    cmet = {cg(i)[0] for i in cq}; cforms = {cg(i)[1:] for i in cq}
    out["human"]["metric_in_composed"] = sum(G[k]["forms"][0][0] in cmet for k in ha)
    matched = [k for k in ha if not G[k]["compound"] and G[k]["forms"][0][0] in cmet and G[k]["forms"][0][1:] in cforms]
    out["human"]["matched_n"] = len(matched)
    # ---- per router: same scoring rule on both sets, composition-standardised composed accuracy, matched human subset
    HR = [r for r in H.rows() if r["cat"] == CAT and r["answerable"]]
    hop = collections.Counter(G[k]["forms"][0][1] for k in ha); hmet = collections.Counter(G[k]["forms"][0][0] for k in ha if G[k]["forms"][0][0] in cmet)
    out["sys"] = {}
    for s in MODELS:
        C = [r for r in BT if r["system"] == s]; X = [r for r in HR if r["system"] == s]
        def form_ok(r):   # the human-set rule applied to composed questions: metric, operation and, for rank, dimension
            g = cg(r["qid"]); f = r["form"]; return bool(r["cand"]) and f[0] == g[0] and f[1] == g[1] and (g[1] != "rank" or f[2] == g[2])
        fo = {r["qid"]: form_ok(r) for r in C}
        def std(key, weights):   # composed accuracy reweighted to the human mix of `key`
            by = collections.defaultdict(list)
            for r in C: by[key(cg(r["qid"]))].append(fo[r["qid"]])
            w = {k: v for k, v in weights.items() if k in by}; return sum(v * st.mean(by[k]) for k, v in w.items()) / sum(w.values())
        sub = lambda keys: [r for r in X if r["intent"] in keys]
        al = {k for k in ha if alias(HQ[k]["q"], G[k]["forms"][0][0])}
        out["sys"][s] = dict(composed_exec=st.mean(bool(r["cand"] and r["correct"]) for r in C), composed_form=st.mean(fo.values()),
                             composed_metric=st.mean(r["form"][0] == cg(r["qid"])[0] for r in C),
                             composed_std_op=std(lambda g: g[1], hop), composed_std_metric=std(lambda g: g[0], hmet),
                             human=st.mean(r["correct"] for r in X), human_metric=st.mean(r["metric_ok"] for r in X),
                             human_matched=st.mean(r["correct"] for r in sub(matched)), human_matched_n=len(sub(matched)),
                             human_alias=[sum(r["correct"] for r in sub(al)), len(sub(al))], human_noalias=[sum(r["correct"] for r in sub(set(ha) - al)), len(sub(set(ha) - al))])
    out["human"]["alias_n"] = len(al)
    # ---- deployment cost per 1,000 questions, from logged call costs (human questions, Indonesian, distinct-48)
    # Translation calls are logged only in the call cache, which is not in the replication package (importing orclient creates an empty one).
    n, c, lat = sqlite3.connect("results/cache.sqlite").execute("select count(*), sum(json_extract(v,'$.resp.usage.cost')), avg(json_extract(v,'$.latency')) from c where json_extract(v,'$.resp.model') like '%qwen%'").fetchone()
    out["cost"] = dict(translate_1k=1000 * c / n, translate_lat=lat, translate_calls=n, sys={}) if n else dict(json.load(open("results/round2.json"))["cost"], sys={})
    RUNS = json.load(open("results/human_runs.json"))
    for s in MODELS:
        P = [p for p in RUNS if p["system"] == s and p["cat"] == CAT and p["qid"].endswith("-id") and "slots" in p]
        route = 1000 * st.mean(sum(v["cost"] for v in p["slots"].values()) for p in P); lat = st.median(max(v["lat"] for v in p["slots"].values()) for p in P)
        d = dict(route_1k=route, agree_1k=2 * route + out["cost"]["translate_1k"], route_lat=lat, agree_lat=lat + out["cost"]["translate_lat"])
        out["cost"]["sys"][s] = d
    # ---- clarification, simulated as in extensions.py, on the human-written questions (decision models return option probabilities)
    TAU = json.load(open("results/step2.json"))["gate"]; HQ2 = {q["qid"]: q for q in json.load(open("data/human/questions.json"))}; EXT = json.load(open("results/extensions.json"))["clarify"]
    out["clarify"] = {}
    for s in ("jev", "clef", "msd"):
        t = TAU[s]["first"]["tau"]; Y = []
        for p in RUNS:
            if p["system"] != s or p["cat"] != CAT: continue
            q = HQ2[p["qid"]]; forms = [f for f in G[q["intent"]]["forms"] if f[0] in CATS[CAT]]
            Y.append((bool(forms),) + clarify_h(p, q["q"], forms, t))
        ans = [y for y in Y if y[2]]; A_ = [y for y in Y if y[0]]; ask = [y for y in Y if y[1]]
        gated = [r for r in H.rows() if r["system"] == s and r["cat"] == CAT]
        rate = len(ask) / len(Y)
        out["clarify"][s] = dict(tau=t, asked=rate, rounds=sum(y[1] for y in ask) / len(ask), acc=sum(y[3] for y in A_) / len(A_), acc_gate=H.acc(gated, t),
                                 cw=sum(not y[3] for y in ans) / len(ans), cw_gate=H.cw(gated, t), cov=len(ans) / len(Y), cov_gate=len(H.ans(gated, t)) / len(gated), n=len(Y),
                                 composed_asked=EXT[f"{s}|err0"]["clarify_rate"], composed_rounds=EXT[f"{s}|err0"]["rounds"],
                                 reroute_1k=rate * out["cost"]["sys"][s]["route_1k"])   # if every clarification triggered one more routing pass
    json.dump(out, open("results/round2.json", "w"), indent=1)
    for s, d in out["clarify"].items(): print("clarify", s, {k: round(v, 3) for k, v in d.items()})
    f = lambda v: f"{v * 100:5.1f}"
    for k in ("composed", "human"): print(k, json.dumps(out[k]))
    print(f"{'router':11s} comp exec form metric | std-op std-metric | human strict metric | matched (n) | alias / no alias")
    for s, d in out["sys"].items():
        print(f"{s:11s} {f(d['composed_exec'])} {f(d['composed_form'])} {f(d['composed_metric'])} | {f(d['composed_std_op'])} {f(d['composed_std_metric'])} | {f(d['human'])} {f(d['human_metric'])} | {f(d['human_matched'])} ({d['human_matched_n']}) | {d['human_alias']} {d['human_noalias']}")
    print(json.dumps(out["cost"], indent=1))

def demo():
    assert words("Rata² ongkir, gimana?") == ["rata²", "ongkir", "gimana"] and COLL & set(words("yg mana?"))
    p = profile(["berapa omzet bulan lalu", "omzet yg mana"], [("revenue", "value", None), ("revenue", "rank", "state")], 1, 1)
    slot = lambda c, cf, pr: dict(choice=c, conf=cf, probs=pr)
    P1 = dict(slots=dict(metric=slot("orders", .2, {"orders": .5, "revenue": .4, "none_of_these": .1}), op=slot("value", .9, {}), dim=slot("none", .9, {})))
    assert clarify_h(P1, "berapa omzet?", [("revenue", "value", None)], .5) == (1, True, True)        # user corrects the metric
    assert clarify_h(P1, "berapa omzet?", [], .5) == (1, False, False)                               # unanswerable: user taps none of these
    assert clarify_h(P1, "berapa omzet?", [("revenue", "value", None)], .1) == (0, True, False)       # confident and wrong: never asked
    assert p["n"] == 2 and p["colloquial"] == .5 and p["ops"] == {"rank": .5, "value": .5} and p["compound"] == .5
    print("ok")

if __name__ == "__main__":
    demo() if sys.argv[1:] == ["demo"] else main()
