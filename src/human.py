"""Human-written Indonesian business questions (Google Form, 15 writers, closed 2026-11-20). Usage: human.py translate | run
Plan, fixed before any router call on these data:
  Questions  data/human/questions_raw.json, hashed in data/human/frozen.sha256 before any model call. All 105 kept, no edits.
  English    machine translation by a model outside the evaluated families (Qwen), one call per question, temperature 0.
             Used for the language-versus-translation contrast and for the agreement gate. MASSIVE goes en -> id (human);
             this set goes id -> en (machine), so the two directions bracket the translation effect.
  Routers    jev, clef, msd, haiku55, gpt4omini, gemini31fl, emb with the arm B setup of step2.py (no shortlist, qualifier rule),
             on the four 2x2 catalogs, both languages. No scope restriction: this set tests routing and abstention, not the gate.
  Gold       data/human/label_gold.csv: the first author labeled all 105 questions in two blinded passes and reconciled
             them; an independent data analyst labeled the same questions without seeing them. Sheets: recheck_A.csv /
             recheck_B.csv (intra-rater) and annotator_C/sheet_C.csv (inter-annotator), κ in §2.8.
  Thresholds the arm B stable thresholds fitted on the Olist calibration split, applied unchanged. No refit on this set."""
import hashlib, json, sys
sys.path.insert(0, "src")
from concurrent.futures import ThreadPoolExecutor as TP
import step2 as S, routers as R, orclient as o
MT = "qwen/qwen3.7-plus"; QF = "data/human/questions.json"

def translate():
    h = open("data/human/frozen.sha256").read().split()[0]
    assert hashlib.sha256(open("data/human/questions_raw.json", "rb").read()).hexdigest() == h, "raw set changed since freezing"
    Q = json.load(open("data/human/questions_raw.json"))
    def tr(q):
        p = ("Translate this Indonesian question into natural English. Keep its meaning, informality and any ambiguity; "
             "do not answer it, explain it or add anything. Reply with the English question only.\n\n" + q["q"])
        r = o.call("/v1/chat/completions", {"model": MT, "messages": [{"role": "user", "content": p}], "max_tokens": 200, "temperature": 0, "reasoning": {"enabled": False}})
        if "error" in r: raise SystemExit(f"translation failed on {q['qid']}: {r['error']}")
        return " ".join(r["resp"]["choices"][0]["message"]["content"].strip().strip('"').split())
    with TP(8) as ex: EN = list(ex.map(tr, Q))
    out = []
    for q, en in zip(Q, EN):
        for lang, text in (("id", q["q"]), ("en", en)):
            out.append(dict(qid=f"{q['qid']}-{lang}", intent=q["qid"], writer=q["writer"], lang=lang, q=text, scope=None, kind="human", prompted_unanswerable=q["prompted_unanswerable"]))
    json.dump(out, open(QF, "w"), ensure_ascii=False, indent=0); print(len(out), "questions; spent", o.spent())

def run():
    Q = json.load(open(QF)); S.LIMIT = 3.5
    jobs = [("b", s, c, q) for s in [*R.DECISION, *R.LLM, "emb"] for c in S.CATS for q in Q]
    print(len(jobs), "jobs, spent before", o.spent(), flush=True)
    with S.TP(12) as ex: P = list(ex.map(S.form_job, jobs))
    errs = sum(1 for p in P for v in (p.get("slots") or {}).values() if v.get("err"))
    json.dump(P, open("results/human_runs.json", "w")); print("done, errors", errs, "spent", o.spent())

if __name__ == "__main__":
    {"translate": translate, "run": run}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: print(__doc__))()
