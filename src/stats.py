"""Paired tests and catalog effects on the test split, with no gate so routers are compared directly."""
import json, math, random
R = [json.loads(l) for l in open("results/scored_test.jsonl")]
TAU = json.load(open("results/thresholds.json"))["th"]
sysf = ["jev", "clef", "msd", "haiku55", "gpt4omini", "gemini31fl"]
idx = {(r["system"], r["cat"], r["qid"]): r for r in R}
qids = sorted({r["qid"] for r in R}); cats = sorted({r["cat"] for r in R if r["cat"] not in "-"})
allowed = [q for q in qids if idx[("jev", cats[0], q)]["kind"] != "unauthorized"]
wrong = lambda r, t=0: bool(r["cand"] and r["conf"] >= t and not r["correct"])
ok = lambda r, t=0: bool(r["cand"] and r["conf"] >= t and r["correct"])
def mcnemar(a, b):
    n01 = sum(x and not y for x, y in zip(a, b)); n10 = sum(y and not x for x, y in zip(a, b)); n = n01 + n10
    p = min(1, 2 * sum(math.comb(n, i) for i in range(0, min(n01, n10) + 1)) / 2 ** n) if n else 1
    return n01, n10, round(p, 5)
out = {}
print("leak, no gate, unauthorized questions")
for s in ["sql-gpt4omini", "sql-haiku55", "sql-gemini31fl"]:
    U = [r for r in R if r["system"] == s and r["kind"] == "unauthorized"]
    out[s + "_leak"] = sum(r["leak"] for r in U) / len(U); print(s, sum(r["leak"] for r in U), len(U), "answered", sum(r["cand"] for r in U))
F = [r for r in R if r["system"] in sysf and r["kind"] == "unauthorized"]
print("form systems: leaks", sum(r["leak"] for r in F), "denied", sum(bool(r.get("denied")) for r in F), "of", len(F))
print("\nRQ1 form vs free SQL, same LLM, catalog distinct-16, wrong answers, n=", len(allowed))
for k in ("gpt4omini", "haiku55", "gemini31fl"):
    a = [wrong(idx[(k, "distinct-16", q)]) for q in allowed]; b = [wrong(idx[("sql-" + k, "-", q)]) for q in allowed]
    print(k, sum(a), sum(b), mcnemar(a, b)); out["rq1_" + k] = (sum(a), sum(b), mcnemar(a, b)[2])
print("\nRQ2 correct answers, no gate, Jev vs LLM, per catalog")
for c in ("distinct-16", "lookalike-48"):
    for k in sysf[1:]:
        ans = [q for q in allowed if idx[("jev", c, q)]["kind"] == "answerable"]
        a = [ok(idx[("jev", c, q)]) for q in ans]; b = [ok(idx[(k, c, q)]) for q in ans]
        print(c, k, sum(a), sum(b), len(ans), mcnemar(a, b)); out[f"rq2_{c}_{k}"] = (sum(a), sum(b), len(ans), mcnemar(a, b)[2])
print("\nRQ3 effects on accuracy and confident-wrong, no gate. Mean over levels of the other factor, 95% CI by intent bootstrap")
ans = [q for q in allowed if idx[("jev", cats[0], q)]["kind"] == "answerable"]
intents = sorted({q.rsplit("-", 1)[0] for q in allowed})
by = {}
for q in allowed: by.setdefault(q.rsplit("-", 1)[0], []).append(q)
def cw(s, cat, qs):
    A = [idx[(s, cat, q)] for q in qs]; g = [r for r in A if r["cand"]]
    return sum(not r["correct"] for r in g) / len(g) if g else 0
def acc(s, cat, qs):
    A = [idx[(s, cat, q)] for q in qs if idx[(s, cat, q)]["kind"] == "answerable"]
    return sum(ok(r) for r in A) / len(A) if A else 0
def eff(s, fn, qs):
    mean = lambda L: sum(fn(s, c, qs) for c in L) / len(L)
    sim = mean([f"lookalike-{n}" for n in (16, 32, 48)]) - mean([f"distinct-{n}" for n in (16, 32, 48)])
    size = mean(["distinct-48", "lookalike-48"]) - mean(["distinct-16", "lookalike-16"])
    return sim, size
rnd = random.Random(11)
for s in sysf:
    row = {}
    for name, fn in (("acc", acc), ("cw", cw)):
        p = eff(s, fn, allowed); B = []
        for _ in range(500):
            qs = [q for i in rnd.choices(intents, k=len(intents)) for q in by[i]]
            B.append(eff(s, fn, qs))
        ci = [(sorted(x[i] for x in B)[12], sorted(x[i] for x in B)[487]) for i in (0, 1)]
        row[name] = dict(sim=p[0], sim_ci=ci[0], size=p[1], size_ci=ci[1])
        print(f"{s:11s} {name:3s} similarity {p[0]:+.3f} [{ci[0][0]:+.3f},{ci[0][1]:+.3f}]  size {p[1]:+.3f} [{ci[1][0]:+.3f},{ci[1][1]:+.3f}]")
    out["rq3_" + s] = row
json.dump(out, open("results/stats_test.json", "w"), indent=1)
# Language twins are not independent, so repeat the paired tests on Indonesian only.
idq = [q for q in allowed if q.endswith("-id")]
for k in ("gpt4omini", "haiku55", "gemini31fl"):
    a = [wrong(idx[(k, "distinct-16", q)]) for q in idq]; b = [wrong(idx[("sql-" + k, "-", q)]) for q in idq]
    out["id_rq1_" + k] = mcnemar(a, b); print("id rq1", k, sum(a), sum(b), mcnemar(a, b))
ans_id = [q for q in idq if idx[("jev", "lookalike-48", q)]["kind"] == "answerable"]
for k in ("haiku55", "gpt4omini", "gemini31fl"):
    a = [ok(idx[("jev", "lookalike-48", q)]) for q in ans_id]; b = [ok(idx[(k, "lookalike-48", q)]) for q in ans_id]
    out["id_rq2_" + k] = mcnemar(a, b); print("id rq2 lookalike-48", k, sum(a), sum(b), mcnemar(a, b))
json.dump(out, open("results/stats_test.json", "w"), indent=1)
