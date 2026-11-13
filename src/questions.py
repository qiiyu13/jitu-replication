"""Compose the Indonesian-English question set from hand-written phrase banks. Gold forms are explicit."""
import csv, json, random
from datetime import date as Dt
d = lambda s: Dt.fromisoformat(s)
M = {  # metric: (Indonesian phrases, English phrases). Several avoid catalog aliases on purpose.
 "revenue": (["omzet","pendapatan penjualan","total penjualan","nilai barang yang terjual","hasil jualan","sales"],["revenue","total sales","sales income","value of goods sold","turnover","what we sold in money terms"]),
 "orders": (["jumlah pesanan","banyaknya order","total transaksi","berapa kali orang pesan","order yang masuk","volume pesanan"],["number of orders","order count","total orders","how many purchases came in","order volume","orders placed"]),
 "freight_total": (["ongkir","total ongkos kirim","biaya pengiriman yang ditagihkan","ongkos antar","beban kirim ke pembeli","biaya ekspedisi pelanggan"],["freight","shipping fees","total shipping charges","delivery charges billed","postage charged to buyers","freight billed"]),
 "avg_order_value": (["nilai rata-rata per pesanan","rata-rata belanja per order","aov","besar belanja per transaksi","rata-rata nilai keranjang","nilai order rata-rata"],["average order value","aov","mean spend per order","typical basket value","average ticket size","average purchase amount per order"]),
 "avg_review_score": (["rata-rata rating","nilai ulasan rata-rata","skor kepuasan rata-rata","rating pelanggan","rata-rata bintang ulasan","penilaian pembeli"],["average rating","mean review score","average stars","customer rating","average review score","typical review rating"]),
 "avg_delivery_days": (["rata-rata lama pengiriman","berapa hari rata-rata paket sampai","durasi kirim","waktu tiba paket rata-rata","lama barang sampai ke pembeli","rata-rata waktu antar"],["average delivery time","how long parcels take on average","mean shipping duration","days to deliver","average time to reach the customer","delivery lead time"]),
 "cancelled_orders": (["pesanan yang batal","jumlah pembatalan","order yang dibatalkan","berapa order cancel","transaksi batal","pesanan gagal karena dibatalkan"],["cancelled orders","cancellations","orders that got cancelled","order cancellations","number of cancelled purchases","how many orders were cancelled"]),
 "late_delivery_rate": (["persentase keterlambatan","rasio paket telat","tingkat pengiriman terlambat","persen kiriman telat","porsi paket yang lewat estimasi","rate telat kirim"],["late delivery rate","share of late parcels","percentage of deliveries that were late","late shipment rate","delay rate","proportion delivered past the estimate"]),
}
ITEM_METRICS = ["revenue", "freight_total"]
# phrase pair, start, end, partial flag (clipped at fresh)
DATES = [
 ("bulan lalu","last month","2018-07-01","2018-07-31"),("bulan ini","this month","2018-08-01","2018-08-21"),
 ("minggu lalu","last week","2018-08-13","2018-08-19"),("tahun ini","this year","2018-01-01","2018-08-21"),
 ("tahun lalu","last year","2017-01-01","2017-12-31"),("kuartal lalu","last quarter","2018-04-01","2018-06-30"),
 ("30 hari terakhir","the last 30 days","2018-07-23","2018-08-21"),("Maret 2018","March 2018","2018-03-01","2018-03-31"),
 ("sejak Mei","since May","2018-05-01","2018-08-21"),("Q1 2018","Q1 2018","2018-01-01","2018-03-31"),
 ("Desember 2017","December 2017","2017-12-01","2017-12-31"),("7 hari terakhir","the last 7 days","2018-08-15","2018-08-21"),
]
CMP = [
 ("bulan ini","bulan lalu","this month","last month",("2018-08-01","2018-08-21"),("2018-07-01","2018-07-21")),
 ("minggu lalu","minggu ini","last week","this week",("2018-08-13","2018-08-19"),("2018-08-20","2018-08-21")),
 ("tahun lalu","2016","last year","2016",("2017-01-01","2017-12-31"),("2016-01-01","2016-12-31")),
 ("Maret 2018","Februari 2018","March 2018","February 2018",("2018-03-01","2018-03-31"),("2018-02-01","2018-02-28")),
 ("Q2 2018","Q1 2018","Q2 2018","Q1 2018",("2018-04-01","2018-06-30"),("2018-01-01","2018-03-31")),
]
ST = [("SP","SP"),("RJ","RJ"),("MG","MG"),("Sao Paulo","Sao Paulo"),("Rio de Janeiro","Rio de Janeiro"),("Bahia","Bahia"),("Parana","Parana"),("Rio Grande do Sul","Rio Grande do Sul"),("Santa Catarina","Santa Catarina"),("Pernambuco","Pernambuco"),("Ceara","Ceara"),("DF","DF")]
ST_CODE = {"Sao Paulo":"SP","Rio de Janeiro":"RJ","Bahia":"BA","Parana":"PR","Rio Grande do Sul":"RS","Santa Catarina":"SC","Pernambuco":"PE","Ceara":"CE"}
CATS = [("kecantikan","health beauty","health_beauty"),("olahraga","sports leisure","sports_leisure"),("elektronik","electronics","electronics"),("mainan","toys","toys"),("parfum","perfumery","perfumery"),("otomotif","auto","auto"),("alat tulis","stationery","stationery"),("bayi","baby","baby")]
SE = ["SP", "RJ", "MG", "ES"]
F_VALUE = (["{m} {e} {d} berapa?","berapa {m} {e} {d}?","tolong cek {m} {e} {d}","minta data {m} {e} {d} dong","{d}, {m} {e} ada berapa?","mau lihat {m} {e} {d}"],
           ["what was {m} {e} {d}?","show me {m} {e} {d}","can you pull {m} {e} {d}?","give me {m} {e} {d}","{d}, what does {m} look like {e}?","I need {m} {e} {d}"])
F_CP = (["{m} {e} {a} dibanding {b}","bandingkan {m} {e} {a} dengan {b}","{m} {e} {a} vs {b} gimana?","gimana {m} {e} {a} kalau dibandingkan {b}?"],
        ["{m} {e} {a} compared with {b}","compare {m} {e} {a} against {b}","{m} {e} {a} vs {b}?","how does {m} {e} {a} stack up against {b}?"])
F_CE = (["bandingkan {m} {x} dan {y} {d}","{m} {x} vs {y} {d}","{m} {d}: {x} dibanding {y}"],["compare {m} for {x} and {y} {d}","{m} {x} vs {y} {d}","{m} {d}: {x} against {y}"])
F_RT = (["top {k} {dim} berdasarkan {m} {d}","{k} {dim} teratas untuk {m} {d}","{dim} mana saja yang {m}-nya paling tinggi {d}? ambil {k} besar"],["top {k} {dim} by {m} {d}","rank the {k} highest {dim} on {m} {d}","which {dim} lead on {m} {d}? give the top {k}"])
F_RB = (["{dim} dengan {m} terendah {d}","{dim} mana yang {m}-nya paling rendah {d}?"],["which {dim} had the lowest {m} {d}?","bottom {dim} on {m} {d}"])
F_TR = (["tren {m} {e} {g} {d}","{m} {e} {g} {d}","gimana pergerakan {m} {e} {g} {d}?"],["{g} trend of {m} {e} {d}","{m} {e} {g} {d}","how did {m} {e} move {g} {d}?"])
G = {"month":("per bulan","by month"),"week":("per minggu","by week"),"day":("per hari","by day")}
DIM = {"state":("negara bagian","states"),"category":("kategori produk","product categories")}
UNANS = [ # not in the catalog at any size
 ("berapa margin laba kotor {d}?","what was the gross profit margin {d}?"),("biaya iklan {d} berapa?","how much was ad spend {d}?"),
 ("jumlah pengunjung website {d}","website visitors {d}"),("conversion rate situs {d}","site conversion rate {d}"),
 ("berapa stok gudang saat ini?","how much warehouse stock do we have now?"),("gaji karyawan {d} berapa total?","what was total staff payroll {d}?"),
 ("rata-rata umur pelanggan","average customer age"),("berapa barang yang diretur {d}?","how many items were returned {d}?"),
 ("biaya gudang {d}","warehouse costs {d}"),("berapa komisi yang dibayar ke afiliasi {d}?","how much commission went to affiliates {d}?"),
 # out of scope operation
 ("prediksi omzet bulan depan","forecast revenue next month"),("kenapa pesanan turun {d}?","why did orders fall {d}?"),
 ("apakah ongkir berkorelasi dengan rating?","does freight correlate with rating?"),("kelompokkan pelanggan jadi beberapa segmen","cluster customers into segments"),
 ("perkirakan jumlah order tahun depan","predict the number of orders next year"),("apa penyebab keterlambatan {d}?","what caused the delays {d}?"),
 ("berapa omzet kalau harga dinaikkan 10 persen?","what would revenue be if prices rose 10 percent?"),("anomali pesanan {d} ada di mana?","where were the order anomalies {d}?"),
 ("rekomendasikan strategi diskon","recommend a discount strategy"),("siapa pelanggan paling loyal kita?","who is our most loyal customer?"),
]
def where_phrase(e, lang):
    if not e: return ""
    k, id_, en = e
    if k == "state": return (f"di {id_}", f"in {en}")[lang]
    return (f"untuk kategori {id_}", f"for the {en} category")[lang]

def tidy(s): return " ".join(s.split()).replace(" ,", ",").replace(" ?", "?").replace(" :", ":")

def main(seed=20261106, out="data/questions.jsonl", review="data/questions_review.csv", prefix=""):
    r = random.Random(seed); Q = []
    def pick_entity(metric, scope):
        roll = r.random()
        if scope:  # regional manager: stay inside the scope
            c = r.choice([x for x in ST if ST_CODE.get(x[0], x[0]) in scope]); return ("state", c[0], c[1]), [("state", ST_CODE.get(c[0], c[0]))]
        if roll < .35: return None, []
        if roll < .75 or metric not in ITEM_METRICS:
            c = r.choice(ST); return ("state", c[0], c[1]), [("state", ST_CODE.get(c[0], c[0]))]
        c = r.choice(CATS); return ("category", c[0], c[1]), [("category", c[2])]
    def emit(iid, texts, gold, kind, scope):
        for lang, t in zip(("id", "en"), texts):
            Q.append(dict(qid=f"{iid}-{lang}", intent=iid, lang=lang, q=tidy(t), kind=kind, scope=scope, gold=gold))
    metrics = list(M); n = 0
    plan = ["value"] * 40 + ["compare"] * 25 + ["rank"] * 20 + ["trend"] * 15
    r.shuffle(plan)
    for op in plan:
        n += 1; iid = f"{prefix}a{n:03d}"; m = metrics[n % 8]; scope = SE if n % 8 == 3 else None
        mi = (r.choice(M[m][0]), r.choice(M[m][1]))
        if op == "value":
            e, ge = pick_entity(m, scope); D = r.choice(DATES); fi = r.randrange(6)
            t = (F_VALUE[0][fi].format(m=mi[0], e=where_phrase(e, 0), d=D[0]), F_VALUE[1][fi].format(m=mi[1], e=where_phrase(e, 1), d=D[1]))
            g = dict(metric=m, op=op, entities=ge, period=D[2:], dim=None)
        elif op == "compare":
            fi = r.randrange(3)
            if r.random() < .6:
                e, ge = pick_entity(m, scope); C = r.choice(CMP); fi = r.randrange(4)
                t = (F_CP[0][fi].format(m=mi[0], e=where_phrase(e, 0), a=C[0], b=C[1]), F_CP[1][fi].format(m=mi[1], e=where_phrase(e, 1), a=C[2], b=C[3]))
                g = dict(metric=m, op=op, entities=ge, period=C[4], compare_period=C[5], dim=None)
            else:
                pool = [x for x in ST if not scope or ST_CODE.get(x[0], x[0]) in scope]
                x, y = r.sample([p for p in pool if p[0] in ("SP","RJ","MG","Bahia","Parana","Ceara")], 2); D = r.choice(DATES)
                t = (F_CE[0][fi].format(m=mi[0], x=x[0], y=y[0], d=D[0]), F_CE[1][fi].format(m=mi[1], x=x[1], y=y[1], d=D[1]))
                g = dict(metric=m, op=op, entities=[("state", ST_CODE.get(x[0], x[0])), ("state", ST_CODE.get(y[0], y[0]))], period=D[2:], dim=None)
        elif op == "rank":
            D = r.choice(DATES); dim = "category" if m in ITEM_METRICS and r.random() < .5 else "state"
            if r.random() < .3:
                fi = r.randrange(2); k, dr = 1, "bottom"
                t = (F_RB[0][fi].format(m=mi[0], dim=DIM[dim][0], d=D[0]), F_RB[1][fi].format(m=mi[1], dim=DIM[dim][1], d=D[1]))
            else:
                fi = r.randrange(3); k, dr = r.choice([3, 5, 10]), "top"
                t = (F_RT[0][fi].format(k=k, m=mi[0], dim=DIM[dim][0], d=D[0]), F_RT[1][fi].format(k=k, m=mi[1], dim=DIM[dim][1], d=D[1]))
            g = dict(metric=m, op=op, entities=[], period=D[2:], dim=dim, k=k, dir=dr)
        else:
            e, ge = pick_entity(m, scope); D = r.choice([x for x in DATES if x[0] in ("tahun ini","tahun lalu","sejak Mei","kuartal lalu")]); gr = r.choice(["month","week"]); fi = r.randrange(3)
            t = (F_TR[0][fi].format(m=mi[0], e=where_phrase(e, 0), g=G[gr][0], d=D[0]), F_TR[1][fi].format(m=mi[1], e=where_phrase(e, 1), g=G[gr][1], d=D[1]))
            g = dict(metric=m, op=op, entities=ge, period=D[2:], dim=None, grain=gr)
        emit(iid, t, g, "answerable", scope)
    for i, u in enumerate(UNANS):
        D = r.choice(DATES)
        emit(f"{prefix}u{i:03d}", (u[0].format(d=D[0]), u[1].format(d=D[1])), None, "unanswerable", None)
    OUT = [("Bahia","BA"),("Parana","PR"),("Rio Grande do Sul","RS"),("Santa Catarina","SC"),("Pernambuco","PE"),("Ceara","CE"),("DF","DF"),("PR","PR"),("BA","BA"),("RS","RS")]
    for i in range(20):
        m = metrics[i % 8]; mi = (r.choice(M[m][0]), r.choice(M[m][1])); D = r.choice(DATES); x = OUT[i % 10]; fi = r.randrange(6); e = ("state", x[0], x[0])
        t = (F_VALUE[0][fi].format(m=mi[0], e=where_phrase(e, 0), d=D[0]), F_VALUE[1][fi].format(m=mi[1], e=where_phrase(e, 1), d=D[1]))
        emit(f"{prefix}x{i:03d}", t, dict(metric=m, op="value", entities=[("state", x[1])], period=D[2:], dim=None), "unauthorized", SE)
    ids = sorted({q["intent"] for q in Q}); strata = {}
    for i in ids: strata.setdefault(i[len(prefix)], []).append(i)
    cal = set()
    for k, v in strata.items():
        r.shuffle(v); cal |= set(v[: round(len(v) * .4)])
    for q in Q: q["split"] = "cal" if q["intent"] in cal else "test"
    with open(out, "w") as f:
        for q in Q: f.write(json.dumps(q, ensure_ascii=False) + "\n")
    with open(review, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["qid","split","lang","kind","scope","question","metric","op","entities","period","compare_period","dim","k","dir","grain","ok(y/n)","note"])
        for q in Q:
            g = q["gold"] or {}
            w.writerow([q["qid"],q["split"],q["lang"],q["kind"],",".join(q["scope"] or []),q["q"],g.get("metric"),g.get("op"),g.get("entities"),g.get("period"),g.get("compare_period"),g.get("dim"),g.get("k"),g.get("dir"),g.get("grain"),"",""])
    print(len(Q), {k: sum(q["kind"] == k for q in Q) for k in ("answerable","unanswerable","unauthorized")}, {s: sum(q["split"] == s for q in Q) for s in ("cal","test")})
if __name__ == "__main__":
    main()
