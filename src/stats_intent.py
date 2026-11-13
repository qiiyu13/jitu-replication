"""Paired tests with each intent as one unit: a pair counts as wrong if either language twin is wrong."""
import json, math, random
R = [json.loads(l) for l in open("results/scored_test.jsonl")]
idx = {}
for r in R: idx[(r["system"], r["cat"], r["intent"], r["lang"])] = r
intents = sorted({r["intent"] for r in R if r["kind"] != "unauthorized"})
ans = sorted({r["intent"] for r in R if r["kind"] == "answerable"})
wrong = lambda r: bool(r["cand"] and not r["correct"]); ok = lambda r: bool(r["cand"] and r["correct"])
pair = lambda f, s, c, i: sum(f(idx[(s, c, i, L)]) for L in ("id", "en"))
def sign(a, b):
    """Exact sign test on per-intent scores of 0, 1 or 2."""
    up = sum(x > y for x, y in zip(a, b)); dn = sum(y > x for x, y in zip(a, b)); n = up + dn
    return up, dn, min(1, 2 * sum(math.comb(n, i) for i in range(min(up, dn) + 1)) / 2 ** n) if n else 1
out = {}
print("RQ1 wrong answers per intent, form on distinct-16 vs free SQL; intents", len(intents))
for k in ("gpt4omini", "haiku55", "gemini31fl"):
    a = [pair(wrong, k, "distinct-16", i) for i in intents]; b = [pair(wrong, "sql-" + k, "-", i) for i in intents]
    u = sign(a, b); out["rq1_" + k] = u; print(k, sum(a), sum(b), u)
print("RQ2 correct answers per intent, Jev vs router")
for c in ("distinct-16", "lookalike-48"):
    for k in ("clef", "msd", "haiku55", "gpt4omini", "gemini31fl"):
        a = [pair(ok, "jev", c, i) for i in ans]; b = [pair(ok, k, c, i) for i in ans]
        u = sign(a, b); out[f"rq2_{c}_{k}"] = u; print(c, k, sum(a), sum(b), u)
json.dump(out, open("results/stats_intent.json", "w"), indent=1)
