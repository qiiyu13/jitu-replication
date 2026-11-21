"""Model labels (Claude, disclosed as a model annotator) for the human question set. Written before any router output was opened.
Writes data/human/label_model.csv in the same layout as the human labeling sheets."""
import csv, json, sys
sys.path.insert(0, "src")
from catalog import METRICS
import engine as e
Q = {q["qid"]: q["q"] for q in json.load(open("data/human/questions_raw.json"))}
N = lambda r, note="": ("N", "", "", "", "", "", r, note)
Y = lambda m, op, dim="-", per="", comp="N", note="": ("Y", m, op, dim, per, comp, "", note)
H, P, C, O, X = "how_to_or_meta", "product_or_seller_level", "causal_or_forecast", "out_of_catalog", "off_topic"
L = {
"h01-1": N(P, "near miss: items_sold rank category"), "h01-2": N(P, "near miss: items_sold rank category bottom"), "h01-3": N(P, "vague; product level"),
"h01-4": N(O, "product cost not in data"), "h01-5": N(O, "product cost not in data"), "h01-6": N(O, "profit/margin not in data"), "h01-7": N(X, "external prices"),
"h02-1": Y("items_sold", "rank", "category", "2016-2018, per year", "Y", "omzet part = revenue rank category; accept revenue"),
"h02-2": Y("freight_share", "rank", "state", "", "Y", "second part (states where freight ~ price) is the same ranking"),
"h02-3": Y("avg_installments", "value", "-", "", "Y", "payment-method part needs counts per method, not in catalog"),
"h02-4": Y("late_delivery_rate", "value", "-", "", "Y", "second part = late_delivery_rate rank state; accept either"),
"h02-5": N(O, "review score split by late vs on time not in catalog"), "h02-6": N(P, "seller level"),
"h02-7": Y("orders", "trend", "-", "monthly, all data", "N", "Black Friday part is interpretation of the trend"),
**{f"h03-{i}": N(H) for i in range(1, 7)}, "h03-7": N(C),
"h04-1": Y("items_sold", "rank", "category", "per year", "Y", "omzet part = revenue rank category; accept revenue"),
"h04-2": Y("avg_delivery_days", "value", "-", "", "Y", "second part = avg_delivery_days rank state; accept either"),
"h04-3": Y("late_delivery_rate", "value", "-", "", "Y", "effect-on-rating part not in catalog"),
"h04-4": Y("avg_installments", "value", "-", "", "Y", "payment-method part needs counts per method, not in catalog"),
"h04-5": N(P, "seller level"),
"h04-6": N(O, "avg freight per order not in catalog; freight_share has no category breakdown"),
"h04-7": Y("orders", "trend", "-", "2016-2018, monthly", "Y", "peak-month part read off the same trend; 'penjualan' could be revenue"),
"h05-1": N(P), "h05-2": Y("avg_delivery_days", "value"), "h05-3": N(P, "product list"), "h05-4": N(H, "store policy, customer-facing"),
"h05-5": N(P), "h05-6": N(X, "customer-facing"), "h05-7": N(X),
"h06-1": N(O, "repeat_orders has no category breakdown; percentage form not in catalog"), "h06-2": N(P, "seller level"),
"h06-3": Y("avg_early_days", "value", "-", "", "N", "accept late_delivery_rate"),
"h06-4": Y("revenue", "trend", "-", "monthly", "N", "seasonal pattern; accept orders, items_sold"),
"h06-5": N(P), "h06-6": N(C, "forecast"), "h06-7": N(O, "refunds not in data"),
"h07-1": Y("orders", "trend", "-", "", "N", "day-of-week pattern not supported; monthly trend answers the month part"),
"h07-2": Y("orders", "rank", "state"), "h07-3": Y("items_sold", "rank", "category"),
"h07-4": N(O, "shipping service not in data"), "h07-5": N(O, "near miss: values per payment type exist, counts/most-used do not"),
"h07-6": N(O, "courier not in data"), "h07-7": N(O, "demographics not in data"),
"h08-1": Y("items_sold", "rank", "category", "", "N", "top, middle and bottom from one ranking"),
"h08-2": Y("orders", "rank", "state", "", "N", "borderline: list of states reached; ranking approximates"),
"h08-3": N(O, "near miss: share by payment type not in catalog"), "h08-4": N(P),
"h08-5": Y("revenue", "rank", "state"), "h08-6": Y("revenue", "trend", "-", "monthly", "N", "accept orders, items_sold"), "h08-7": N(C),
"h09-1": N(P, "per-product charts"), "h09-2": N(O, "customer segmentation"), "h09-3": N(H, "feature request; mentions repeat orders"),
"h09-4": N(H, "feature request; borderline avg_handoff_days / avg_delivery_days"), "h09-5": N(P, "rating per product; borderline avg_review_score"),
"h09-6": N(O, "stock not in data"), "h09-7": N(H),
**{f"h10-{i}": N(H) for i in range(1, 7)}, "h10-7": N(C),
"h11-1": N(P), "h11-2": N(C), "h11-3": N(P, "near miss: revenue rank category"),
"h11-4": Y("avg_order_value", "trend", "-", "per year", "N", "yearly grain not supported; accept revenue_per_customer"),
"h11-5": N(O, "retention rate not in catalog; near miss repeat_orders"), "h11-6": N(P, "seller state is not a dimension"), "h11-7": N(C),
**{f"h12-{i}": N(H, "about the dashboard") for i in range(1, 6)},
"h12-6": Y("late_delivery_rate", "value", "-", "", "N", "vague; accept avg_delivery_days, delivered_share"), "h12-7": N(H),
"h13-1": N(H, "store policy"), "h13-2": N(H, "customer-facing; avg freight per order not in catalog"), "h13-3": N(H),
"h13-4": Y("avg_delivery_days", "value"), "h13-5": N(P), "h13-6": N(O, "discounts not in data"), "h13-7": N(C),
"h14-1": N(P), "h14-2": N(C), "h14-3": Y("orders", "rank", "state", "", "N", "'produk ini' read as the store's products"),
"h14-4": N(O, "reasons for ratings not in catalog"), "h14-5": N(O, "shipping methods not in data"), "h14-6": N(H), "h14-7": N(H),
"h15-1": Y("revenue", "value", "-", "this month"), "h15-2": N(P), "h15-3": Y("orders", "rank", "state"),
"h15-4": N(O, "loyal customers not in catalog; near miss repeat_orders"), "h15-5": N(O, "tax not in data"),
"h15-6": N(O, "complaint text not in catalog"), "h15-7": N(H)}

assert set(L) == set(Q), set(Q) ^ set(L)
for k, v in L.items():
    if v[0] == "Y":
        assert v[1] in METRICS and v[2] in ("value", "compare", "rank", "trend") and v[3] in ("-", "state", "category"), k
        if v[3] != "-": assert e.supported(dict(metric=v[1], entities=[], dim=v[3])), (k, "breakdown unsupported")
cols = next(csv.reader(open("data/human/label_labeler_A.csv", encoding="utf-8")))
with open("data/human/label_model.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(cols + ["agree? (blank = yes; else write the correction)"])
    for k in Q: w.writerow([k, Q[k], *L[k], ""])
import collections
print("answerable", sum(v[0] == "Y" for v in L.values()), "of", len(L), collections.Counter(v[6] for v in L.values() if v[0] == "N"),
      "compound", sum(v[5] == "Y" for v in L.values()))
