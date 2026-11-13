"""Compare blind labels with gold forms and list every disagreement."""
import collections, csv, json, re
Q = {}
for f in ("data/questions.jsonl", "data/questions_confirm.jsonl"):
    for l in open(f):
        q = json.loads(l); Q.setdefault(q["qid"], q)
L = {}; bad = 0
for i in range(4):
    for line in open(f"audit/out_{i}.jsonl"):
        line = line.strip()
        if not line: continue
        try: x = json.loads(line); L[x["qid"]] = x
        except Exception: bad += 1
print("labels", len(L), "bad lines", bad, "unknown", sum(k not in Q for k in L))
rows = []; c = collections.Counter(); byf = collections.Counter(); ambig = odd = 0
for k, x in L.items():
    q = Q[k]; g = q["gold"]; diffs = []; odd += bool(x.get("odd")); ambig += bool(x.get("ambiguous"))
    if q["kind"] == "unanswerable":
        c["unans_total"] += 1
        if x.get("answerable"): diffs.append(("answerable", "False", True))
    else:
        c[q["kind"] + "_total"] += 1
        if not x.get("answerable"): diffs.append(("answerable", "True", x.get("reason")))
        else:
            if x.get("metric") != g["metric"]: diffs.append(("metric", g["metric"], x.get("metric")))
            if x.get("op") != g["op"]: diffs.append(("op", g["op"], x.get("op")))
            st = sorted(v for t, v in g["entities"] if t == "state"); ca = sorted(v for t, v in g["entities"] if t == "category")
            if sorted(x.get("states") or []) != st: diffs.append(("states", st, x.get("states")))
            if sorted(x.get("categories") or []) != ca: diffs.append(("categories", ca, x.get("categories")))
            if list(x.get("period") or []) != list(g["period"]): diffs.append(("period", g["period"], x.get("period")))
            if g.get("compare_period") and list(x.get("compare_period") or []) != list(g["compare_period"]): diffs.append(("compare_period", g["compare_period"], x.get("compare_period")))
            if g["op"] == "rank":
                for f in ("dim", "k", "dir"):
                    if x.get(f) != g.get(f): diffs.append((f, g.get(f), x.get(f)))
            if g["op"] == "trend" and x.get("grain") != g.get("grain"): diffs.append(("grain", g.get("grain"), x.get("grain")))
    for d in diffs: byf[d[0]] += 1; rows.append([k, q["split"], q["kind"], q["q"], d[0], d[1], d[2], x.get("ambiguous"), x.get("note", "")])
print(c, "agree questions", len(L) - len({r[0] for r in rows}), "of", len(L)); print(byf, "flag odd", odd, "ambiguous", ambig)
with open("audit/disagreements.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["qid", "split", "kind", "question", "field", "gold", "checker", "checker_ambiguous", "note"]); w.writerows(sorted(rows))
