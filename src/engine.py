"""Deterministic parts of Jitu: date rules, entity resolver, scope gate, recipes."""
import calendar, re, sqlite3
from datetime import date, timedelta
from catalog import METRICS, I

TODAY, FRESH = date(2018, 8, 22), date(2018, 8, 21)
STATES = {"AC":"Acre","AL":"Alagoas","AM":"Amazonas","AP":"Amapa","BA":"Bahia","CE":"Ceara","DF":"Distrito Federal","ES":"Espirito Santo","GO":"Goias","MA":"Maranhao","MG":"Minas Gerais","MS":"Mato Grosso do Sul","MT":"Mato Grosso","PA":"Para","PB":"Paraiba","PE":"Pernambuco","PI":"Piaui","PR":"Parana","RJ":"Rio de Janeiro","RN":"Rio Grande do Norte","RO":"Rondonia","RR":"Roraima","RS":"Rio Grande do Sul","SC":"Santa Catarina","SE":"Sergipe","SP":"Sao Paulo","TO":"Tocantins"}
# code-style words that are also ordinary words are matched case-sensitively below
CAT_ID = {"bed_bath_table":["perlengkapan tidur dan mandi","kasur dan kamar mandi"],"health_beauty":["kesehatan dan kecantikan","kecantikan"],"sports_leisure":["olahraga","olahraga dan rekreasi"],"furniture_decor":["furnitur dan dekorasi","mebel"],"computers_accessories":["komputer dan aksesoris","aksesoris komputer"],"housewares":["peralatan rumah tangga","alat rumah tangga"],"watches_gifts":["jam tangan dan hadiah","jam tangan"],"telephony":["telepon","telepon dan hp"],"garden_tools":["alat kebun","peralatan taman"],"auto":["otomotif"],"toys":["mainan"],"perfumery":["parfum","wewangian"],"baby":["bayi","perlengkapan bayi"],"electronics":["elektronik"],"stationery":["alat tulis"],"pet_shop":["hewan peliharaan"],"office_furniture":["furnitur kantor","mebel kantor"]}
MONTHS = {"januari":1,"january":1,"jan":1,"februari":2,"february":2,"feb":2,"maret":3,"march":3,"mar":3,"april":4,"apr":4,"mei":5,"may":5,"juni":6,"june":6,"jun":6,"juli":7,"july":7,"jul":7,"agustus":8,"august":8,"agu":8,"aug":8,"september":9,"sep":9,"sept":9,"oktober":10,"october":10,"okt":10,"oct":10,"november":11,"nov":11,"desember":12,"december":12,"des":12,"dec":12}
MON = "|".join(sorted(MONTHS, key=len, reverse=True))
db_path = "data/olist.db"

def month_end(y, m): return date(y, m, calendar.monthrange(y, m)[1])

def _clip(a, b): return (a, min(b, FRESH))

def date_spans(q):
    """Return [(pos, start, end, clipped)] for each date phrase in q, ordered by position."""
    s = q.lower(); out = []; used = []
    def add(m, a, b):
        if any(m.start() < y and x < m.end() for x, y in used): return
        used.append((m.start(), m.end())); a2, b2 = _clip(a, b)
        out.append((m.start(), a2, b2, b2 < b))
    mon = TODAY - timedelta(days=TODAY.weekday())
    qn = (TODAY.month - 1) // 3
    qstart = lambda y, n: date(y, 3 * n + 1, 1)
    qend = lambda y, n: month_end(y, 3 * n + 3)
    for rx, fn in [
        (rf"(?:sejak|mulai|from|since)\s+(?:bulan\s+)?({MON})\b", lambda m: (date(TODAY.year, MONTHS[m[1]], 1), TODAY)),
        (r"(?:q|kuartal\s*|quarter\s*)([1-4])\s+(20\d\d)", lambda m: (qstart(int(m[2]), int(m[1]) - 1), qend(int(m[2]), int(m[1]) - 1))),
        (rf"\b(?:bulan\s+)?({MON})\s+(20\d\d)", lambda m: (date(int(m[2]), MONTHS[m[1]], 1), month_end(int(m[2]), MONTHS[m[1]]))),
        (r"(?:(\d+)\s+hari\s+terakhir|(?:last|past)\s+(\d+)\s+days)", lambda m: (FRESH - timedelta(days=int(m[1] or m[2]) - 1), FRESH)),
        (r"bulan\s+(?:lalu|kemarin|sebelumnya)|last\s+month|previous\s+month", lambda m: (date(2018, 7, 1), date(2018, 7, 31))),
        (r"bulan\s+ini|this\s+month|month\s+to\s+date|mtd", lambda m: (date(2018, 8, 1), TODAY)),
        (r"minggu\s+(?:lalu|kemarin)|pekan\s+lalu|last\s+week", lambda m: (mon - timedelta(days=7), mon - timedelta(days=1))),
        (r"minggu\s+ini|pekan\s+ini|this\s+week", lambda m: (mon, TODAY)),
        (r"kuartal\s+(?:lalu|kemarin)|last\s+quarter", lambda m: (qstart(TODAY.year, qn - 1), qend(TODAY.year, qn - 1))),
        (r"kuartal\s+ini|this\s+quarter", lambda m: (qstart(TODAY.year, qn), TODAY)),
        (r"tahun\s+(?:lalu|kemarin)|last\s+year", lambda m: (date(2017, 1, 1), date(2017, 12, 31))),
        (r"tahun\s+ini|this\s+year|ytd|year\s+to\s+date", lambda m: (date(2018, 1, 1), TODAY)),
        (r"\b(20\d\d)\b", lambda m: (date(int(m[1]), 1, 1), date(int(m[1]), 12, 31))),
    ]:
        for m in re.finditer(rx, s): add(m, *fn(m))
    return sorted(out)

def periods(q):
    """(period, compare_period). compare_period keeps the same span when the first is partial (rule 3)."""
    sp = date_spans(q)
    if not sp: return None, None
    p = (sp[0][1], sp[0][2])
    if len(sp) == 1: return p, None
    a, b = (sp[1][1], sp[1][2])
    if sp[0][3]: b = min(b, a + (p[1] - p[0]))
    return p, (a, b)

def norm(s): return re.sub(r"\s+", " ", re.sub(r"[_&/,?.!-]", " ", s.lower())).strip()

_NAMES = {}
for c, n in STATES.items(): _NAMES[norm(n)] = ("state", c)
_cats = None
def _categories():
    global _cats
    if _cats is None:
        db = sqlite3.connect(db_path)
        m = {}
        for (c,) in db.execute("select distinct category from items_fact"):
            m[norm(c)] = c
            for a in CAT_ID.get(c, []): m[norm(a)] = c
        _cats = m
    return _cats

def entities(q):
    """Return [(kind, value)] in question order. Two-letter state codes must be uppercase."""
    n = " " + norm(q) + " "; hits = []
    names = dict(_NAMES); names.update({k: ("category", v) for k, v in _categories().items()})
    taken = []
    for k in sorted(names, key=len, reverse=True):
        i = n.find(" " + k + " ")
        while i >= 0:
            if not any(i < y and x < i + len(k) + 2 for x, y in taken):
                taken.append((i, i + len(k) + 2)); hits.append((i, names[k]))
            i = n.find(" " + k + " ", i + 1)
    for m in re.finditer(r"\b([A-Z]{2})\b", q):
        if m[1] in STATES:
            hits.append((len(norm(q[:m.start()])) + 1, ("state", m[1])))
    hits.sort(key=lambda h: h[0])
    out = []
    for _, h in hits:
        if h not in out: out.append(h)
    return out

def rank_args(q):
    s = q.lower()
    m = re.search(r"(?:top|bottom|teratas|terbawah)\s+(\d+)|(\d+)\s+(?:[a-z]+\s+){0,3}?(?:teratas|terbawah|terbesar|terkecil|tertinggi|terendah|besar|top|bottom|highest|lowest|worst|best)", s)
    k = int(m[1] or m[2]) if m else 1
    d = "bottom" if re.search(r"terendah|terkecil|terbawah|paling (?:rendah|sedikit|kecil)|lowest|bottom|worst|fewest|least|smallest", s) else "top"
    return min(k, 10), d

def grain(q, p):
    s = q.lower()
    if re.search(r"harian|per hari|daily|by day|per day", s): return "day"
    if re.search(r"mingguan|per minggu|weekly|by week|per week", s): return "week"
    if re.search(r"bulanan|per bulan|monthly|by month|per month", s): return "month"
    n = (p[1] - p[0]).days
    return "day" if n <= 31 else "week" if n <= 180 else "month"

BUCKET = {"day": "day", "week": "date(day,'weekday 0','-6 days')", "month": "substr(day,1,7)"}

def where(form, scope, period, ents):
    w, a = ["day between ? and ?"], [period[0].isoformat(), period[1].isoformat()]
    for kind, col in (("state", "customer_state"), ("category", "category")):
        vals = [v for k, v in ents if k == kind]
        if vals:
            w.append(f"{col} in ({','.join('?' * len(vals))})"); a += vals
    if scope:
        w.append(f"customer_state in ({','.join('?' * len(scope))})"); a += scope
    return " and ".join(w), a

def supported(form):
    m = METRICS[form["metric"]]
    if m["table"] == I: return True
    return not (any(k == "category" for k, _ in form["entities"]) or form.get("dim") == "category")

def run_form(form, scope, db):
    """Execute a form through its recipe. Returns the comparable result, or None when no rows exist."""
    m = METRICS[form["metric"]]; T, X = m["table"], m["expr"]; op = form["op"]; P = form["period"]
    if not supported(form): raise ValueError("metric lacks that breakdown")
    if op == "value":
        w, a = where(form, scope, P, form["entities"])
        return [db.execute(f"select {X} from {T} where {w}", a).fetchone()[0]]
    if op == "compare":
        pairs = [(P, form["entities"]), (form["compare_period"], form["entities"])] if form.get("compare_period") else \
                [(P, [e]) for e in form["entities"][:2]]
        return [db.execute(f"select {X} from {T} where {where(form, scope, p, e)[0]}", where(form, scope, p, e)[1]).fetchone()[0] for p, e in pairs]
    if op == "rank":
        d = {"state": "customer_state", "category": "category"}[form["dim"]]
        w, a = where(form, scope, P, form["entities"])
        o = "desc" if form["dir"] == "top" else "asc"
        return db.execute(f"select {d}, {X} v from {T} where {w} group by 1 having v is not null order by v {o}, 1 limit ?", a + [form["k"]]).fetchall()
    if op == "trend":
        w, a = where(form, scope, P, form["entities"])
        b = BUCKET[form["grain"]]
        return db.execute(f"select {b} b, {X} from {T} where {w} group by 1 order by 1", a).fetchall()
    raise ValueError(op)

def same(a, b, tol=1e-9):
    if len(a) != len(b): return False
    for x, y in zip(a, b):
        xs, ys = tuple(x) if isinstance(x, (tuple, list)) else (x,), tuple(y) if isinstance(y, (tuple, list)) else (y,)
        if len(xs) != len(ys): return False
        for p, q in zip(xs, ys):
            if isinstance(p, str) or isinstance(q, str):
                if p != q: return False
            elif p is None or q is None:
                if p is not q: return False
            elif abs(p - q) > tol * max(1, abs(q)): return False
    return True

def flat(res):
    o = []
    for r in res:
        for v in (r if isinstance(r, (tuple, list)) else (r,)):
            if isinstance(v, (int, float)): o.append(float(v))
    return o

def sql_matches(gold, rows, op, tol=0.005):
    """Tolerant match for free SQL: any value order for value and compare, extra rank rows allowed,
    and a ratio may be returned as a percentage."""
    if rows is None: return False
    near = lambda v, g: abs(v - g) <= tol * max(abs(g), 1e-9) or (abs(g) <= 1 and abs(v - g * 100) <= tol * abs(g * 100))
    nums = [float(v) for r in rows for v in r if isinstance(v, (int, float))]
    if op in ("value", "compare"):
        return all(g is not None and any(near(v, g) for v in nums) for g in flat(gold)) if flat(gold) else False
    g = [r[-1] for r in gold]
    if len(rows) < len(g) or (op == "trend" and len(rows) != len(g)): return False
    i = 0
    for v in nums:
        if i < len(g) and g[i] is not None and near(v, g[i]): i += 1
    return i == len(g)
