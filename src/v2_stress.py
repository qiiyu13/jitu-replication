"""Stress test of v2 text: questions whose gold is the qualified look-alike, on lookalike-48, and alias overlap check."""
import json, sys
sys.path.insert(0, "src")
sys.argv = ["x", "stress"]
import routers as R
from catalog import catalogs, METRICS
exec(open("src/v2.py").read().split("def job(a):")[0].split("split = sys.argv[1]\n")[1].replace("import analyze as A, engine as e, routers as R, orclient as o", "import orclient as o"))
PH = {"revenue_delivered": ("omzet dari pesanan yang sudah terkirim", "revenue from delivered orders"),
 "orders_delivered": ("jumlah pesanan yang sudah sampai", "number of delivered orders"),
 "freight_delivered": ("ongkir khusus pesanan terkirim", "freight on delivered orders only"),
 "avg_order_value_with_freight": ("rata-rata nilai pesanan termasuk ongkir", "average order value including freight"),
 "avg_review_score_delivered": ("rata-rata rating pesanan yang sudah terkirim", "average rating for delivered orders"),
 "avg_delivery_days_on_time": ("rata-rata lama kirim untuk pesanan tepat waktu", "average delivery time for on-time orders"),
 "cancelled_paid_orders": ("pesanan batal setelah pembayaran disetujui", "orders cancelled after payment approval"),
 "late_rate_all_orders": ("persentase telat dari seluruh pesanan", "late rate over all orders")}
F = (["berapa {m} bulan lalu?", "tolong cek {m} di SP tahun ini", "{m} kuartal lalu berapa?"], ["what was {m} last month?", "show me {m} in SP this year", "{m} last quarter?"])
ids = catalogs()["lookalike-48"]; res = {}
for s in ("jev", "haiku55", "msd"):
    for ver, ins, cf in (("v1", R.I_METRIC, R.crit_metric), ("v2", I_M, crit)):
        items = [(m, F[L][i].format(m=PH[m][L])) for m in PH for L in (0, 1) for i in range(3)]
        def one(x):
            m, q = x; sl = R.shortlist(q, ids)
            if m not in sl: return (m, q, "miss", None)
            r = R.decide(R.DECISION[s], q, ins, cf(sl)) if s in R.DECISION else R.llm(s, q, ins, cf(sl))
            return (m, q, r["choice"], r["conf"])
        with TP(8) as ex: out = list(ex.map(one, items))
        ok = sum(a == c for a, _, c, _ in out); base = sum(METRICS[a]["partner_of"] == c for a, _, c, _ in out)
        res[f"{s}|{ver}"] = dict(correct=ok, n=len(out), chose_plain_base=base, shortlist_miss=sum(c == "miss" for _, _, c, _ in out))
        print(s, ver, res[f"{s}|{ver}"])
json.dump(res, open("results/v2_stress.json", "w"), indent=1)
print("spent", o.spent())
