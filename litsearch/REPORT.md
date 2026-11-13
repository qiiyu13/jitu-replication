# Literature search log, 2026-11-06

**Question:** has any study varied option count and option similarity separately, especially on metric catalogs? Is there an Indonesian-English benchmark with unanswerable questions?

**Method:** 19 queries in `search.py`, run on arXiv and OpenAlex, then the six failed arXiv queries retried. Results are in `hits.csv` (570 unique records). Four extended web searches were added. Screening was by keyword filter plus reading titles and abstracts or search summaries, not full text. One screener only, so this is a targeted search, not a systematic review.

**Findings**

| Source | Relevance | Status for our claim |
|---|---|---|
| Arora et al. 2024, Intent Detection in the Age of LLMs | Varies intent scope and label count as separate factors | **Partial precedent.** Must be acknowledged. Scope is label breadth, not look-alike similarity |
| arXiv 2402.17256, Beyond the Known | More intents cause more label confusion | Count only |
| arXiv 2412.15603, Dynamic Label Name Refinement | Measures label similarity | Similarity only |
| tool-eval-bench issue 319 | Proposes the crossed design for tools | Proposal, not a result. Not a citable study |
| arXiv 2607.15593, 2310.03128, 2602.18914, 2605.27957 | Count or similarity for tools | One factor at a time, per secondary summaries. Not read |
| arXiv 2604.13048 | Metric selection among about 2,000 PromQL metrics as retrieval | Metric catalog, no factor test seen |
| arXiv 2604.25149 | Semantic layer benchmark | No size or duplicate result seen |
| PRACTIQ, AmbiQT, PremiseSQL, Query Carefully, LatentRefusal | Ambiguous or unanswerable text-to-SQL | All appear English-based |

**Conclusion:** no study was found that crosses option count with option similarity on a metric catalog, and no Indonesian text-to-SQL benchmark with unanswerable questions was found. "To our knowledge" is defensible for the metric-catalog claim, with Arora et al. acknowledged. "First" is not.

**Limits:** six arXiv queries failed once and were retried with shorter terms. Google Scholar, ACM and IEEE were not searched directly. Several entries rest on search summaries.
