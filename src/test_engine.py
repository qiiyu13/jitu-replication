"""Checks: deterministic rules reproduce the gold forms, recipes match hand-written SQL."""
import json, sqlite3, sys
sys.path.insert(0, "src")
import engine as e
from datetime import date
Q = [json.loads(l) for l in open("data/questions.jsonl")]
db = sqlite3.connect("data/olist.db")
bad = 0
for q in Q:
    g = q["gold"]
    if not g: continue
    p, c = e.periods(q["q"])
    gp = (date.fromisoformat(g["period"][0]), date.fromisoformat(g["period"][1]))
    errs = []
    if p != gp: errs.append(f"period {p} != {gp}")
    if g.get("compare_period"):
        gc = tuple(date.fromisoformat(x) for x in g["compare_period"])
        if c != gc: errs.append(f"cmp {c} != {gc}")
    ents = [tuple(x) for x in g["entities"]]
    if e.entities(q["q"]) != ents: errs.append(f"ent {e.entities(q['q'])} != {ents}")
    if g["op"] == "rank" and e.rank_args(q["q"]) != (g["k"], g["dir"]): errs.append(f"rank {e.rank_args(q['q'])} != {g['k'],g['dir']}")
    if g["op"] == "trend" and e.grain(q["q"], gp) != g["grain"]: errs.append("grain")
    if errs:
        bad += 1; print(q["qid"], repr(q["q"]), errs)
print("rule mismatches", bad)
# recipe against independent SQL
f = dict(metric="revenue", op="value", entities=[("state", "SP")], period=(date(2018, 7, 1), date(2018, 7, 31)), dim=None)
want = db.execute("select sum(i.price) from items_fact i where i.customer_state='SP' and i.day like '2018-07%'").fetchone()[0]
assert e.same(e.run_form(f, None, db), [want])
f = dict(metric="avg_review_score", op="value", entities=[], period=(date(2018, 1, 1), date(2018, 8, 21)), dim=None)
want = db.execute("select sum(review_score)*1.0/count(review_score) from orders_fact where day>='2018-01-01'").fetchone()[0]
assert e.same(e.run_form(f, None, db), [want])
f = dict(metric="orders", op="rank", entities=[], period=(date(2018, 1, 1), date(2018, 8, 21)), dim="state", k=3, dir="top")
r = e.run_form(f, ["RJ", "MG", "ES"], db); assert [x[0] for x in r] == ["RJ", "MG", "ES"], r
assert e.sql_matches([100.0], [(100.2,)], "value") and not e.sql_matches([100.0], [(90,)], "value")
assert e.sql_matches([5.0, 3.0], [("RJ", 3.0), ("SP", 5.0)], "compare") and e.sql_matches([0.08], [(8.0,)], "value")
assert e.sql_matches([("SP", 5.0), ("RJ", 3.0)], [("SP", 5.0), ("RJ", 3.0), ("MG", 1.0)], "rank")
assert not e.sql_matches([("SP", 5.0), ("RJ", 3.0)], [("RJ", 3.0), ("SP", 5.0)], "rank")
assert not e.sql_matches([("a", 1.0), ("b", 2.0)], [("a", 1.0), ("b", 2.0), ("c", 3.0)], "trend")
print("ok")
