# Replication package

Code, question sets and raw router outputs for "Decision Models versus Large Language Models for Catalog Routing with Abstention on Indonesian–English Text".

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
