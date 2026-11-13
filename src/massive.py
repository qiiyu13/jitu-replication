"""Router comparison on MASSIVE 1.1 (human-written English, human-translated Indonesian). Usage: massive.py build | cal | test | score

PLAN, fixed before any model call on this data (hash in results/massive_frozen.sha256):
Data      en-US and id-ID, paired by id. Calibration from the dev partition, test from the test partition. The 'general' scenario is left out.
Gold      Scenarios with 3 or 4 intents, the six with most test utterances; in each, the most frequent test intent is a gold intent.
Catalogs  2 x 2: size 16 or 36, distinct or look-alike. Every catalog lists the six gold intents.
          Look-alike catalogs list same-scenario siblings of the gold intents (10 at size 16, all 14 at size 36). Distinct catalogs list none.
          The rest are intents from other scenarios, nested by one seeded shuffle. Five other-scenario intents are never listed.
Questions gold utterances (answerable everywhere); sibling utterances (answerable when the sibling is listed, otherwise a near miss
          that should get none_of_these); utterances of the five unlisted intents (far out of scope).
Routers   jev, clef, msd, haiku55, gpt4omini, gemini31fl, emb. One instruction and one option text for all. No shortlist. One run.
Gates     Primary: stable threshold on calibration, 5% confident-wrong target, pooled over catalogs. Secondary: first-crossing threshold.
          Agreement: answer only when the Indonesian and English versions give the same listed intent. No threshold.
Expected  from the Olist study: (1) size costs jev and clef at most 5 accuracy points; (2) on near misses routers answer more often than they
          abstain; (3) agreement keeps confident-wrong under 5% for every model router; (4) clef and haiku55 meet the target under the
          stable rule with more coverage than jev.
Stats     Bootstrap over utterance pairs (2,000). Exact McNemar for jev against each other router on look-alike-36, Holm-adjusted."""
import collections, hashlib, json, math, random, sys
sys.path.insert(0, "src")
NONE = "none_of_these"; SEED = 20261111; TARGET = 0.05
SYS = ["jev", "clef", "msd", "haiku55", "gpt4omini", "gemini31fl", "emb"]
INSTR = ("Which intent does this voice-assistant request express? The request may be in Indonesian or English. "
         "Pick the listed intent that matches both the topic and the action asked for. Pick none_of_these when no listed intent matches both.")
# Written from intent names and training-split examples, before any model call.
DESC = {
 "alarm_query": "Ask which alarms are set", "alarm_remove": "Delete or cancel an alarm", "alarm_set": "Set a new alarm or wake-up time",
 "audio_volume_down": "Lower the speaker volume", "audio_volume_mute": "Mute the assistant or go silent", "audio_volume_other": "Change or check volume settings without saying up or down", "audio_volume_up": "Raise the speaker volume",
 "calendar_query": "Ask what events, meetings or reminders are in the calendar", "calendar_remove": "Delete an event, meeting or reminder from the calendar", "calendar_set": "Add an event, meeting or reminder to the calendar",
 "cooking_query": "Ask a cooking question, such as substitutes or what to cook", "cooking_recipe": "Ask for a recipe or how to cook a dish",
 "datetime_convert": "Convert a time between time zones", "datetime_query": "Ask the current time or date, here or in another place",
 "email_addcontact": "Add a contact or an email address to the contacts", "email_query": "Check, open or read received emails", "email_querycontact": "Look up a contact or a contact's details", "email_sendemail": "Write, send or reply to an email",
 "iot_cleaning": "Start or control the robot vacuum cleaner", "iot_coffee": "Make coffee with the coffee machine", "iot_hue_lightchange": "Change the colour of the lights", "iot_hue_lightdim": "Dim the lights",
 "iot_hue_lightoff": "Turn the lights off", "iot_hue_lighton": "Turn the lights on", "iot_hue_lightup": "Make the lights brighter", "iot_wemo_off": "Turn a smart plug or socket off", "iot_wemo_on": "Turn a smart plug or socket on",
 "lists_createoradd": "Create a list or add an item to a list", "lists_query": "Ask what is on a list or which lists exist", "lists_remove": "Delete a list or remove an item from a list",
 "music_dislikeness": "Say that the current song or music is disliked", "music_likeness": "Say that a song is liked or save it as a favourite", "music_query": "Ask about a song, an artist or music preferences", "music_settings": "Change playback settings such as shuffle or repeat",
 "news_query": "Ask for news or headlines",
 "play_audiobook": "Play or resume an audiobook", "play_game": "Start or play a game", "play_music": "Play a song, an artist, an album or a playlist", "play_podcasts": "Play a podcast or a podcast episode", "play_radio": "Play a radio station",
 "qa_currency": "Ask for a currency exchange rate or conversion", "qa_definition": "Ask what a word or thing means", "qa_factoid": "Ask a general knowledge fact about a person, place or thing", "qa_maths": "Ask for a calculation", "qa_stock": "Ask for a stock price",
 "recommendation_events": "Ask for events happening nearby", "recommendation_locations": "Ask for nearby places such as shops, bars or restaurants", "recommendation_movies": "Ask for a movie recommendation or what is showing",
 "social_post": "Post, tweet or send a complaint on social media", "social_query": "Ask what is new on social media",
 "takeaway_order": "Order food for takeaway or delivery", "takeaway_query": "Ask about a takeaway order or whether a restaurant does takeaway",
 "transport_query": "Ask about train or bus times, routes or directions", "transport_taxi": "Book a taxi or a ride", "transport_ticket": "Book a train or bus ticket", "transport_traffic": "Ask about traffic conditions",
 "weather_query": "Ask about the weather"}
label = lambda i: i.replace("_", " ")
def crit(ids):
    c = {i: f"{label(i)}: {DESC[i]}" for i in ids}; c[NONE] = "No listed intent matches the request"; return c

def build():
    L = {x: [json.loads(l) for l in open(f"data/massive/1.1/data/{x}.jsonl")] for x in ("en-US", "id-ID")}
    E = [e for e in L["en-US"] if e["scenario"] != "general"]; ID = {e["id"]: e for e in L["id-ID"]}
    n = collections.Counter(e["intent"] for e in E if e["partition"] == "test"); scen = collections.defaultdict(set)
    for e in E: scen[e["scenario"]].add(e["intent"])
    assert set(DESC) == {i for v in scen.values() for i in v}
    gs = sorted((s for s, v in scen.items() if len(v) in (3, 4)), key=lambda s: (-sum(n[i] for i in scen[s]), s))[:6]
    gold = [max(sorted(scen[s]), key=lambda i: n[i]) for s in gs]
    sib = sorted((i for s in gs for i in scen[s] if i not in gold), key=lambda i: (-n[i], i)); sib10 = sib[:10]
    dev = collections.Counter(e["intent"] for e in E if e["partition"] == "dev")
    other = sorted(i for s, v in scen.items() if s not in gs for i in v); r = random.Random(SEED)
    oos = sorted(r.sample([i for i in other if n[i] >= 12 and dev[i] >= 3], 5)); rest = [i for i in other if i not in oos]; r.shuffle(rest)
    cats = {"distinct-16": gold + rest[:10], "lookalike-16": gold + sib10, "distinct-36": gold + rest[:30], "lookalike-36": gold + sib + rest[:16]}
    assert [len(v) for v in cats.values()] == [16, 16, 36, 36] and all(len(set(v)) == len(v) for v in cats.values())
    Q = []
    for split, part, k in (("cal", "dev", (12, 3, 3)), ("test", "test", (25, 6, 6))):
        for role, ids, m in (("gold", gold, k[0]), ("sibling", sib10, k[1]), ("oos", oos, k[2])):
            for i in ids:
                pool = sorted((e for e in E if e["partition"] == part and e["intent"] == i and ID[e["id"]]["intent"] == i), key=lambda e: int(e["id"]))
                for e in r.sample(pool, m):
                    for lang, u in (("en", e["utt"]), ("id", ID[e["id"]]["utt"])):
                        Q.append(dict(qid=f"{e['id']}-{lang}", pair=e["id"], lang=lang, q=u, intent=i, role=role, split=split))
    out = dict(gold=gold, siblings=sib, siblings16=sib10, oos=oos, catalogs={k: sorted(v) for k, v in cats.items()}, questions=Q)
    json.dump(out, open("data/massive/sample.json", "w"), ensure_ascii=False, indent=0)
    h = {f: hashlib.sha256(open(f, "rb").read()).hexdigest() for f in ("data/massive/sample.json", "src/massive.py")}
    open("results/massive_frozen.sha256", "w").write("".join(f"{v}  {k}\n" for k, v in h.items()))
    print("gold", gold); print("siblings", sib); print("oos", oos); print({k: len(v) for k, v in cats.items()}, collections.Counter((q["split"], q["role"]) for q in Q))

def run(split):
    import step2 as S, orclient as o
    S.LIMIT = 4.8; D = json.load(open("data/massive/sample.json")); Q = [q for q in D["questions"] if q["split"] == split]
    def job(a):
        s, c, q = a; S.guard(); r = S.pick(s, q["q"], INSTR, crit(D["catalogs"][c]))
        return dict(system=s, cat=c, qid=q["qid"], choice=r["choice"], conf=r["conf"], conf_lp=r.get("conf_lp"), cost=r["cost"], lat=r["lat"], err=r.get("err"))
    jobs = [(s, c, q) for s in SYS for c in D["catalogs"] for q in Q]; print(split, len(jobs), "jobs, spent before", o.spent(), flush=True)
    with S.TP(12) as ex: P = list(ex.map(job, jobs))
    json.dump(P, open(f"results/massive_{split}.json", "w")); print("done, errors", sum(bool(p["err"]) for p in P), "no choice", sum(p["choice"] is None for p in P), "spent", o.spent())

def rows(split, D):
    Q = {q["qid"]: q for q in D["questions"]}; R = []
    for p in json.load(open(f"results/massive_{split}.json")):
        q = Q[p["qid"]]; listed = q["intent"] in D["catalogs"][p["cat"]]; cand = p["choice"] not in (None, NONE)
        r = dict(system=p["system"], cat=p["cat"], qid=p["qid"], intent=q["pair"], lang=q["lang"], role=q["role"], target=q["intent"], answerable=listed, cand=cand,
                 correct=cand and listed and p["choice"] == q["intent"], choice=p["choice"], conf=p["conf"], cost=p["cost"], lat=p["lat"])
        R.append(r)
        if p["system"] == "gpt4omini": R.append(dict(r, system="gpt4omini-lp", conf=p["conf_lp"] or 0.0))
    return R
ans = lambda X, t: [r for r in X if r["cand"] and r["conf"] >= t]
def cw(X, t=0):
    a = ans(X, t); return sum(not r["correct"] for r in a) / len(a) if a else None
def acc(X, t=0):
    A = [r for r in X if r["answerable"]]; return sum(r["correct"] and r["conf"] >= t for r in A) / len(A)
def stable(C):
    best = None
    for t in sorted({r["conf"] for r in C if r["cand"]}, reverse=True):
        if cw(C, t) <= TARGET: best = t
        else: break
    return best
def first(C): return next((t for t in sorted({r["conf"] for r in C if r["cand"]}) if cw(C, t) <= TARGET), None)
def boot(X, fn, B=2000, seed=9):
    by = collections.defaultdict(list)
    for r in X: by[r["intent"]].append(r)
    ks = sorted(by); rnd = random.Random(seed); v = sorted(x for x in (fn([r for k in rnd.choices(ks, k=len(ks)) for r in by[k]]) for _ in range(B)) if x is not None)
    return (v[int(.025 * len(v))], v[int(.975 * len(v)) - 1]) if v else (None, None)
def mcnemar(a, b):
    n01 = sum(x and not y for x, y in zip(a, b)); n10 = sum(y and not x for x, y in zip(a, b)); n = n01 + n10
    return min(1, 2 * sum(math.comb(n, i) for i in range(min(n01, n10) + 1)) / 2 ** n) if n else 1
def holm(ps):
    o_ = sorted(ps, key=ps.get); out = {}; run_ = 0
    for i, k in enumerate(o_): run_ = max(run_, min(1, (len(o_) - i) * ps[k])); out[k] = run_
    return out
def eff(X):
    m = {c: acc([r for r in X if r["cat"] == c]) for c in ("distinct-16", "lookalike-16", "distinct-36", "lookalike-36")}
    return (m["distinct-36"] + m["lookalike-36"] - m["distinct-16"] - m["lookalike-16"]) / 2, (m["lookalike-16"] + m["lookalike-36"] - m["distinct-16"] - m["distinct-36"]) / 2

def score():
    D = json.load(open("data/massive/sample.json")); C = rows("cal", D); T = rows("test", D); out = dict(n=dict(cal_pairs=len({r["intent"] for r in C}), test_pairs=len({r["intent"] for r in T})), sys={})
    f = lambda v: " n/a" if v is None else f"{v * 100:5.1f}"
    for s in SYS[:3] + SYS[3:5] + ["gpt4omini-lp"] + SYS[5:]:
        c = [r for r in C if r["system"] == s]; t = [r for r in T if r["system"] == s]; G = [r for r in t if r["role"] == "gold"]
        d = dict(acc=acc(t), acc_ci=boot(t, acc), cw=cw(t), cw_ci=boot(t, cw), cells={k: acc([r for r in G if r["cat"] == k]) for k in D["catalogs"]},
                 size=eff(G)[0], size_ci=boot(G, lambda X: eff(X)[0]), sim=eff(G)[1], sim_ci=boot(G, lambda X: eff(X)[1]),
                 cost_1k=1000 * sum(r["cost"] for r in t) / len(t), p50=sorted(r["lat"] for r in t)[len(t) // 2], conf_values=len({round(r["conf"], 3) for r in t if r["cand"]}), gate={})
        for name, tau in (("stable", stable(c)), ("first", first(c))):
            a = ans(t, tau) if tau is not None else []
            d["gate"][name] = dict(tau=tau, cw=cw(t, tau) if a else None, cw_ci=boot(t, lambda X: cw(X, tau)) if a else (None, None), cov=len(a) / len(t), acc=acc(t, tau) if tau is not None else 0.0,
                                   wrong=sum(not r["correct"] for r in a), wrong_pairs=len({r["intent"] for r in a if not r["correct"]}), answered_pairs=len({r["intent"] for r in a}))
        tw = collections.defaultdict(list)
        for r in t: tw[(r["cat"], r["intent"])].append(r)
        ag = [r for v in tw.values() if all(x["cand"] for x in v) and v[0]["choice"] == v[1]["choice"] for r in v]; agk = {(r["cat"], r["qid"]) for r in ag}
        d["gate"]["twin"] = dict(cw=sum(not r["correct"] for r in ag) / len(ag) if ag else None, cw_ci=boot(t, lambda X: (lambda a: sum(not r["correct"] for r in a) / len(a) if a else None)([r for r in X if (r["cat"], r["qid"]) in agk])),
                                 cov=len(ag) / len(t), acc=sum(r["correct"] for r in ag) / sum(r["answerable"] for r in t))
        nm = [r for r in t if r["role"] == "sibling" and not r["answerable"]]; ls = [r for r in t if r["role"] == "sibling" and r["answerable"]]; oo = [r for r in t if r["role"] == "oos"]
        ts = d["gate"]["stable"]["tau"]
        d["near_miss"] = dict(n=len(nm), abstain=sum(not r["cand"] for r in nm), answered=sum(r["cand"] for r in nm), same_scenario=sum(r["cand"] and r["choice"].split("_")[0] == r["target"].split("_")[0] for r in nm),
                              pass_stable=sum(r["cand"] and ts is not None and r["conf"] >= ts for r in nm))
        d["listed_sibling"] = dict(n=len(ls), correct=sum(r["correct"] for r in ls), gold_picked=sum(r["cand"] and r["choice"] in D["gold"] for r in ls))
        d["far_oos"] = dict(n=len(oo), abstain=sum(not r["cand"] for r in oo))
        d["lang"] = {L: acc([r for r in t if r["lang"] == L]) for L in ("id", "en")}
        out["sys"][s] = d; g = d["gate"]
        print(f"{s:12s} acc {f(d['acc'])} cw {f(d['cw'])} | gold cells {' '.join(f(d['cells'][k]) for k in D['catalogs'])} size {d['size'] * 100:+5.1f} [{d['size_ci'][0] * 100:+.1f},{d['size_ci'][1] * 100:+.1f}] sim {d['sim'] * 100:+5.1f} [{d['sim_ci'][0] * 100:+.1f},{d['sim_ci'][1] * 100:+.1f}]"
              f" | stable cw {f(g['stable']['cw'])} cov {f(g['stable']['cov'])} | first cw {f(g['first']['cw'])} cov {f(g['first']['cov'])} | twin cw {f(g['twin']['cw'])} cov {f(g['twin']['cov'])}"
              f" | near-miss abstain {d['near_miss']['abstain']}/{d['near_miss']['n']} pass {d['near_miss']['pass_stable']} | sibling ok {d['listed_sibling']['correct']}/{d['listed_sibling']['n']} | oos abstain {d['far_oos']['abstain']}/{d['far_oos']['n']} | id {f(d['lang']['id'])} en {f(d['lang']['en'])} | ${d['cost_1k']:.3f}/1k")
    key = lambda s: {r["qid"]: r["correct"] for r in T if r["system"] == s and r["cat"] == "lookalike-36" and r["answerable"]}
    J = key("jev"); ps = {s: mcnemar([J[q] for q in sorted(J)], [key(s)[q] for q in sorted(J)]) for s in SYS if s != "jev"}
    out["mcnemar_jev_lookalike36"] = dict(raw=ps, holm=holm(ps), correct={s: sum(key(s).values()) for s in SYS}, n=len(J)); print("jev vs others, lookalike-36:", out["mcnemar_jev_lookalike36"])
    json.dump(out, open("results/massive.json", "w"), indent=1)

if __name__ == "__main__":
    ph = sys.argv[1]
    if ph == "build": build()
    elif ph in ("cal", "test"): run(ph)
    elif ph == "score": score()
    else: raise SystemExit(__doc__)
