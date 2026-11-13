"""Build data/olist.db: one row per order and one row per item, cut at FRESH."""
import csv, os, sqlite3, collections
from datetime import datetime as D
FRESH = "2018-08-21"   # last day with steady order volume; TODAY is the next day
TODAY = "2018-08-22"
R = "data/olist/"
def rows(n): return csv.DictReader(open(R + n, encoding="utf-8-sig"))
def ts(s): return D.strptime(s, "%Y-%m-%d %H:%M:%S") if s else None
def hours(a, b): return (b - a).total_seconds() / 3600 if a and b else None
def main():
    p = "data/olist.db"
    if os.path.exists(p): os.remove(p)
    db = sqlite3.connect(p)
    cust = {r["customer_id"]: r for r in rows("olist_customers_dataset.csv")}
    prod = {r["product_id"]: r for r in rows("olist_products_dataset.csv")}
    sell = {r["seller_id"]: r for r in rows("olist_sellers_dataset.csv")}
    en = {r["product_category_name"]: r["product_category_name_english"] for r in rows("product_category_name_translation.csv")}
    orders = sorted(rows("olist_orders_dataset.csv"), key=lambda r: r["order_purchase_timestamp"])
    pay = collections.defaultdict(list); rev = collections.defaultdict(list); it = collections.defaultdict(list)
    for r in rows("olist_order_payments_dataset.csv"): pay[r["order_id"]].append(r)
    for r in rows("olist_order_reviews_dataset.csv"): rev[r["order_id"]].append(r)
    for r in rows("olist_order_items_dataset.csv"): it[r["order_id"]].append(r)
    db.executescript("""
    create table orders_fact(order_id text primary key, day text, status text, customer_unique_id text, customer_state text,
      n_items int, price real, freight real, payment_value real, pay_credit_card real, pay_boleto real, pay_voucher real, pay_debit_card real,
      max_installments int, weight_g real, n_sellers int, review_score real, has_comment int, review_response_hours real,
      approval_hours real, handoff_days real, delivery_days real, estimated_days real, early_days real, is_late int, is_first_purchase int);
    create table items_fact(order_id text, day text, status text, customer_state text, category text, product_id text,
      seller_id text, seller_state text, price real, freight real, weight_g real, photos real, volume_cm3 real);
    create index o1 on orders_fact(day, customer_state); create index i1 on items_fact(day, customer_state, category);
    """)
    seen = set()
    for o in orders:
        day = o["order_purchase_timestamp"][:10]
        if day > FRESH: continue
        c = cust[o["customer_id"]]; oid = o["order_id"]; I = it[oid]; P = pay[oid]; Rv = rev[oid]
        pt, ap, ca, de, es = (ts(o[k]) for k in ("order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date", "order_delivered_customer_date", "order_estimated_delivery_date"))
        # a delivery later than the data cut has not happened yet as of TODAY
        if de and de.strftime("%Y-%m-%d") > FRESH: de = None
        if ca and ca.strftime("%Y-%m-%d") > FRESH: ca = None
        s = lambda t: sum(float(x["payment_value"]) for x in P if x["payment_type"] == t)
        w = sum(float(prod[x["product_id"]]["product_weight_g"] or 0) for x in I)
        rs = [float(x["review_score"]) for x in Rv]
        rh = [h for h in (hours(ts(x["review_creation_date"]), ts(x["review_answer_timestamp"])) for x in Rv) if h is not None]
        d = hours(pt, de); e = hours(pt, es)
        first = c["customer_unique_id"] not in seen; seen.add(c["customer_unique_id"])
        db.execute("insert into orders_fact values(" + ",".join("?" * 26) + ")", (
            oid, day, o["order_status"], c["customer_unique_id"], c["customer_state"], len(I),
            sum(float(x["price"]) for x in I) if I else None, sum(float(x["freight_value"]) for x in I) if I else None,
            sum(float(x["payment_value"]) for x in P) if P else None, s("credit_card"), s("boleto"), s("voucher"), s("debit_card"),
            max((int(x["payment_installments"]) for x in P), default=None), w, len({x["seller_id"] for x in I}),
            sum(rs) / len(rs) if rs else None, int(any(x["review_comment_message"] for x in Rv)), rh[0] if rh else None,
            hours(pt, ap), (hours(ap, ca) / 24 if ap and ca else None), d / 24 if d is not None else None, e / 24 if e is not None else None,
            (e - d) / 24 if d is not None and e is not None else None, (int(de > es) if de and es else None), int(first)))
        for x in I:
            q = prod[x["product_id"]]; v = 1.0
            for k in ("product_length_cm", "product_height_cm", "product_width_cm"): v *= float(q[k] or 0)
            cat = en.get(q["product_category_name"], q["product_category_name"] or "unknown")
            db.execute("insert into items_fact values(" + ",".join("?" * 13) + ")", (oid, day, o["order_status"], c["customer_state"], cat, x["product_id"], x["seller_id"], sell[x["seller_id"]]["seller_state"], float(x["price"]), float(x["freight_value"]), float(q["product_weight_g"] or 0), float(q["product_photos_qty"] or 0), v))
    db.commit()
    print(db.execute("select count(*),min(day),max(day),sum(price),sum(payment_value),sum(status='delivered') from orders_fact").fetchone(), db.execute("select count(*),count(distinct category) from items_fact").fetchone())
    print(db.execute("select category,count(*) from items_fact group by 1 order by 2 desc limit 20").fetchall())
    print(db.execute("select customer_state,count(*) from orders_fact group by 1 order by 2 desc limit 30").fetchall())
main()
