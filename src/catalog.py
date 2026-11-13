"""Metric catalog for Olist. Each metric is one computable SQL aggregate.

The six experimental catalogs are nested selections of this pool:
distinct-N holds no look-alike pair; lookalike-N is half bases, half their partners.
"""
O, I = "orders_fact", "items_fact"
S = "o.status"
# id, label, definition, table, expr, aliases
BASE = [
 ("revenue","Revenue","Total price of items sold across all orders, excluding freight",I,"sum(price)","revenue;sales;omzet;pendapatan;penjualan"),
 ("orders","Orders","Number of orders placed, any status",O,"count(*)","orders;order count;pesanan;jumlah order;transaksi"),
 ("freight_total","Freight charged","Total freight charged to customers across all orders",I,"sum(freight)","freight;shipping;ongkir;ongkos kirim;biaya kirim"),
 ("avg_order_value","Average order value","Item revenue divided by number of orders that contain items",O,"sum(price)*1.0/count(price)","average order value;aov;basket size;rata-rata nilai pesanan;nilai rata-rata order"),
 ("avg_review_score","Average review score","Mean customer review score from 1 to 5",O,"avg(review_score)","review score;rating;nilai ulasan;skor ulasan;penilaian pelanggan"),
 ("avg_delivery_days","Average delivery time","Mean days from purchase to customer delivery",O,"avg(delivery_days)","delivery time;lead time;lama pengiriman;waktu kirim;durasi pengiriman"),
 ("cancelled_orders","Cancelled orders","Number of orders with status cancelled",O,"sum(status='canceled')","cancelled orders;cancellations;pesanan batal;order dibatalkan;pembatalan"),
 ("late_delivery_rate","Late delivery rate","Share of delivered orders that arrived after the estimated date",O,"avg(is_late)","late delivery rate;late rate;persentase terlambat;tingkat keterlambatan;rasio telat"),
 ("items_sold","Items sold","Number of item lines sold",I,"count(*)","items sold;units sold;barang terjual;unit terjual;jumlah item"),
 ("payment_value","Payment value","Total amount paid by customers, all payment types",O,"sum(payment_value)","payment value;amount paid;nilai pembayaran;total bayar;uang masuk"),
 ("active_customers","Active customers","Distinct customers who placed at least one order",O,"count(distinct customer_unique_id)","active customers;buyers;pelanggan aktif;pembeli;jumlah customer"),
 ("active_sellers","Active sellers","Distinct sellers with at least one item sold",I,"count(distinct seller_id)","active sellers;merchants;penjual aktif;seller aktif;jumlah penjual"),
 ("avg_item_price","Average item price","Mean price per item line",I,"avg(price)","average item price;unit price;harga rata-rata;rata-rata harga barang;harga per item"),
 ("avg_items_per_order","Items per order","Mean number of items in an order",O,"avg(nullif(n_items,0))","items per order;basket depth;item per pesanan;jumlah barang per order;isi keranjang"),
 ("review_count","Reviews received","Number of orders with a customer review",O,"count(review_score)","reviews;review count;jumlah ulasan;ulasan masuk;banyak review"),
 ("five_star_reviews","Five-star reviews","Number of orders reviewed with a score of 5",O,"sum(review_score=5)","five star;bintang lima;ulasan bintang 5;review sempurna;rating 5"),
 ("one_star_reviews","One-star reviews","Number of orders reviewed with a score of 1",O,"sum(review_score=1)","one star;bintang satu;ulasan bintang 1;review buruk;rating 1"),
 ("avg_review_response_hours","Review response time","Mean hours from review request to customer answer",O,"avg(review_response_hours)","review response time;waktu respon ulasan;lama balas survei;kecepatan isi ulasan;response survey"),
 ("avg_approval_hours","Payment approval time","Mean hours from purchase to payment approval",O,"avg(approval_hours)","approval time;waktu persetujuan;lama approval pembayaran;kecepatan verifikasi bayar;payment approval"),
 ("avg_handoff_days","Carrier handoff time","Mean days from approval to handing the parcel to the carrier",O,"avg(handoff_days)","handoff time;seller processing time;waktu serah ke kurir;lama proses seller;handling time"),
 ("delivered_share","Delivered order share","Share of orders with status delivered",O,"avg(status='delivered')","delivered share;completion rate;persentase terkirim;rasio selesai;tingkat penyelesaian"),
 ("late_deliveries","Late deliveries","Number of delivered orders that arrived after the estimated date",O,"sum(is_late)","late deliveries;delayed parcels;paket telat;jumlah keterlambatan;kiriman terlambat"),
 ("avg_estimated_days","Promised delivery time","Mean days from purchase to the estimated delivery date",O,"avg(estimated_days)","promised delivery time;delivery estimate;estimasi pengiriman;janji waktu kirim;perkiraan tiba"),
 ("avg_early_days","Days ahead of estimate","Mean days the delivery arrived before the estimated date",O,"avg(early_days)","days ahead of estimate;early arrival;selisih dari estimasi;lebih cepat dari janji;hari lebih awal"),
 ("credit_card_value","Credit card payments","Total amount paid by credit card",O,"sum(pay_credit_card)","credit card;kartu kredit;pembayaran kartu kredit;cc value;nilai kartu kredit"),
 ("boleto_value","Boleto payments","Total amount paid by boleto bank slip",O,"sum(pay_boleto)","boleto;bank slip;pembayaran boleto;slip bank;nilai boleto"),
 ("voucher_value","Voucher payments","Total amount paid with vouchers",O,"sum(pay_voucher)","voucher;kupon;pembayaran voucher;pemakaian voucher;nilai voucher"),
 ("debit_card_value","Debit card payments","Total amount paid by debit card",O,"sum(pay_debit_card)","debit card;kartu debit;pembayaran debit;nilai debit;debit value"),
 ("avg_installments","Average instalments","Mean number of payment instalments per order",O,"avg(max_installments)","installments;instalments;cicilan rata-rata;tenor rata-rata;jumlah angsuran"),
 ("instalment_order_share","Instalment order share","Share of orders paid in more than one instalment",O,"avg(max_installments>1)","instalment share;share paid in instalments;persentase cicilan;porsi order cicilan;rasio angsuran"),
 ("multi_item_share","Multi-item order share","Share of orders containing more than one item",O,"avg(n_items>1)","multi item orders;bundle share;order banyak barang;persentase multi item;rasio keranjang besar"),
 ("multi_seller_orders","Multi-seller orders","Number of orders fulfilled by more than one seller",O,"sum(n_sellers>1)","multi seller orders;split orders;order multi penjual;pesanan banyak seller;order terpecah"),
 ("total_weight","Shipped weight","Total product weight in grams across orders",O,"sum(weight_g)","shipped weight;total weight;berat total;tonase kiriman;bobot barang"),
 ("avg_order_weight","Average order weight","Mean product weight in grams per order with items",O,"avg(nullif(weight_g,0))","average parcel weight;order weight;berat rata-rata pesanan;bobot rata-rata;berat per paket"),
 ("avg_package_volume","Average package volume","Mean product volume in cubic centimetres per item",I,"avg(volume_cm3)","package volume;item size;volume paket;ukuran barang;dimensi rata-rata"),
 ("avg_listing_photos","Listing photos sold","Mean number of listing photos on items sold",I,"avg(photos)","listing photos;product photos;jumlah foto produk;foto listing;foto per produk"),
 ("distinct_products","Products sold","Distinct products with at least one sale",I,"count(distinct product_id)","distinct products;catalogue breadth;produk terjual;variasi produk;sku aktif"),
 ("new_customers","New customers","Customers placing their first order",O,"sum(is_first_purchase)","new customers;first-time buyers;pelanggan baru;pembeli baru;akuisisi customer"),
 ("repeat_orders","Repeat orders","Orders from customers who bought before",O,"sum(1-is_first_purchase)","repeat orders;returning purchases;order berulang;pembelian ulang;repeat order"),
 ("freight_share","Freight share of sales","Freight divided by item revenue",O,"sum(freight)*1.0/sum(price)","freight ratio;shipping share;porsi ongkir;rasio ongkir terhadap penjualan;persentase ongkir"),
 ("revenue_per_customer","Revenue per customer","Item revenue divided by distinct customers",O,"sum(price)*1.0/count(distinct customer_unique_id)","revenue per customer;customer value;omzet per pelanggan;nilai per customer;belanja per pembeli"),
 ("orders_per_customer","Orders per customer","Orders divided by distinct customers",O,"count(*)*1.0/count(distinct customer_unique_id)","orders per customer;purchase frequency;frekuensi belanja;order per pelanggan;kekerapan beli"),
 ("revenue_per_seller","Revenue per seller","Item revenue divided by distinct sellers",I,"sum(price)*1.0/count(distinct seller_id)","revenue per seller;seller productivity;omzet per penjual;produktivitas seller;pendapatan per seller"),
 ("items_per_seller","Items per seller","Item lines divided by distinct sellers",I,"count(*)*1.0/count(distinct seller_id)","items per seller;seller volume;barang per penjual;volume per seller;item per toko"),
 ("unavailable_orders","Unavailable orders","Number of orders with status unavailable",O,"sum(status='unavailable')","unavailable orders;out of stock orders;order stok habis;pesanan tidak tersedia;gagal stok"),
 ("shipped_in_transit","Orders in transit","Number of orders with status shipped",O,"sum(status='shipped')","in transit;orders on the way;pesanan dalam perjalanan;paket di jalan;sedang dikirim"),
 ("commented_reviews","Reviews with comments","Number of orders whose review has a written comment",O,"sum(has_comment)","written reviews;reviews with comments;ulasan berkomentar;komentar pelanggan;review bertulisan"),
 ("positive_review_share","Positive review share","Share of reviewed orders scoring 4 or 5",O,"avg(review_score>=4)","positive review share;satisfaction rate;persentase ulasan positif;tingkat kepuasan;csat"),
]
# base id, partner id, label, definition, table, expr, aliases: differs from its base by one qualifier
PARTNERS = [
 ("revenue","revenue_delivered","Revenue, delivered orders","Total price of items sold in delivered orders only, excluding freight",I,"sum(case when status='delivered' then price end)","delivered revenue;realized sales;omzet terkirim;pendapatan pesanan selesai"),
 ("orders","orders_delivered","Orders, delivered","Number of orders with status delivered",O,"sum(status='delivered')","delivered orders;completed orders;pesanan terkirim;order selesai"),
 ("freight_total","freight_delivered","Freight charged, delivered orders","Total freight charged on delivered orders only",I,"sum(case when status='delivered' then freight end)","delivered freight;ongkir pesanan selesai;ongkir terkirim"),
 ("avg_order_value","avg_order_value_with_freight","Average order value, with freight","Item revenue plus freight divided by orders that contain items",O,"(sum(price)+sum(freight))*1.0/count(price)","aov with freight;rata-rata nilai pesanan termasuk ongkir;nilai order plus ongkir"),
 ("avg_review_score","avg_review_score_delivered","Average review score, delivered orders","Mean review score from 1 to 5 on delivered orders only",O,"avg(case when status='delivered' then review_score end)","delivered review score;rating pesanan selesai;nilai ulasan pesanan terkirim"),
 ("avg_delivery_days","avg_delivery_days_on_time","Average delivery time, on-time orders","Mean days from purchase to delivery, on-time orders only",O,"avg(case when is_late=0 then delivery_days end)","on-time delivery time;lama pengiriman tepat waktu;durasi kirim tidak telat"),
 ("cancelled_orders","cancelled_paid_orders","Cancelled orders, after approval","Number of cancelled orders whose payment had been approved",O,"sum(status='canceled' and approval_hours is not null)","cancelled after payment;batal setelah bayar;pembatalan setelah approval"),
 ("late_delivery_rate","late_rate_all_orders","Late delivery rate, all orders","Late deliveries divided by all orders, delivered or not",O,"sum(is_late)*1.0/count(*)","late over all orders;persentase telat dari semua pesanan;rasio telat semua order"),
 ("items_sold","items_sold_delivered","Items sold, delivered orders","Number of item lines in delivered orders",I,"sum(status='delivered')","delivered items;barang terkirim;unit pesanan selesai"),
 ("payment_value","payment_value_delivered","Payment value, delivered orders","Total amount paid on delivered orders only",O,"sum(case when status='delivered' then payment_value end)","delivered payments;pembayaran pesanan selesai;nilai bayar terkirim"),
 ("active_customers","active_customers_delivered","Active customers, delivered orders","Distinct customers with at least one delivered order",O,"count(distinct case when status='delivered' then customer_unique_id end)","customers with delivered orders;pelanggan pesanan terkirim;pembeli order selesai"),
 ("active_sellers","active_sellers_delivered","Active sellers, delivered orders","Distinct sellers with at least one delivered item",I,"count(distinct case when status='delivered' then seller_id end)","sellers with delivered items;penjual pesanan selesai;seller order terkirim"),
 ("avg_item_price","avg_item_price_delivered","Average item price, delivered orders","Mean price per item line in delivered orders",I,"avg(case when status='delivered' then price end)","delivered item price;harga rata-rata pesanan selesai;harga barang terkirim"),
 ("avg_items_per_order","avg_items_per_order_delivered","Items per order, delivered orders","Mean number of items in delivered orders",O,"avg(case when status='delivered' then nullif(n_items,0) end)","items per delivered order;item per pesanan selesai;barang per order terkirim"),
 ("review_count","review_count_commented_low","Reviews received, score under 3","Number of orders with a review scoring under 3",O,"sum(review_score<3)","low reviews;ulasan rendah;review di bawah 3"),
 ("five_star_reviews","five_star_reviews_delivered","Five-star reviews, delivered orders","Number of delivered orders reviewed with a score of 5",O,"sum(review_score=5 and status='delivered')","delivered five star;bintang lima pesanan selesai;rating 5 terkirim"),
 ("one_star_reviews","one_star_reviews_delivered","One-star reviews, delivered orders","Number of delivered orders reviewed with a score of 1",O,"sum(review_score=1 and status='delivered')","delivered one star;bintang satu pesanan selesai;rating 1 terkirim"),
 ("avg_review_response_hours","avg_review_response_hours_low","Review response time, low scores","Mean hours from review request to answer, scores under 3",O,"avg(case when review_score<3 then review_response_hours end)","response time low reviews;waktu respon ulasan rendah;lama balas review buruk"),
 ("avg_approval_hours","avg_approval_hours_boleto","Payment approval time, boleto","Mean hours from purchase to approval, orders with a boleto payment",O,"avg(case when pay_boleto>0 then approval_hours end)","boleto approval;persetujuan boleto;lama approval boleto"),
 ("avg_handoff_days","avg_handoff_days_late","Carrier handoff time, late orders","Mean days from approval to carrier, late orders only",O,"avg(case when is_late=1 then handoff_days end)","handoff late orders;waktu serah kurir pesanan telat;proses seller order terlambat"),
 ("delivered_share","delivered_share_paid","Delivered order share, approved orders","Share of approved orders with status delivered",O,"avg(case when approval_hours is not null then status='delivered' end)","delivered share approved;persentase terkirim dari order disetujui;rasio selesai setelah bayar"),
 ("late_deliveries","late_deliveries_over_3_days","Late deliveries, over 3 days","Number of orders delivered more than 3 days after the estimated date",O,"sum(early_days<-3)","very late deliveries;telat lebih dari 3 hari;keterlambatan parah"),
 ("avg_estimated_days","avg_estimated_days_delivered","Promised delivery time, delivered orders","Mean days from purchase to estimated date, delivered orders only",O,"avg(case when status='delivered' then estimated_days end)","promised time delivered;estimasi pesanan selesai;janji kirim order terkirim"),
 ("avg_early_days","avg_early_days_on_time","Days ahead of estimate, on-time orders","Mean days ahead of the estimated date, on-time orders only",O,"avg(case when is_late=0 then early_days end)","early arrival on-time;selisih estimasi tepat waktu;hari lebih awal order tidak telat"),
]
METRICS = {}
for b in BASE:
    METRICS[b[0]] = dict(id=b[0], label=b[1], desc=b[2], table=b[3], expr=b[4], aliases=b[5].split(";"), partner_of=None)
for p in PARTNERS:
    METRICS[p[1]] = dict(id=p[1], label=p[2], desc=p[3], table=p[4], expr=p[5], aliases=p[6].split(";"), partner_of=p[0])
GOLD = [b[0] for b in BASE[:8]]
SIZES = (16, 32, 48)

def catalogs():
    base = [b[0] for b in BASE]; assert len(base) == len(set(base)) and len(base) >= 48, len(base)
    pairs = {p[0]: p[1] for p in PARTNERS}; assert len(pairs) == 24
    out = {}
    for n in SIZES:
        out[f"distinct-{n}"] = base[:n]
        k = n // 2
        assert all(b in pairs for b in base[:k])
        out[f"lookalike-{n}"] = base[:k] + [pairs[b] for b in base[:k]]
    return out

def grams(s):
    s = " " + s.lower() + " "
    return {s[i:i + 3] for i in range(len(s) - 2)}

def similarity(ids):
    """Mean over metrics of the highest label+definition trigram Jaccard to any other metric."""
    g = {m: grams(METRICS[m]["label"] + " " + METRICS[m]["desc"]) for m in ids}
    return sum(max(len(g[a] & g[b]) / len(g[a] | g[b]) for b in ids if b != a) for a in ids) / len(ids)

if __name__ == "__main__":
    import sqlite3
    db = sqlite3.connect("data/olist.db")
    print(len(BASE), len(PARTNERS))
    for m in METRICS.values():
        v = db.execute(f"select {m['expr']} from {m['table']}").fetchone()[0]
        grp = db.execute(f"select customer_state, {m['expr']} from {m['table']} group by 1 limit 1").fetchone()
        print(f"{m['id']:34s} {v}")
        assert v not in (None, 0), m["id"]
    for k, v in catalogs().items():
        print(k, len(v), round(similarity(v), 3))
