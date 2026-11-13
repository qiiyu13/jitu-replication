"""Logged search on whether option count and option similarity were tested separately. Sources: arXiv API, OpenAlex."""
import csv, json, re, time, urllib.parse, urllib.request
Q = ["label similarity number of labels intent classification LLM","confusable labels zero-shot classification large language model","number of classes semantic similarity of labels classification accuracy","class granularity label space size LLM classification","tool selection similar tools number of tools LLM agent","tool confusion semantic overlap tool descriptions large language model","function calling large tool catalog similar functions accuracy","schema linking similar column names large schema text-to-SQL","look-alike columns text-to-SQL schema ambiguity","metric catalog natural language query semantic layer LLM","semantic layer metric ambiguity text-to-SQL business metrics","metric selection LLM business intelligence ambiguity near-duplicate","entity linking confusable candidates candidate set size LLM","extreme multi-label classification LLM label similarity","decision model structured choice zero-shot classifier evaluation","intent detection out-of-scope label space scaling","text-to-SQL Indonesian benchmark unanswerable","Indonesian natural language to SQL","bilingual text-to-SQL code-switching"]
rows = []; seen = set()
def add(src, q, t, y, u, a):
    k = re.sub(r"\W+", "", t.lower())[:80]
    if k in seen: return
    seen.add(k); rows.append(dict(source=src, query=q, title=t, year=y, url=u, abstract=(a or "")[:1200]))
for q in Q:
    try:
        u = "http://export.arxiv.org/api/query?max_results=25&sortBy=relevance&search_query=" + urllib.parse.quote("all:" + " AND all:".join(q.split()[:5]))
        x = urllib.request.urlopen(u, timeout=40).read().decode()
        for e in re.findall(r"<entry>.*?</entry>", x, re.S):
            add("arxiv", q, " ".join(re.search(r"<title>(.*?)</title>", e, re.S)[1].split()), re.search(r"<published>(\d{4})", e)[1], re.search(r"<id>(.*?)</id>", e)[1], " ".join(re.search(r"<summary>(.*?)</summary>", e, re.S)[1].split()))
    except Exception as ex: print("arxiv fail", q, ex)
    time.sleep(3.2)
    try:
        u = "https://api.openalex.org/works?per-page=25&filter=from_publication_date:2019-01-01&search=" + urllib.parse.quote(q)
        d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "jitu-litsearch/1.0"}), timeout=40))["results"]
        for w in d:
            ii = w.get("abstract_inverted_index") or {}
            a = " ".join(k for _, k in sorted((p, k) for k, v in ii.items() for p in v))
            add("openalex", q, w.get("title") or "", w.get("publication_year"), w.get("doi") or w.get("id"), a)
    except Exception as ex: print("openalex fail", q, ex)
    time.sleep(1)
with open("litsearch/hits.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
print(len(Q), "queries", len(rows), "unique records")
size = r"number of (labels|classes|tools|options|candidates|intents|categories)|label[- ]space|catalog size|tool count|scal(e|ing) (of|to)|large(r)? (tool|label|schema)|more (labels|classes|tools|options)"
sim = r"similar(ity)?|confus|look-?alike|overlap|near-duplicate|ambigu|distractor|granularit"
hit = [r for r in rows if re.search(size, (r["title"] + r["abstract"]).lower()) and re.search(sim, (r["title"] + r["abstract"]).lower()) and re.search(r"llm|language model|gpt|text-to-sql|nl2sql|sql|tool|intent", (r["title"] + r["abstract"]).lower())]
json.dump(hit, open("litsearch/both_terms.json", "w"), indent=0)
print(len(hit), "mention both size and similarity")
for r in hit[:70]: print("-", r["year"], r["title"][:105], "|", r["url"][-34:])
