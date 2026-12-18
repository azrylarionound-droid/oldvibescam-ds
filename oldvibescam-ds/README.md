# OldVibesCam — Data (DS1) · Capstone A26-CS224

Data bersih dan sintetis untuk website penyewaan kamera OldVibesCam: dashboard real-time dan sistem rekomendasi kamera.

## Struktur

```
notebooks/
  01_data_collection_cleaning.ipynb   data asli → bersih & anonim (DS1)
  02_synthetic_data_generation.ipynb  data sintetis yang meniru pola asli + label rekomendasi (DS1)
  03_business_questions_eda.ipynb     pertanyaan bisnis BQ1–BQ6 + EDA + rekomendasi pemilik (DS2)
  04_demand_forecasting.ipynb         prediksi permintaan mingguan per tipe, BQ7 (DS2)
src/oldvibes_ds/                      kode analisis & prediksi (data.py, analysis.py, forecast.py)
tests/                                uji otomatis DS2 (test_ds2.py)
run_check.py                          menjalankan semua hasil DS2 tanpa notebook (hanya numpy)
data/
  raw/          ⚠️ jawaban Google Form (ADA DATA PRIBADI) — tidak di-commit
  processed/    cameras.csv, bookings_clean.csv, booking_items_clean.csv, cleaning_log.csv
  synthetic/    customers_dummy.csv, bookings.csv, booking_items.csv, customer_needs.csv,
                customer_needs_validasi_pemilik.xlsx
  analysis/     tabel hasil analisis BQ1–BQ7 (CSV untuk dasbor DS1)
  forecast/     prediksi_permintaan_mingguan.csv (prediksi 4 minggu ke depan)
docs/
  kamus_data.md
```

## Cara menjalankan

**Lokal:** `pip install -r requirements.txt`, taruh `OldVibesCam_Booking_Form_Jawaban.xlsx` di `data/raw/`, lalu jalankan notebook 01 kemudian 02 (*Run all*).

**Google Colab:** upload folder ini ke Drive (atau clone repo), buka notebook 01, *Run all*. Kalau file mentah belum ada, notebook akan meminta upload. Lanjut notebook 02.

Seed tetap (`SEED = 42`), jadi hasilnya selalu sama.

## Ringkasan hasil

| Data | Jumlah |
|---|---|
| Booking asli bersih | 313 (dari 340 baris form; 18 kosong, 9 duplikat) · 268 customer anonim |
| Booking sintetis | 1.069 + 10 skenario uji · Des 2025 – Des 2026 · 450 customer |
| Kebutuhan berlabel | 800 (+ 30 sampel validasi pemilik) |

Pola sintetis dikalibrasi dari data asli: pangsa kamera, hari ramai (Jumat–Sabtu), durasi (±80% harian, ±20% paket 6 jam), dan jarak pemesanan (median 2–3 hari). Tidak ada booking yang melebihi stok, kecuali yang ditandai `skenario_uji`.

## Perlu dikonfirmasi ke pemilik

1. **Stok:** data form asli menunjukkan 24 hari-kamera yang melebihi stok (terutama IXUS 125/230). Apakah unitnya lebih dari 1, atau sebagian isian form tidak jadi menyewa?
2. **Harga:** sewa beberapa hari tanpa diskon? Digicam/Instax yang disewa 6 jam tetap dikenai harga 24 jam?
3. **Model Nikon Coolpix** yang disewakan (spesifikasinya sementara masih nilai tipikal).
4. **Kota operasional** (untuk kolom `kota`).
5. **Aturan rekomendasi:** isi `customer_needs_validasi_pemilik.xlsx`.
6. Tiga pasang baris form dengan timestamp identik (baris 234/295, 291/324, 294/325). Apakah itu tanda manual untuk hari ke-2 sewa 2 hari?

## Catatan untuk tim

- **DS2:** model rekomendasi kamera (memakai `customer_needs.csv` tanpa baris `skenario_uji`) dimiliki **AE (Farhan, repo `farhanaldank-hub/oldvibescam-ai`)**. Catatan DS1 untuk AE: label berasal dari aturan, jadi baseline rule-based akan terlihat kuat; laporkan juga Hit@1/NDCG@3 terhadap `label_kamera_utama` dan hasil uji pemilik. DS2 mengerjakan analisis bisnis dan prediksi permintaan (lihat bagian DS2 di bawah).
- **FS/AE:** skema memakai `bookings` + `booking_items`, karena satu pesanan bisa berisi beberapa kamera. Aturan hari pemakaian stok ada di `docs/kamus_data.md` dan harus sama di cek ketersediaan API.

## DS2 — Analisis bisnis & prediksi permintaan

**DS2 memiliki:** (1) analisis pertanyaan bisnis dari data booking asli, (2) prediksi permintaan mingguan per tipe kamera, dan (3) tabel hasil untuk dasbor DS1/FS. Model **rekomendasi kamera dimiliki AE** (Farhan, repo `farhanaldank-hub/oldvibescam-ai`), bukan DS2.

### Pertanyaan bisnis

| Kode | Pertanyaan |
|---|---|
| BQ1 | Kamera/tipe mana yang paling diminati dan paling menghasilkan, absolut dan per unit? |
| BQ2 | Bagaimana tren permintaan dan kapan musim ramai (bulan, hari dalam minggu)? |
| BQ3 | Seberapa sering permintaan melebihi stok, di kamera mana? |
| BQ4 | Bagaimana pola paket (6 jam vs harian) dan kontribusinya ke pendapatan? |
| BQ5 | Berapa hari sebelum sewa customer memesan (lead time)? |
| BQ6 | Seberapa banyak customer yang menyewa lagi (repeat)? |
| BQ7 | Berapa permintaan per tipe kamera minggu depan, dan apakah stok cukup? |

BQ1–BQ6 dijawab di notebook `03`, BQ7 di notebook `04`. Logika ada di `src/oldvibes_ds/` (`data.py`, `analysis.py`, `forecast.py`) dan diuji di `tests/test_ds2.py`; notebook hanya memanggilnya, menampilkan, dan menjelaskan.

### Cara menjalankan

**Google Colab:** buka `notebooks/03_business_questions_eda.ipynb`, ganti `REPO_URL` di sel setup dengan URL repo tim (atau upload/clone repo ke `/content`), lalu *Run all*. Lanjut ke `04_demand_forecasting.ipynb`.

**Lokal:**

```
pip install -r requirements.txt
python run_check.py                       # semua hasil DS2 + tulis CSV (hanya butuh numpy)
python -m unittest discover -s tests      # uji otomatis
```

### Temuan utama (data asli, status valid)

- 316 item sewa dari 311 booking, 266 customer, pendapatan **Rp22.150.000**.
- **Canon M10** (2 unit): 116 sewa, 43,8% pendapatan, Rp4,85 jt/unit. Per unit paling padat: **IXUS 230 HS** (79 sewa) dan **IXUS 125 HS** (70 sewa), utilisasi ±16%. Fujifilm X-A3 hanya 10 sewa, Instax 9, Coolpix 9, Sony W810 23.
- Per tipe: digicam 181 sewa (4 unit), mirrorless 126 (3 unit), instan 9 (1 unit).
- Hari ramai: Sabtu (75) dan Jumat (59). Musim ramai: September–November 2026 (±43–44 sewa/bulan). Jan–Mar 2026 tidak ada data (celah, bukan permintaan nol).
- **24 hari-kamera** melebihi stok: IXUS 125 = 7, IXUS 230 = 7, M10 = 6, X-A3 = 2, W810 = 2 (perlu konfirmasi pemilik).
- Paket harian 82% sewa dan 87% pendapatan; paket 6 jam 17% sewa.
- Lead time median 2 hari, ±61% memesan paling lama H-3, persentil 75 = 6 hari.
- Repeat: 34 dari 266 customer (12,8%) menyewa lagi, menghasilkan 79 booking.

Rekomendasi lengkap (tambah unit digicam setara IXUS sebelum musim ramai, promosi X-A3/Instax/Coolpix, promo hari Selasa/Kamis, booking lebih awal, program loyalitas) ada di notebook `03`, bagian 10. Penyebab musim ramai (mis. wisuda) masih asumsi.

### Hasil model prediksi (BQ7)

Walk-forward satu minggu ke depan pada 8 minggu terakhir dari 28 minggu data asli (2026-05-04 s.d. 2026-11-09), per tipe-minggu. Metrik makin kecil makin baik. Hasil dari notebook `04` yang dijalankan di Colab (scikit-learn); `python run_check.py` menghasilkan baris yang sama tanpa RF/GBR.

| Model | Fitur | MAE | RMSE | WAPE | Bias |
|---|---|---|---|---|---|
| `ma4` (rata-rata 4 minggu) | – | **1,646** | 2,401 | 43,9% | −0,479 |
| Gradient Boosting | dasar | 1,776 | 2,617 | 47,4% | −1,107 |
| Random Forest | dasar | 1,803 | 2,660 | 48,1% | −1,072 |
| Random Forest | rekayasa | 1,863 | 2,683 | 49,7% | −0,514 |
| Ridge | rekayasa | 1,984 | 2,556 | 52,9% | −0,287 |
| Ridge | dasar | 2,153 | 3,202 | 57,4% | −1,454 |
| Gradient Boosting | rekayasa | 2,181 | 3,199 | 58,2% | −0,604 |
| `naive` (sama dengan minggu lalu) | – | 2,250 | 3,189 | 60,0% | −0,333 |

**Dampak feature engineering:** fitur rekayasa memperbaiki Ridge (MAE 2,153 → 1,984) dan mengurangi bias RF (−1,07 → −0,51), tetapi memperburuk RF dan GBR dalam MAE. Dengan hanya 72 baris latih, fitur tambahan mudah membuat model pohon *overfit*. Di data sintetis (50 minggu, uji 12 minggu) justru `rf_rekayasa` terbaik (MAE 2,022 vs `ma4` 2,118), jadi fitur rekayasa bermanfaat ketika data cukup panjang.

**Model terpilih:** `ma4`, karena MAE terendah pada data asli. Dipakai untuk prediksi 4 minggu ke depan. Model dilatih ulang saat data bertambah; RF dengan fitur rekayasa kandidat pengganti.

### Keluaran untuk dasbor DS1

| File | Isi |
|---|---|
| `data/analysis/bq1_performa_kamera.csv` | performa tiap kamera (sewa, pendapatan, per unit, utilisasi) |
| `data/analysis/bq2_tren_bulanan.csv`, `bq2_pola_hari.csv` | tren bulanan (termasuk bulan kosong) dan pola hari |
| `data/analysis/bq3_overbooking.csv` | hari-kamera melebihi stok per kamera |
| `data/analysis/bq4_paket.csv`, `bq5_lead_time.csv`, `bq6_repeat.csv` | paket, lead time, repeat customer |
| `data/analysis/bq7_perbandingan_model.csv` | perbandingan model prediksi |
| `data/forecast/prediksi_permintaan_mingguan.csv` | prediksi 4 minggu per tipe: `minggu_mulai, tipe, model, prediksi_unit, batas_bawah, batas_atas, stok_unit, rata_hari_per_sewa, perkiraan_utilisasi, risiko_stok` |

Semua file dibuat ulang oleh `python run_check.py` atau oleh notebook `03` dan `04`.

### Keterbatasan

- Hanya **28 minggu** data asli untuk prediksi dan 8 minggu uji; selisih antar model bisa kebetulan, dan model belum melihat satu siklus tahunan penuh.
- Celah data Jan–Mar 2026 (hampir kosong sampai April) dan batas form 2026-11-19 membuat periode latih dibatasi 2026-05-04 s.d. 2026-11-09.
- Permintaan **instan** hampir nol (2 unit dalam 28 minggu), jadi prediksinya ±0.
- Data berasal dari Google Form: bisa memuat booking yang belum dikonfirmasi atau tidak jadi; permintaan yang gagal karena stok habis tidak tercatat.
- Pita ketidakpastian diambil dari galat 8 minggu uji, jadi kasar. Latih ulang seiring data bertambah.
- Uji di data sintetis hanya *sanity check*, karena polanya dibuat DS1.

### Catatan privasi

`data/raw/` (jawaban Google Form dengan nama, nomor HP, dan Instagram customer) **di-ignore Git dan tidak boleh di-commit**. Jangan pernah meng-commit file `OldVibesCam_Booking_Form*.xlsx`. Semua notebook DS2 hanya membaca `data/processed/` dan `data/synthetic/`, yang sudah dianonimkan.
