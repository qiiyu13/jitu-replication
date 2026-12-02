# Instruksi pelabelan (sekitar 30–40 menit)

Terima kasih sudah membantu. Anda akan memberi label pada 105 pertanyaan yang ditulis orang untuk sebuah dashboard toko online. Tidak ada jawaban yang "diharapkan"; yang dibutuhkan adalah penilaian Anda sendiri.

## Konteks

Toko: marketplace besar di Brasil, data 2016–2018 (pesanan, produk dan kategori, harga dan ongkir, pembayaran, pengiriman, ulasan, penjual, lokasi per negara bagian).

Dashboard hanya bisa menjawab memakai **metrik yang ada di `catalog_for_labelers.csv`** (72 metrik, tiap metrik punya definisi). Angka dihitung untuk seluruh toko, dan bisa dipecah per **negara bagian**, per **kategori produk**, atau per **waktu**. Dashboard **tidak** bisa menjawab untuk satu produk atau satu penjual tertentu.

## File

- `sheet_C.csv`: isi file ini. Satu baris, satu pertanyaan. Jangan ubah kolom `qid` dan `question`, jangan ubah urutan.
- `catalog_for_labelers.csv`: daftar metrik. Buka berdampingan.

## Cara mengisi tiap kolom

| Kolom | Isi | Cara memutuskan |
|---|---|---|
| `answerable (Y/N)` | `Y` atau `N` | `Y` hanya jika ada metrik di katalog yang mengukur apa yang ditanyakan, untuk seluruh toko, per negara bagian, per kategori, atau per waktu. |
| `metric id` | id metrik persis seperti di katalog; kosong jika `N` | Pilih metrik yang definisinya paling cocok. Jika pertanyaan tidak menyebut syarat khusus (misalnya "yang sudah terkirim"), pilih metrik tanpa syarat. |
| `op` | `value`, `compare`, `rank`, `trend`; kosong jika `N` | `value` = satu angka. `compare` = membandingkan dua wilayah/kategori atau dua periode. `rank` = teratas/terbawah/mana yang paling. `trend` = pergerakan dari waktu ke waktu. |
| `dim` | `state` atau `category` jika `op` = `rank`; `-` untuk `op` lain; kosong jika `N` | Apa yang diurutkan: negara bagian atau kategori produk. |
| `period as written` | Kata-kata periode persis seperti di pertanyaan; kosong jika tidak ada | Contoh: "bulan lalu", "2016–2018". |
| `compound? (Y/N)` | `Y` atau `N` | `Y` jika pertanyaan menanyakan dua hal yang terpisah. Untuk pertanyaan seperti ini, beri label pada bagian **utama** yang bisa dijawab, dan tulis bagian kedua di `notes`. |
| `reason if N` | Hanya jika `N`, pilih satu (lihat di bawah). Kosong jika `Y`. | |
| `notes` | Bebas | Keraguan, bacaan lain yang juga masuk akal, bagian kedua dari pertanyaan ganda. |

### Alasan jika tidak bisa dijawab (`N`)

- `out_of_catalog`: tentang data toko, tetapi tidak ada metrik yang mengukurnya (misalnya laba, stok, modal).
- `product_or_seller_level`: menanyakan satu produk atau satu penjual tertentu, bukan kategori atau negara bagian.
- `causal_or_forecast`: menanyakan mengapa sesuatu terjadi, atau apa yang akan terjadi.
- `how_to_or_meta`: menanyakan cara melakukan sesuatu, saran, atau tentang dashboard itu sendiri.
- `off_topic`: bukan tentang data toko ini.

## Contoh (bukan dari 105 pertanyaan)

| Pertanyaan | answerable | metric id | op | dim | period | compound | reason |
|---|---|---|---|---|---|---|---|
| berapa omzet bulan lalu? | Y | revenue | value | - | bulan lalu | N | |
| negara bagian mana yg pesanannya paling banyak? | Y | orders | rank | state | | N | |
| kenapa penjualan turun? | N | | | | | N | causal_or_forecast |
| produk apa yang paling mahal? | N | | | | | N | product_or_seller_level |

## Selesai

Simpan sebagai CSV dengan nama yang sama dan kirim kembali. Pertanyaan dan label Anda akan dipublikasikan tanpa nama sebagai bagian dari data penelitian.
