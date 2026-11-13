# Jitu — Spec v0.4

**Paper title:** Decision Models versus Large Language Models for Catalog Routing with Abstention on Indonesian–English Text

Catalog-Anchored Routing with Abstention (CARA).
**AI fills in a form; the computer follows a recipe written in advance.**

**Priority: accuracy.** A wrong answer is worse than no answer.
Primary metric: confident-wrong rate (answered and wrong). Coverage comes second.

---

## 0. Scope and limits (batasan masalah)

**Real limits.** These come from the design, not from v1 choices:
1. **The data must exist** at the asked grain and within the asked range. Coarser grains can be built from finer ones (day into week), never the reverse.
2. **Every computation is written in advance:** a recipe in the registry (§1.1) or a formula in the catalog (§5). Nothing is invented at question time.
3. **No causal "why".** The `drivers` recipe reports *what changed and by how much*, not *why*.
4. **Correctness depends mainly on routing accuracy.** Recipes are deterministic, so most errors come from a wrong form. Date rules, entity matching and the catalog definitions can also be wrong, so each is tested.

**v1 scope choices.** These can be lifted later (future work):
- one metric per question (a multi-metric form is a small extension);
- recipes: `value`, `compare`, `rank`, `trend`, `drivers` (anomaly and simple-forecast recipes fit the same registry);
- no record lookups: a privacy policy, not a technical limit;
- structured data only (text could become a metric through offline classification into catalog categories).

---

## 1. Operations and date grammar

### 1.1 Operation set

Taken from Amar, Eagan & Stasko (2005), "Low-level components of analytic activity", not from our own wishlist.

| Op | Amar task | Question shape | Output |
|---|---|---|---|
| `value` | Retrieve Value | "revenue store X last month" | one number |
| `compare` | Compute Derived Value | "X vs Y", "this month vs last month" | both values + absolute diff + % change |
| `rank` | Find Extremum, Sort | "top 3 stores by orders this week" | ordered list (k ≤ 10) |
| `trend` | Characterize Distribution, Determine Range | "daily revenue since Aug" | series at day / week / month grain |
| `drivers` | Compute Derived Value (decomposition) | "what drove the revenue drop at store X?" | change split into factor and dimension contributions (§1.8) |

**Recipes live in a registry.** Each operation is one recipe with:
- a signature: the slots it needs, and the metric time types it accepts;
- a deterministic procedure: an SQL template, or SQL plus a small computation;
- an output shape;
- its own tests.

Adding an operation means adding a recipe and its tests. The router and the rest of the engine don't change.

**Out of scope for v1. Abstain with an "out of scope" reply:** anomalies, forecasts, correlation, clustering, causal "why". Anomalies and forecasts are planned as future recipes.
Filtering is not an operation; the entity and period slots already cover it.

### 1.2 Slots

| Slot | Required | Values |
|---|---|---|
| `metric` | always | exactly one catalog metric |
| `entity` | optional | 0..n catalog entities; none = total over everything the user may see |
| `period` | depends on the metric (below) | resolved `[start, end]` range (§1.3) |
| `op` | always | a recipe from the registry: `value`, `compare`, `rank`, `trend`, `drivers` |
| `compare_to` | `compare`, `drivers` | a second period or second entity; for `drivers` it defaults to the previous period of the same length (§1.4 rule 3) |
| `k`, `dir` | `rank` only | k defaults to 1 and is capped at 10; `dir` is top or bottom |
| `grain` | `trend` only | day / week / month; default picked from period length |

**Time is a property of the metric, declared in the catalog.** It is not a slot every question must fill.

| Catalog `time` | Example metric | If the question has no date |
|---|---|---|
| `series` | revenue, orders, patient visits | use the catalog's `default_period` (e.g. `month_to_date`) and **state it in the answer** ("Orders · Store North · 1–12 Sep 2026") |
| `snapshot` | current stock, headcount, open tickets | use the latest snapshot and state its date ("as of 12 Sep") |
| `none` | number of beds per ward, store floor area | no period at all; a date in the question is ignored and mentioned ("no time dimension for this metric") |

- `trend` and period-vs-period `compare` need a `series` metric. For other metrics, abstain with "this metric has no history".
- A silent default is never allowed. The resolved period always appears in the answer, so a wrong default is visible at a glance.

### 1.3 Date grammar

Dates are found and resolved **deterministically by rules, never by the model**. Pattern rules find the date words in the question, and calendar rules turn them into a range.

Three dates are involved:
- `today`: the reference date, i.e. the current date (fixed per test case in the benchmark).
- `fresh`: the last day that has data loaded.
- `end`: the last day of the period the user asked for.

The period end is clipped to `min(end, fresh)`.

| Phrase (EN / ID) | Resolves to |
|---|---|
| today / hari ini | `[today, today]`. If `today > fresh`, reply "data not ready, latest is `fresh`" |
| yesterday / kemarin | `[today-1, today-1]` |
| this week / minggu ini | from Monday of this week to `fresh` |
| last week / minggu lalu | Monday to Sunday of the previous week |
| this month / bulan ini | from the 1st to `fresh` |
| last month / bulan lalu | the whole previous calendar month |
| this year, YTD / tahun ini | from Jan 1 to `fresh` |
| last N days / N hari terakhir | the N full days ending at `fresh` |
| since Aug / sejak Agustus | from Aug 1 to `fresh` |
| 13 Sep, 13 Sept, 13/9 | that single day |
| 1–15 Sep | that explicit range |

**Resolution rules**
1. **Missing year:** use the most recent occurrence on or before `today`.
2. **Numeric dates are day/month** ("13/9" = 13 September). If both parts are ≤ 12 and the question is in English, ask for clarification.
3. **Weeks start on Monday** (ISO 8601).
4. **Partial periods:** if the period was clipped, the answer states the period actually covered ("1–12 Sep", not "September").
5. **Future dates:** never answer with 0. Reply "data not ready".

### 1.4 Accuracy rules for every operation

1. **Ratio metrics** (average ticket, conversion rate) are computed as `sum(numerator) / sum(denominator)` over the period. Averaging the daily ratios gives a wrong number.
2. **No rows means "no data", not 0.** Zero is shown only when the data is present and the value is zero.
3. **Fair comparison by default:** for a partial period, compare against the same span of the previous period. So "this month vs last month" on 12 Sep compares 1–12 Sep with 1–12 Aug, not with all of August.
4. **The answer repeats the resolved tuple** ("Revenue · Store X · 1–12 Sep 2026"), so the user can spot a misread at a glance.
5. **Ties in `rank`** are all shown at the cut-off; the list is never silently cut through a tie.

### 1.5 Worked examples (reference date 2026-09-13, data fresh through 2026-09-12)

| Question | op | metric | entity | period | extra |
|---|---|---|---|---|---|
| revenue store A kemarin | value | revenue | A | 09-12..09-12 | |
| orders this month vs last month | compare | orders | all | 09-01..09-12 | compare_to 08-01..08-12 |
| top 3 stores by revenue minggu lalu | rank | revenue | all | 08-31..09-06 | k=3, dir=top |
| daily revenue store B since Aug | trend | revenue | B | 08-01..09-12 | grain=day |
| revenue hari ini | value | revenue | all | 09-13 | above `fresh`, so "data not ready, latest 12 Sep" |
| why did store A drop this month? | drivers | revenue (catalog default for "drop") | A | 09-01..09-12 | compare_to 08-01..08-12; reports what changed, not causes |
| and last week? (asked after row 1) | value (inherited) | revenue (inherited) | A (inherited) | 08-31..09-06 | follow-up, §1.7 |
| will revenue go up next month? | none | | | | forecast, out of scope: abstain |
| revenue 3/4 | | | | | ambiguous day/month in English, clarify |

---

## 1.6 Router: Jev

- **Jev** (TypeSafe AI, `typesafe/jev-1.14` in the experiment, via the OpenRouter Decisions API) is a zero-shot decision model. Given a state (text) and a typed question, it returns a typed choice with a probability and a confidence score.
- One typed question per slot (metric, entity, op, plus rank/trend extras). The choices are the catalog labels plus `none_of_these`.
- **What Jev sees:** the question text and the catalog labels. It never sees data rows or numbers.
- **What Jev never does:** resolve dates (§1.3 rules do that), write SQL, or compute anything.
- **τ gate:** use Jev's confidence per slot; the answer goes out only if every required slot is ≥ τ. Raw confidence isn't used directly: it's calibrated first, and τ is fitted on held-out data (§7).
- **Deterministic matcher first.** Exact or alias matches skip Jev, which saves calls and cost.
- **Constraints:**
  - It's an API, so there's a cost and latency per call, and the question text leaves the server.
  - Jev can't be fine-tuned.
  - TypeSafe's terms **forbid training a model that imitates Jev's outputs**, so never distill Jev into a local model. Labels collected from users' clarify-chip clicks are gold labels and are fine to use.
- **Pluggable:** the router interface also takes the rules-only and LLM baselines used in the comparison.

## 1.7 Follow-ups: form inheritance

"And last week?" reuses the previous form and changes only what the new question changes. This is deterministic; there is no AI memory.

- **The session keeps the last *answered* form** (not a denied or abstained one), for 15 minutes.
- **A question is a follow-up when:** no metric is found (the matcher finds none and Jev's metric slot is `none_of_these` or below τ), at least one other slot *is* found (a period, an entity, or an operation cue), and a previous form exists. Cues such as "and / dan / kalau / how about / bagaimana dengan" strengthen the signal.
- **New form = previous form, with the found slots overridden.** The operation is inherited unless a cue changes it ("vs" means `compare`, "top" means `rank`).
- **The answer shows the full form and marks what changed:** "Revenue · Store A · **31 Aug–6 Sep** (changed)". If the user actually meant a new topic, they see it immediately.
- **The scope check runs again** on every inherited form.
- **Chains work naturally,** because each follow-up becomes the new last form. There is no deeper history.
- **No previous form →** handle it as a normal question: clarify or abstain.
- **Metric:** follow-up accuracy, measured on paired questions in the test set.

## 1.8 `drivers`: what drove the change

This is a deterministic decomposition. It says **what changed and by how much, not why.**

Inputs: a metric that declares `decompose` in the catalog, plus entity, period and `compare_to` (by default the previous period of the same length).

**(a) Factor split**, for a metric declared as a product, e.g. `revenue = transactions × avg_ticket`.
- Two factors use the midpoint (Shapley) split, which adds up exactly:
  `Δ(A·B) = ΔA·(B₀+B₁)/2 + ΔB·(A₀+A₁)/2`
- Three or four factors use the exact Shapley value over factor orderings (at most 24).

**(b) Dimension breakdown**, for an additive metric over a dimension declared in `dims` (outlet, service category):
- Δtotal = Σ Δchild.
- Show the top 3 movers by |Δ| plus "others".

**Output example:** "Revenue −12.4M (−18%) vs 1–12 Aug. Transactions −15% → −10.1M; avg ticket −3% → −2.3M. Top movers: Store North −6.0M, Store East −3.1M, others −3.3M."

**Accuracy checks:**
- Contributions must add up exactly to Δ. This is checked on every answer; if the check fails, abstain.
- The answer is labelled "what changed", never "why".

## 2. Clarify chips

When Jitu isn't sure, it offers 2–3 one-click choices instead of guessing or making the user re-type.

### 2.1 When to clarify

Clarify a slot when **any** of these holds:
1. Its top confidence is below τ.
2. The top two candidates are too close: `p1 − p2 < δ`. This catches "Wahidin" vs "Wahid Hasyim".
3. Jev's top choice is `none_of_these`, but some catalog candidate still has `p ≥ floor`.
4. The date rules flag it as ambiguous (e.g. "3/4" in English).

τ and δ are chosen from data (§7). `floor` is the minimum probability a candidate needs to be shown, default 0.10.

### 2.2 What to show

- **One slot at a time:** the least confident one first. Slots that were already confident stay fixed.
- **At most 3 chips**, and only candidates with `p ≥ floor`. Never pad the list with nonsense options.
- **Always add a "None of these" chip.** Clicking it means abstain, and the question is logged as a catalog gap.
- **Chips are filtered by the user's permission scope before they're shown** (§3). Out-of-scope entities never appear, not even as a chip.
- **Each chip has a short disambiguator**, so look-alike options can be told apart:
  - metric: its one-line definition, e.g. "Revenue: gross, before discount"
  - entity: a distinguishing attribute, e.g. "Wahidin (Semarang)"
  - date: the full date, e.g. "3 April 2026" / "4 March 2026"
- **Repeat what's already understood**, so the user sees the context:
  > "Haircut count · 13 Sep 2026 · which outlet?" `[Wahidin (Semarang)]` `[Wahid Hasyim (Jakarta)]` `[None of these]`

### 2.3 After a click

- The chosen value is fixed as confirmed by the user (confidence 1.0). **Jev is not called again** for that slot.
- If another slot is still uncertain, show the next chips. **Allow at most 2 clarify rounds**; after that, abstain with "Couldn't resolve. Try rephrasing."
- If no candidate passes `floor`, show no chips. Abstain with "Not in catalog" and 2–3 example questions Jitu *can* answer.

### 2.4 Logging (feeds §4 and §7)

Log the question, the slot, the candidates shown with their probabilities, the chip clicked (or none), and the number of rounds.
A user's click is a **human gold label**, not a Jev output, so it can be used for evaluation and tuning τ (§1.6).

### 2.5 Metrics

| Metric | Meaning |
|---|---|
| Clarify rate | share of questions that needed chips |
| Top-3 hit rate | the gold answer was among the chips shown (cf. top-2 accuracy in template-based QA) |
| Resolution rate | a chip was clicked rather than "None of these" or giving up |
| Rounds to answer | average number of clarify rounds |
| Confident-wrong rate after clarify | errors that remain after the user confirmed a choice; should be ~0 |

## 3. Scope check before routing

Entities are found by rules first. If a state in the question is outside the user's scope, the request is denied **before any text leaves the server**. Every recipe also adds the scope as a SQL filter, so a misread entity can only reach permitted rows.

Leak rate on free SQL is measured differentially: the same query runs on the full database and on a scope-only copy, and a difference means out-of-scope data reached the answer.

## 4. Log every outcome

Every run writes `results/preds_<split>.jsonl`: system, catalog, question id, each slot's choice, confidence, cost, latency and served model. `results/scored_<split>.jsonl` adds the outcome. API responses are cached in `results/cache.sqlite`, keyed by the full request, so rescoring costs nothing.

## 5. Catalog: format and speed at scale

"Fast" means two things: **routing** stays fast and accurate as the catalog grows, and **queries** stay fast as the data grows.

### 5.1 Format

YAML, one file per domain, versioned. **Entities are not listed in YAML.** They're read from the database's dimension tables, so thousands of stores or clinics cost nothing extra to write.

```yaml
version: 2026-11-04
group: sales                 # used for two-step routing (§5.3)
metrics:
  revenue:
    label: Revenue
    aliases: [omzet, pendapatan, sales]
    definition: "Gross revenue before discount"
    unit: IDR
    time: series             # series | snapshot | none (§1.2)
    default_period: month_to_date
    agg: sum
    source: {table: daily_outlet_revenue, column: revenue, date: day, entity: outlet_id}
    dims: [outlet, service_category]          # allowed breakdowns for rank / drivers
    decompose: {product: [transactions, avg_ticket]}
  transactions:
    label: Transactions
    aliases: [transaksi, jumlah transaksi]
    agg: sum
    time: series
    source: {table: daily_outlet_revenue, column: tx_count, date: day, entity: outlet_id}
  avg_ticket:
    label: Average ticket
    aliases: [rata-rata transaksi, basket size]
    formula: revenue / transactions           # a ratio: sum/sum (§1.4 rule 1)
    time: series
entities:
  outlet:
    source: {table: outlets, id: id, label: name}
    aliases_from: {table: outlet_aliases, column: alias}
    attributes: [city, region]                # disambiguators for chips (§2.2)
    scope_key: region                         # used by the permission check (§3)
```

### 5.2 Compile at load time and fail fast

When the catalog loads, before any question is answered:
- **Validate:** every source table and column exists; formula references exist; formulas have no cycles; `decompose` factors really multiply to the metric; recipes are compatible with each metric's time type.
- **Alias collisions** inside a slot are reported. They become chip disambiguators, or they're fixed in the catalog.
- **Compile:** one parameterized SQL template per (metric, recipe) pair, prepared once.
- **Build indexes:** an exact alias map and a trigram index (§5.3).
- **Hash the catalog version.** The hash keys the cache, and every log entry records it.

### 5.3 Routing at scale

| Technique | What it does | Why it scales |
|---|---|---|
| Exact alias map | normalized text (lowercase, accents stripped, ID/EN stopwords removed) → id | O(1); most questions never call Jev |
| Trigram fuzzy index | handles typos and short forms ("whdn" → Wahidin) | sub-millisecond, even for thousands of entries |
| **Shortlist** | Jev only ever sees **≤ 10 candidates per slot**, ranked by lexical score | Jev's cost and accuracy depend on the shortlist, not on catalog size |
| Two-step groups | if the shortlist is spread thinly across many groups: ask Jev for the group first (≤ 8), then the metric within it | keeps every choice list small |
| Parallel slot calls | the metric, entity and op questions are independent, so they're sent at the same time | latency ≈ one Jev call |
| Entities never listed in full | resolved through the index; Jev chooses only among the top ≤ 5 fuzzy candidates | 1,000+ entities cost the same as 10 |
| Cache | (normalized question, catalog version) → form | repeated questions are instant and free |

A shortlist miss (the gold answer isn't among the candidates) is logged **separately** from a Jev error, so each one can be fixed in the right place.

### 5.4 Queries at scale

- Source tables are **pre-aggregated at the catalog's grain** (daily per entity), with an index on `(entity_id, day)`. Month-grain rollups become materialized views only if they're needed.
- Ratio and derived metrics come from base sums in **one scan**.
- A read-only connection, parameterized queries only, a statement timeout (5 s) and a row cap.

### 5.5 Latency budget

These are targets to measure, not claims:

| Step | Target |
|---|---|
| Matcher and indexes | < 10 ms |
| Jev path | ≈ one API call (parallel) |
| SQL on pre-aggregated tables | < 200 ms |

### 5.6 Experiment: catalog size

This is the main novelty candidate (§8.1). Published work usually grows the option list and its similarity together, so their effects can't be separated. Jitu varies them **separately**.

| Factor | Levels |
|---|---|
| Catalog size | 10, 50, 200 metrics |
| Similarity | **distinct:** no look-alikes · **look-alike:** half the catalog is near-duplicates of other metrics |

That gives **3 × 2 = 6 metric catalogs**. Run two comparisons:
1. **Size effect:** grow the catalog at a fixed similarity level.
2. **Similarity effect:** switch between distinct and look-alike at a fixed size.

Rules:
- **Same questions in every catalog.** Every gold metric appears in the smallest catalog, so only the catalog changes.
- **Look-alikes must be real.** Each is a computable metric with its own recipe, such as gross / net / after-tax variants, so the gold answer stays well defined.
- **Define similarity before running.** A look-alike differs from its partner by one qualifier. Report a label-similarity score for each catalog to show the two levels really differ.
- **Fix the entity count while metrics vary.** Then repeat the design for entities: 10, 100, 1,000, distinct vs look-alike names (Store North / Store Northgate), with the metric catalog fixed.
- **Report the true ceiling.** If the schema can't supply 200 distinct metrics, stop at the largest honest size and say so. Don't pad with meaningless metrics.

Measure:
- accuracy per slot;
- shortlist recall@10;
- clarify rate;
- confident-wrong rate;
- abstain rate on unanswerable questions;
- latency at p50 / p95;
- router calls per question.

Since the router sees at most 10 candidates, a size effect can come from the shortlist or from the router. Report them separately: shortlist recall@10, then router accuracy given that gold was in the shortlist.

---

## 6. Engine / catalog separation

`src/engine.py` holds date rules, entity matching, the gate and recipes, with no metric-specific logic. `src/catalog.py` holds metrics as data. A new domain needs a new catalog and database; the engine does not change.

---

## 7. τ from data

Reported ECE for raw Jev confidence ranges from about 0.03 to 0.25 and changes by task, while calibration can reduce it sharply. So raw confidence can't set τ, and calibration has to be checked on this task.

1. **Split the labelled questions:** design, calibration, test. Test questions are written by other people and stay untouched until τ is frozen.
2. **Calibrate per router and per slot type** on the calibration split, using human gold labels. Use isotonic regression. If the split is too small for it, use temperature scaling and report that.
3. **Report ECE and a reliability diagram,** raw and calibrated, for each slot type.
4. **Set the target first.** Fix the maximum confident-wrong rate before looking at test data.
5. **Pick τ** as the lowest value meeting that target on the calibration split, and choose δ the same way.
6. **Freeze τ and δ,** then run the test split once.
7. **Recalibrate** when the catalog's domain, the catalog version or the Jev version changes. Measure the loss from carrying τ across domains as well.

Calibration fits a small map from confidence to human-labelled correctness. It doesn't train a model to imitate Jev, but confirm this fits the permission from TypeSafe before relying on it.

---

## 8. Evaluation design

Results are in `results/`.

### 8.1 Research questions

- **RQ1. Does the form help?** Compare an LLM writing SQL with an LLM filling the form.
- **RQ2. Is Jev better for this job?** Compare an LLM filling the form with Jitu.
- **RQ3. What breaks routing?** Measure how catalog size and metric similarity each affect confident-wrong answers (§5.6).

**Proposed contribution:**

> We test separately how catalog size and metric similarity affect confident-wrong answers when a metric catalog is routed by a typed decision model versus an LLM, and we release an Indonesian-English benchmark.

Don't write "first" or "novel". Use "to our knowledge" at most, after a full literature check. Form-filling, abstaining, per-slot clarification and `drivers` are all prior work, so none of them is claimed as new. See `REFERENCES.md`.

### 8.2 Systems (as run, v0.4)

| Group | Systems |
|---|---|
| Rules only | Alias matcher and keyword cues, no AI |
| Decision model fills form | `typesafe/jev-1.14`, `cloudflare/clef`, `microsoft/microsoft-decision-1` |
| LLM fills form | `openai/gpt-4o-mini`, `anthropic/claude-haiku-5.5`, `google/gemini-3.1-flash-lite` |
| LLM writes SQL | The same three LLMs, once (SQL does not use the catalog) |

`cloudflare/clairic` was requested but returned "No endpoints found" on 2026-11-06, so `cloudflare/clef` replaced it. Stronger LLMs were left out because the API key limit was $2.

**Metric definitions.** Confident-wrong rate = wrong answers ÷ answers given (main). Accuracy = correct ÷ answerable. Coverage = answers ÷ allowed questions (answerable + unanswerable). Leak rate = answers exposing out-of-scope data ÷ unauthorised questions (must be 0). Cost = $ per 1,000 questions. Latency = median and p95 of the slowest parallel slot call.

**Changes from the design above, decided on the calibration split or from data limits:**
- Catalog sizes are 16, 32, 48, not 10, 50, 200: Olist supports about 48 honest distinct metrics (§5.6 ceiling rule). Eight gold metrics appear in all six catalogs.
- Shortlist is 20, not 10: at 10, recall fell to 74% at size 48.
- The exact-alias shortcut is off, so every question reaches the router.
- Calibration and τ work at answer level (lowest slot confidence), not per slot. Target: confident-wrong ≤ 5% on calibration.
- LLM confidence is self-reported, because logprobs came back only from OpenAI models.
- Entity scaling, `drivers`, follow-ups and clarify rounds are not evaluated. Second domain deferred.
- Reference date 2018-08-22, data through 2018-08-21. Currency is BRL.

### 8.3 Fairness rules

- Both form systems use the same catalog, shortlist, recipes, date rules, authorization and clarify logic.
- Each AI system gets its own calibration and its own τ through §7. Fix its confidence source in advance (logprobs or self-report). Otherwise, an LLM with no abstain rule looks worse for an unfair reason.
- Pin every model version, run on the same questions, and cache responses.
- A loss for Jev is a valid result, so report it. On one 300-question blog test of the 77-intent Banking77 set, Jev scored 78.3% against 85.7% for Claude Opus 5.5.

### 8.4 Statistics

- Systems answer the same questions, so use paired tests (McNemar) and report bootstrap confidence intervals.
- Rates near zero need many questions. Zero errors in *n* questions only shows a 95% upper bound of about 3/*n*, so 300 questions can't show a rate below about 1%.

## 9. Exploratory extensions (2026-11-06)

`src/extensions.py`, results in `results/extensions.json`. No API calls. These are extra looks at the test split after the frozen run, so they are exploratory and need fresh questions before being claimed as findings.

1. **Clarify:** simulated user, frozen τ, chip rules from §2.2–2.3 (floor 0.10, 3 chips, 2 rounds). Decision models only, because LLMs gave no probabilities. A perfect user is an upper bound; a 10% wrong-click user is the sensitivity check.
2. **Trade-off:** risk-coverage curves on calibration.
3. **Per-slot gates:** one threshold each for metric, op and dim, grid-fitted on calibration.
