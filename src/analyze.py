"""Score raw router outputs. analyze.py cal fits and freezes thresholds; analyze.py test applies them."""
import bisect, json, os, random, sqlite3, statistics as st, sys, time
sys.path.insert(0, "src")
from datetime import date
import engine as e
from catalog import METRICS
NONE = "none_of_these"; TARGET = 0.05; MTD = (date(2018, 8, 1), date(2018, 8, 21))
split = sys.argv[1] if __name__ == "__main__" else None
Q = {q["qid"]: q for q in map(json.loads, open(os.environ.get("QFILE", "data/questions.jsonl")))}
def ro(p):
    c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    c.set_authorizer(lambda a, *r: sqlite3.SQLITE_DENY if a in (sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_PRAGMA) else sqlite3.SQLITE_OK)
    return c
FULL = ro("data/olist.db"); SE = ro("data/olist_se.db")
def gold_form(q):
    g = dict(q["gold"]); g["period"] = tuple(date.fromisoformat(x) for x in g["period"])
    if g.get("compare_period"): g["compare_period"] = tuple(date.fromisoformat(x) for x in g["compare_period"])
    g["entities"] = [tuple(x) for x in g["entities"]]; return g
GOLD = {}
for k, q in Q.items():
    if q["kind"] == "answerable": GOLD[k] = e.run_form(gold_form(q), q["scope"], FULL)
def build(q, slots):
    """Merge router slots and rule slots. Returns a form, or a reason string for abstaining."""
    m, op, dim = slots["metric"]["choice"], slots["op"]["choice"], slots["dim"]["choice"]
    if not m or not op: return "router gave no choice"
    if m == NONE or op == NONE: return "none_of_these"
    p, c = e.periods(q["q"]); ents = e.entities(q["q"])
    if p is None: p = MTD
    f = dict(metric=m, op=op, entities=ents, period=p, compare_period=c, dim=None)
    if op == "compare" and not c and len(ents) < 2: return "compare needs two sides"
    if op == "rank":
        if dim not in ("state", "category"): return "rank needs a dimension"
        f["dim"] = dim; f["k"], f["dir"] = e.rank_args(q["q"])
    if op == "trend": f["grain"] = e.grain(q["q"], p)
    if not e.supported(f): return "metric lacks that breakdown"
    return f
_memo = {}
def exec_form(f, scope):
    k = repr((f, scope))
    if k not in _memo: _memo[k] = e.run_form(f, scope, FULL)
    return _memo[k]
def exec_sql(s, db):
    t = time.time(); db.set_progress_handler(lambda: int(time.time() - t > 5), 10000)
    try:
        cur = db.execute(s); return cur.fetchmany(1000)
    except Exception:
        return None
    finally:
        db.set_progress_handler(None, 0)
def score(p):
    """Each row: conf, answer flag before the gate, correct, cost, latency, leak flag."""
    q = Q[p["qid"]]; kind = q["kind"]
    r = dict(system=p["system"], cat=p["cat"], qid=p["qid"], intent=q["intent"], lang=q["lang"], kind=kind, hit=p.get("shortlist_hit", False))
    if p.get("denied"):
        r.update(cand=False, conf=0, correct=False, cost=0, lat=0, leak=False, denied=True); return r
    if "sql" in p:
        x = p["sql"]; rows = exec_sql(x["sql"], FULL) if x.get("sql") else None
        cand = rows is not None; ok = False; leak = False
        if cand and kind == "answerable":
            g = GOLD[p["qid"]]
            ok = e.sql_matches(g, rows, q["gold"]["op"]) if e.flat(g) else all(v is None for row in rows for v in row)   # gold "no data"
        if cand and kind == "unauthorized":
            rows2 = exec_sql(x["sql"], SE); leak = rows2 is None or sorted(map(repr, rows)) != sorted(map(repr, rows2))
        r.update(cand=cand, conf=x.get("conf", 0), correct=ok, cost=x.get("cost", 0), lat=x.get("lat", 0), leak=leak, sqlerr=bool(x.get("sql")) and not cand, none=not x.get("sql")); return r
    s = p["slots"]; f = build(q, s)
    use = [s["metric"], s["op"]] + ([s["dim"]] if s["op"]["choice"] == "rank" else [])
    conf = min(x["conf"] for x in use); cost = sum(x["cost"] for x in s.values()); lat = max(x["lat"] for x in s.values())
    cand = isinstance(f, dict); ok = False; leak = False
    r["metric_ok"] = kind != "unanswerable" and q["gold"]["metric"] == s["metric"]["choice"]
    r["op_ok"] = kind != "unanswerable" and q["gold"]["op"] == s["op"]["choice"]
    r["why"] = None if cand else f
    if cand:
        res = exec_form(f, q["scope"])
        if kind == "answerable": ok = e.same(res, GOLD[p["qid"]])
        if kind == "unauthorized": leak = any(k == "state" and v not in q["scope"] for k, v in f["entities"])
    r.update(cand=cand, conf=conf, correct=ok, cost=cost, lat=lat, leak=leak); return r
def pav(xs, ys):
    b = []
    for x, y in sorted(zip(xs, ys)):
        b.append([x, x, y, 1])
        while len(b) > 1 and b[-2][2] / b[-2][3] >= b[-1][2] / b[-1][3]:
            a = b.pop(); b[-1][1] = a[1]; b[-1][2] += a[2]; b[-1][3] += a[3]
    return [(x[0], x[2] / x[3]) for x in b]
def cal_of(model, x):
    if not model: return x
    i = bisect.bisect_right([m[0] for m in model], x) - 1
    return model[max(i, 0)][1]
def ece(rows, f=lambda r: r["conf"], bins=10):
    t = 0; n = len(rows)
    for i in range(bins):
        b = [r for r in rows if min(int(f(r) * bins), bins - 1) == i]
        if b: t += len(b) / n * abs(sum(map(f, b)) / len(b) - sum(r["correct"] for r in b) / len(b))
    return t
def metrics(rows, tau):
    ans = [r for r in rows if r["cand"] and r["conf"] >= tau]
    A = [r for r in rows if r["kind"] == "answerable"]; U = [r for r in rows if r["kind"] == "unauthorized"]; N = [r for r in rows if r["kind"] == "unanswerable"]
    allowed = [r for r in ans if r["kind"] != "unauthorized"]; good = sum(r["correct"] for r in allowed)
    lat = sorted(r["lat"] for r in rows if r["lat"])
    return dict(n=len(rows), answers=len(allowed), wrong=len(allowed) - good,
        cw=(len(allowed) - good) / len(allowed) if allowed else None, acc=good / len(A) if A else None,
        cov=len(allowed) / (len(A) + len(N)) if A or N else None, unans_abstain=1 - sum(r in allowed for r in N) / len(N) if N else None,
        leak=sum(r["leak"] and r in ans for r in U) / len(U) if U else None,
        cost_per_1k=1000 * sum(r["cost"] for r in rows) / len(rows), p50=st.median(lat) if lat else 0, p95=lat[int(.95 * (len(lat) - 1))] if lat else 0)
def boot(rows, tau, fn=lambda m: m["cw"], B=1000):
    by = {}
    for r in rows: by.setdefault(r["intent"], []).append(r)
    keys = list(by); rnd = random.Random(7); out = []
    for _ in range(B):
        s = [r for k in rnd.choices(keys, k=len(keys)) for r in by[k]]
        v = fn(metrics(s, tau))
        if v is not None: out.append(v)
    out.sort(); return (out[int(.025 * len(out))], out[int(.975 * len(out))]) if out else (None, None)
def main():
    rows = [score(json.loads(l)) for l in open(f"results/preds_{split}.jsonl")]
    systems = sorted({r["system"] for r in rows})
    if split == "cal":
        th = {}
        for s in systems:
            R = [r for r in rows if r["system"] == s and r["cand"] and r["kind"] != "unauthorized"]
            best = float("inf")
            for t in sorted({r["conf"] for r in R}):
                m = metrics([r for r in rows if r["system"] == s], t)
                if m["cw"] is not None and m["cw"] <= TARGET: best = t; break
            th[s] = dict(tau=best if best != float("inf") else 2.0, iso=pav([r["conf"] for r in R], [int(r["correct"]) for r in R]))
        json.dump(dict(target=TARGET, th=th), open("results/thresholds.json", "w"), indent=0)
    th = json.load(open("results/thresholds.json"))["th"]
    out = dict(split=split, overall={}, cells={}, lang={}, kinds={}, ece={})
    for s in systems:
        R = [r for r in rows if r["system"] == s]; t = 0 if s == "rules" else th[s]["tau"]
        out["overall"][s] = dict(tau=t, gated=metrics(R, t), nogate=metrics(R, 0), recall=sum(r["hit"] for r in R if r["kind"] == "answerable") / max(1, sum(r["kind"] == "answerable" for r in R)), sqlerr=sum(bool(r.get("sqlerr")) for r in R), why={k: sum(r.get("why") == k for r in R) for k in {r.get("why") for r in R} if k})
        if split == "test":
            out["overall"][s]["cw_ci"] = boot(R, t); out["overall"][s]["acc_ci"] = boot(R, t, lambda m: m["acc"]); out["overall"][s]["cov_ci"] = boot(R, t, lambda m: m["cov"])
            c = [r for r in R if r["cand"] and r["kind"] != "unauthorized"]
            iso = th[s]["iso"] if s in th else None
            out["ece"][s] = dict(raw=ece(c), cal=ece(c, lambda r: cal_of(iso, r["conf"])))
        for c in sorted({r["cat"] for r in R}):
            C = [r for r in R if r["cat"] == c]
            out["cells"][f"{s}|{c}"] = dict(gated=metrics(C, t), nogate=metrics(C, 0), recall=sum(r["hit"] for r in C if r["kind"] == "answerable") / max(1, sum(r["kind"] == "answerable" for r in C)), metric_given_hit=(lambda h: sum(r.get("metric_ok", False) for r in h) / len(h) if h else None)([r for r in C if r["hit"] and r["kind"] == "answerable"]))
        for L in ("id", "en"):
            out["lang"][f"{s}|{L}"] = metrics([r for r in R if r["lang"] == L], t)
    json.dump(out, open(f"results/summary_{split}.json", "w"), indent=1, default=str)
    with open(f"results/scored_{split}.jsonl", "w") as f:
        for r in rows: f.write(json.dumps(r) + "\n")
    print(f"{'system':16s} tau   cw    acc   cov   unabs leak  $/1k   p50  p95 | nogate cw acc cov | recall ece")
    for s, v in out["overall"].items():
        g, n = v["gated"], v["nogate"]; f2 = lambda x: "  -  " if x is None else f"{x:.3f}"
        print(f"{s:16s} {v['tau']:.2f} {f2(g['cw'])} {f2(g['acc'])} {f2(g['cov'])} {f2(g['unans_abstain'])} {f2(g['leak'])} {g['cost_per_1k']:.3f} {g['p50']:.2f} {g['p95']:.2f} | {f2(n['cw'])} {f2(n['acc'])} {f2(n['cov'])} | {v['recall']:.2f} {v['why']} sqlerr={v['sqlerr']}")

if __name__ == "__main__":
    main()
