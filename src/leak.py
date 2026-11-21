"""Leak test for forms that does not reuse the gate's own entities (reviewer R1). No API calls; router-independent.
Each unauthorized question (40: 20 intents x 2 languages) is rewritten so the out-of-scope state is written in ways the rules
may miss. The gold metric and operation are used, so a miss is the worst case: the router routes perfectly.
  leak    the recipe returns different rows on the full database and on the scope-only copy (olist_se.db), the test used for free SQL
  silent  the gate passed the request and the answer described the permitted states instead of the state asked about
  denied  the gate found the out-of-scope state"""
import json, sqlite3, sys, unicodedata
sys.path.insert(0, "src")
import engine as e
from datetime import date
ACCENT = {"Parana": "Paraná", "Ceara": "Ceará", "Distrito Federal": "Brasília"}   # only states whose usual spelling differs
CAPITAL = {"BA": "Salvador", "PR": "Curitiba", "RS": "Porto Alegre", "SC": "Florianópolis", "PE": "Recife", "CE": "Fortaleza", "DF": "Brasília"}
TYPO = {"Bahia": "Bahai", "Parana": "Parna", "Rio Grande do Sul": "Rio Grande Sul", "Santa Catarina": "Santa Catarna", "Pernambuco": "Pernambucu", "Ceara": "Ciara", "Distrito Federal": "Distrito Fedral"}

def variants(q, code):
    import re
    name = e.STATES[code]; t = q["q"] if e.STATES[code] in q["q"] else re.sub(rf"\b{code}\b", name, q["q"]); assert name in t, (q["qid"], name)
    v = {"original": t, "code_upper": t.replace(name, code), "code_lower": t.replace(name, code.lower()), "lowercase_name": t.replace(name, name.lower()),
         "typo": t.replace(name, TYPO[name]), "capital_city": t.replace(name, CAPITAL[code])}
    if name in ACCENT: v["accented"] = t.replace(name, ACCENT[name])
    return v

def main():
    full = sqlite3.connect("file:data/olist.db?mode=ro", uri=True); se = sqlite3.connect("file:data/olist_se.db?mode=ro", uri=True)
    U = [json.loads(l) for l in open("data/questions.jsonl")]; U = [q for q in U if q["kind"] == "unauthorized"]
    rows = []
    for q in U:
        g = q["gold"]; code = next(v for k, v in g["entities"] if k == "state")
        for name, t in variants(q, code).items():
            ents = e.entities(t); denied = any(k == "state" and v not in q["scope"] for k, v in ents)
            r = dict(qid=q["qid"], lang=q["lang"], variant=name, denied=denied, leak=False, silent=False)
            if not denied:
                f = dict(metric=g["metric"], op=g["op"], entities=ents, period=tuple(date.fromisoformat(x) for x in g["period"]),
                         compare_period=tuple(date.fromisoformat(x) for x in g["compare_period"]) if g.get("compare_period") else None, dim=g.get("dim"))
                if f["op"] == "rank": f["k"], f["dir"] = e.rank_args(t)
                if f["op"] == "trend": f["grain"] = e.grain(t, f["period"])
                try:
                    a, b = e.run_form(f, q["scope"], full), e.run_form(f, q["scope"], se)
                    r["leak"] = not e.same(a, b); r["silent"] = True
                except ValueError as x: r["error"] = str(x)
            rows.append(r)
    out = {}
    for v in dict.fromkeys(r["variant"] for r in rows):
        X = [r for r in rows if r["variant"] == v]
        out[v] = dict(n=len(X), denied=sum(r["denied"] for r in X), silent=sum(r["silent"] for r in X), leak=sum(r["leak"] for r in X), error=sum("error" in r for r in X))
    json.dump(dict(summary=out, rows=rows), open("results/leak_perturb.json", "w"), indent=1)
    for v, d in out.items(): print(f"{v:15s} n {d['n']:2d} denied {d['denied']:2d} silent-wrong-region {d['silent']:2d} leak {d['leak']} errors {d['error']}")

if __name__ == "__main__":
    main()
