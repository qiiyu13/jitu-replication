# Jitu — Reference Map for Skripsi Proposal

**Problem:** LLMs that write SQL themselves (Text-to-SQL) can return plausible but wrong numbers, can leak data, and are costly.
**Jitu's idea:** the zero-shot decision model Jev fills slots from a fixed metric catalog, deterministic SQL templates compute the answer, the system abstains when unsure, and permissions are checked before any query runs.

Status key: ✅ venue confirmed · 🟡 preprint (arXiv), not yet peer-reviewed · ⚠️ vendor-affiliated

---

## A. Background: Text-to-SQL is powerful but unreliable

1. **Liu, X., Shen, S., et al. (2024, rev. 2025).** *A Survey of Text-to-SQL in the Era of LLMs: Where are we, and where are we going?* arXiv:2408.05109. 🟡 (possibly also an IEEE journal, not confirmed)
   → Main survey of the field. Use it to define the Text-to-SQL problem and its open challenges.
2. **Li, J., et al. (2023).** *Can LLM Already Serve as a Database Interface? A Big Bench for Large-Scale Database Grounded Text-to-SQLs (BIRD).* NeurIPS 2023. ✅
   → The standard benchmark. It shows even strong LLMs fall well short of human accuracy on realistic databases.

## B. Core motivation: constrain the model, let an engine compute

3. **Rumiantsau, M., & Fokeev, I. (2026).** *Semantic Layers for Reliable LLM-Powered Data Analytics: A Paired Benchmark of Accuracy and Hallucination Across Three Frontier Models.* arXiv:2604.25149. 🟡⚠️ (first author works at Cube)
   → 100 retail questions. Adding a semantic layer raised accuracy by about 17–23 percentage points (e.g. 46.5% → 68.7%). Even then, a third of answers are still wrong, which is Jitu's motivation for abstaining.
4. **GROUND (2026).** *Reducing Hallucinations in LLM-Based Enterprise Analytics Through Governed Semantic Definitions.* arXiv:2608.26157. 🟡 (only fragments of the setup were read; the abstract and results were not)
   → Generates queries from approved semantic definitions instead of open-ended SQL, plus enforcement of row-level security. Supports Jitu's permission-check-before-query design.
5. **dbt Labs (2026).** *Semantic Layer vs. Text-to-SQL* (blog benchmark). https://docs.getdbt.com/blog/semantic-layer-vs-text-to-sql-2026 ⚠️
   → The LLM only picks metrics and dimensions; MetricFlow builds the SQL. "Tells you it can't answer… never returns invalid data." **The same core idea as Jitu** (the model picks, an engine computes), with a large LLM. 72.7% vs 64.5% on all 11 questions (Sonnet 4.6); 100% vs 62.5% on questions in scope. Only 11 questions, so supporting evidence only.

## C. Abstention and reliability (Jitu's τ gate)

6. **Lee, G., Chay, W., Cho, S., & Choi, E. (2024).** *TrustSQL: Benchmarking Text-to-SQL Reliability with Penalty-Based Scoring.* arXiv:2403.15879. 🟡
   → Defines answer-or-abstain with a penalty for wrong answers. No method consistently beat "abstain on everything". **Jitu borrows this scoring.**
7. **Lee, G., et al. (2024).** *Overview of the EHRSQL 2024 Shared Task on Reliable Text-to-SQL Modeling on Electronic Health Records.* ClinicalNLP Workshop @ NAACL 2024. arXiv:2405.06673. ✅
   → The Reliability Score; participating teams abstained using confidence thresholds. A direct precedent for Jitu's τ.
8. **Tian, S., Zhuo, K., et al. (2026).** *Boundary-Aware NL2SQL: Integrating Reliability through Hybrid Reward and Data Synthesis (BAR-SQL).* arXiv:2601.10318. 🟡
   → **Closest prior work.** Outputs SQL, a clarification or a refusal; templates seed its training data. Difference from Jitu: it still *generates SQL* with a large model.

## D. Ambiguity and clarification (Jitu's clarify chips)

9. **Dong, M., et al. (2025).** *PRACTIQ: A Practical Conversational Text-to-SQL Dataset with Ambiguous and Unanswerable Queries.* NAACL 2025. arXiv:2410.11076. ✅
   → Four ambiguous and four unanswerable question categories, with a clarification turn. Use them to design Jitu's test categories.
10. **Bhaskar, A., et al. (2023).** *Benchmarking and Improving Text-to-SQL Generation under Ambiguity (AmbiQT).* EMNLP 2023. arXiv:2310.13659. ✅
    → Shows that questions with two valid readings break standard decoders.

## E. Classifier and slot-filling foundation (Jitu's router)

11. **Chen, Q., Zhuo, Z., & Wang, W. (2019).** *BERT for Joint Intent Classification and Slot Filling.* arXiv:1902.10909. 🟡 (very widely cited)
    → Intent plus slots with one encoder: 98.6% intent accuracy on SNIPS. The basis of Jitu's tuple prediction.
12. **Lyu, Q., et al. (2020).** *Hybrid Ranking Network for Text-to-SQL (HydraNet).* arXiv:2008.04759. 🟡
    → Builds SQL from classified parts plus rules (89.2% execution accuracy on WikiSQL). Precedent for "classify the slots, assemble with rules".

## F. Generalization: where the operation set comes from

13. **Amar, R., Eagan, J., & Stasko, J. (2005).** *Low-Level Components of Analytic Activity in Information Visualization.* IEEE InfoVis 2005. ✅ (foundational, not recent)
    → Taxonomy of analytic tasks. Jitu's value/compare/rank/trend come from it, which makes the operation set general rather than tailored to one business.

## G. Local context (Indonesian)

14. **Multi-domain human-labelled Indonesian NL-to-SQL dataset.** *Pembangunan Multi-Domain Human-Labelled Dataset untuk Konversi Bahasa Alami ke SQL pada Bahasa Indonesia.* Jurnal Fasilkom, Vol. 16 No. 2, 2026 (Firlanda & Prasetya), DOI 10.37859/jf.v16i2.12020. ✅
    → 1,524 Indonesian questions over 40 databases. The baselines struggle, which shows a gap for Indonesian.
15. **Gemini 2.5 / Gemma 3 Indonesian Text-to-SQL evaluation (2026).** JESTEC special issue INCITEST 2025. https://jestec.taylors.edu.my/Special%20Issue%20INCITEST%202025/INCITEST2025_02.pdf ✅
    → 60 Indonesian analytical questions. Recent local evidence that LLMs are used for this task in Indonesia.

## H. Scale and look-alike options (Jitu's size experiment)

16. **Arora, G., Jain, S., & Merugu, S. (2024).** *Intent Detection in the Age of LLMs.* EMNLP 2024 Industry Track. arXiv:2410.01627. ✅
    → Controlled test of label-space size. LLM accuracy declines as labels grow, and out-of-scope detection degrades more. It doesn't measure label similarity.
17. **Repantis, V., Gawde, A., Singh, H., & Blackwell, J. (2026).** *How Many Tools Should an LLM Agent See? A Chance-Corrected Answer.* arXiv:2605.24660. 🟡
    → On 370 tools, about 7.4 tools on average reached 90.3% coverage, close to 50 tools at 90.8%. Supports a short shortlist. It doesn't test abstention or isolate confusability.
18. **Wang, Y., Liu, P., & Yang, X. (2025).** *LinkAlign: Scalable Schema Linking for Real-World Large-Scale Multi-Database Text-to-SQL.* EMNLP 2025. arXiv:2503.18596. ✅
    → DIN-SQL's score falls from 85.3 to 67.4 in large multi-database settings, and schema linking causes 68.3% of failures. It concerns schemas, not metric catalogs.
19. **MetaTool Benchmark (2023).** arXiv:2310.03128. 🟡
    → Evidence that LLMs get confused by similar tools.
20. **Tool-eval-bench issue #319.** https://github.com/SeraphimSerapis/tool-eval-bench/issues/319 ⚠️ (GitHub issue, not a paper)
    → States the confound Jitu tests: count and similarity are mixed in most published results. Use it to find primary papers, not as a citation. It reports accuracy falling from 92.4% at 15 tools to 78.2% at 640 (arXiv:2607.15593, not read).

## I. Confidence and asking (prior work for Jitu's clarify step)

21. **Stengel-Eskin, E., & Van Durme, B. (2023).** *Did You Mean...? Confidence-based Trade-offs in Semantic Parsing.* EMNLP 2023. arXiv:2303.16857. ✅
    → Low-confidence tokens trigger a question, using calibrated confidence. **Prior art for per-slot clarification, so Jitu can't claim that as new.**
22. **Calibrating LLMs for Text-to-SQL Parsing by Leveraging Sub-clause Frequencies (2025).** arXiv:2505.23804. 🟡
    → Raw LLM probabilities are badly miscalibrated for text-to-SQL, and post-hoc calibration helps. Supports calibrating the LLM baseline too.
23. **US Patent 11,741,307.** *System and method for learning new concepts from input utterances.*
    → Calibrated slot confidence, an unknown slot type, then a clarification prompt. Prior art, though not peer-reviewed. Read the claims before citing.

## J. Evidence about Jev

24. **Huang, J., et al. (2026).** *Can Jev Judge Radiology Reports? Evaluating a System One Model for Clinical Factuality.* arXiv:2609.27607. 🟡
    → Raw ECE of 0.1235, down to 0.0077 after isotonic calibration on a holdout set. Supports calibrating before setting τ.
25. **Jev in the Wild (2026).** arXiv:2609.30216. 🟡
    → 2,170 public GitHub projects use Jev. So Jev for routing isn't new by itself, and the novelty lies in this measured task.
26. **AI/ML API (2026).** *What Is Jev?* https://aimlapi.com/blog/what-is-jev ⚠️ (vendor blog)
    → On a 300-example Banking77 sample, Jev scored 78.3% against 85.7% for Claude Opus 5.5, with ECE 0.096. Warning only. It shows why Jitu needs an LLM form-filling baseline.

---

## Novelty check (2026-11-04)

This was a targeted web search, and most sources were read as summaries or abstracts, so "not found" doesn't prove "doesn't exist".

| Item | Status | Basis |
|---|---|---|
| AI fills form, engine computes | Not new | dbt / MetricFlow |
| Abstaining and clarifying | Not new | #6–#9, #21 |
| Per-slot confidence that asks about the unsure part | Not new | #21, #23 |
| Follow-ups and `drivers` | Not new | Slot carryover and contribution analysis are established |
| Jev as the form-filler | New application at most | No text-to-query study found, but see #25 |
| Size and similarity varied separately on metric catalogs | **Strongest candidate** | Not found. dbt's 11-question benchmark has no size test, and #20 names the confound |
| Indonesian-English benchmark for this task | **Likely new** | Two searches found none, and the ambiguous or unanswerable benchmarks found are English |

## Positioning (one paragraph for the lecturer)

Recent work agrees that LLMs writing SQL directly are unreliable for business numbers (BIRD; Liu et al. 2024). Constraining the model to a semantic catalog improves accuracy (Rumiantsau & Fokeev 2026; GROUND 2026), and reliable systems should abstain when unsure (TrustSQL; EHRSQL 2024; BAR-SQL 2026). Semantic-layer tools such as dbt already let a large LLM pick metrics while an engine builds the SQL, so that idea isn't new. What's less studied is how this routing fails: label-space and tool-selection studies show accuracy falls as options grow, but size and similarity are usually mixed together, and we found no such test on metric catalogs. **Jitu tests separately how catalog size and metric similarity affect confident-wrong answers when a metric catalog is routed by a zero-shot typed decision model (Jev, TypeSafe AI) versus an LLM, with calibrated abstention.** It also provides an Indonesian-English benchmark on public data. Deterministic recipes compute every answer, so routing is the only source of error being tested, and no data rows are exposed to the model.

## To verify before citing in the proposal

- Read the full text of #3, #4 and #8: the numbers above come from abstracts and blogs.
- Read #16–#19, #22, #23 and #25 in full, and confirm their authors and venues. Open arXiv:2607.15593 before using its figures.
- Run a proper literature search on the two novelty candidates before writing "to our knowledge".
- Confirm the venue of #1 (an IEEE TKDE listing is likely) and the full authors of #4 and #15.
- Get each DOI from Google Scholar or Semantic Scholar for the reference list format your campus requires (usually APA or IEEE).
