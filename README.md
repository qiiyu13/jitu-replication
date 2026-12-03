# Replication package

Code, question sets and raw router outputs for "Do Catalog-Routing Evaluations Transfer? Decision Models and Large Language Models on Composed and Human-Written Indonesian–English Questions".

## Data

The Olist data is not redistributed here. Download the Brazilian E-Commerce Public Dataset by Olist from Kaggle, check its licence, and unzip the CSV files into `data/olist/`.

## Run

Put an OpenRouter key in `~/.config/jitu/openrouter.key`, then from this folder:

    python3 src/build_db.py
    python3 src/test_engine.py
    python3 src/run.py cal
    python3 src/analyze.py cal
    python3 src/run.py test
    python3 src/analyze.py test
    python3 src/stats.py
    python3 src/stats_intent.py
    python3 src/extensions.py
    python3 src/confirm.py
    python3 src/posthoc.py
    for p in b_test b_cal sql partner a_test; do python3 src/step2.py $p; done
    python3 src/step2_score.py
    python3 src/massive.py build; python3 src/massive.py cal; python3 src/massive.py test; python3 src/massive.py score

The MASSIVE confirmation needs `data/massive/1.1/data/en-US.jsonl` and `id-ID.jsonl` from the MASSIVE 1.1 archive (Amazon, CC BY 4.0). `data/massive/sample.json` holds the sampled utterances and catalogs; its hash and that of `src/massive.py` at freeze time are in `results/massive_frozen.sha256`.

`analyze.py` also needs `data/olist_se.db`, a scope-only copy of `orders_fact` and `items_fact` filtered to the states SP, RJ, MG and ES. Make it from the full database:

    sqlite3 data/olist.db <<'SQL'
    ATTACH 'data/olist_se.db' AS se;
    CREATE TABLE se.orders_fact AS SELECT * FROM orders_fact WHERE customer_state IN ('SP','RJ','MG','ES');
    CREATE TABLE se.items_fact AS SELECT * FROM items_fact WHERE customer_state IN ('SP','RJ','MG','ES');
    SQL

`data/questions_review.csv` and `data/questions_confirm_review.csv` hold the label-review sheets. No API key is included; `orclient.py` reads it from `~/.config/jitu/openrouter.key`.

Hosted models can change, so a rerun may not match `results/` exactly. Every saved result here came from the run reported in the paper. `results/frozen.sha256` holds the hashes of the thresholds, questions and router code frozen before the test split.

Question sets were composed from phrase banks written by an LLM. See the paper's limitations.

## Revision (v1.1.0)

Added for the first round of review. The v1.0.0 files are unchanged.

    python3 src/revision.py          # shared verdict rule, expectations, AUROC, similarity, size at fixed similarity -> results/revision.json
    python3 src/leak.py              # rule-independent leak test (no API calls) -> results/leak_perturb.json
    python3 src/redraw.py run        # catalog redraws, follow-up setup -> results/s2_redraw.json
    python3 src/redraw.py score      # -> results/redraw.json
    python3 src/human.py translate   # English machine translation of the human-written questions -> data/human/questions.json
    python3 src/human.py run         # all routers on the human-written questions -> results/human_runs.json
    python3 src/human_score.py       # -> results/human.json

`data/human/questions_raw.json` holds the 105 questions written in Indonesian by 15 people through an online form (`data/human/make_form.gs`), with anonymous writer ids. Its hash, taken before any model call, is in `data/human/frozen.sha256`. The raw form export is not included, because it carries submission timestamps. English versions were translated by Qwen 3.7 Plus.

Gold labels have two independent sources. The first author labeled all 105 questions in two blinded passes (`data/human/recheck_A.csv`, `data/human/recheck_B.csv`), reconciled to `data/human/label_first_author.csv` by `data/human/recheck.py merge data/human/recheck_A.csv data/human/recheck_B.csv data/human/reconcile_passes.csv data/human/label_first_author.csv`. An independent data analyst, not an author of the study, then labeled the same questions without seeing that set (`data/human/annotator_C/sheet_C.csv`). The two were reconciled to the final gold in `data/human/label_gold.csv` with `python3 data/human/recheck.py merge data/human/label_first_author.csv data/human/annotator_C/sheet_C.csv data/human/reconcile_final.csv data/human/label_gold.csv`. Agreement is reported in Section 2.8 as author-versus-analyst answerability kappa = 0.84. The first author's two passes agree at kappa = 0.93; that intra-rater check is reproducible from the shipped sheets but is not reported in the paper. Run `python3 data/human/recheck.py score data/human/label_first_author.csv data/human/annotator_C/sheet_C.csv` to reproduce the former.

## Revision, second round (v1.2.1)

Added for the second round of review. Earlier files are unchanged. No new model calls were made.

    python3 src/round2.py demo       # self-check
    python3 src/round2.py            # -> results/round2.json

`src/round2.py` compares the composed test questions with the human-written questions on the distinct-48 catalog of the follow-up setup. It profiles the answerable questions of each set (length, stated period, two-part questions, catalog labels or aliases in the text, colloquial markers from a fixed list, gold metrics and operations), rescores the composed questions by the rule used for the human-written set, reweights composed accuracy to the human-written mix of operations and of metrics, and scores the human-written questions that ask one thing and whose metric, operation and dimension also occur in the composed set. It reruns the clarification simulation of `src/extensions.py` on the human-written questions for the three decision models (simulated user, no model call). It also reports the API cost and latency of one routing pass and of the agreement gate (translation plus a second pass) from the logged calls. The translation calls are logged only in the call cache, which is not part of this package, so without `results/cache.sqlite` the script keeps the translation cost stored in `results/round2.json`. Version 1.2.1 adds the clarification simulation to v1.2.0; nothing else changed.

## Revision, second round (v1.2.2)

Corrects the provenance and values of the human-written gold labels. A model-drafted label file (`label_model.csv` in v1.2.1) had been scored as if it were the authors' reconciled gold. It has been removed. The gold is now `data/human/label_gold.csv`, built from the first author's two blinded passes and an independent data analyst's labels, as described above, with 31 of 105 questions answerable (v1.2.1 reported 26). `results/human.json` and `results/round2.json` were rescored from the logged runs; no new model calls were made. `label_authors.csv` and `annotator_C_ai/` are gone. The manuscript's Section 2.8 reports author-analyst agreement (kappa = 0.84) and the intra-rater check (kappa = 0.93); its human-set numbers, Tables 8-10, abstract and conclusion were updated. Conclusions are unchanged.
