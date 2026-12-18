# Kamus Data — OldVibesCam (Capstone A26-CS224)

Versi 1 · 7 Des 2026 · disusun dari notebook `01_data_collection_cleaning` dan `02_synthetic_data_generation`.

## Konvensi

| Hal | Aturan |
|---|---|
| Prefix ID | `R` = data asli (dari Google Form), `S` = sintetis, `T` = skenario uji. Contoh: `BK-R0001`, `BK-S00001`, `BK-T001` |
| Tanggal | `YYYY-MM-DD`; waktu `YYYY-MM-DD HH:MM:SS` (WIB, tanpa zona waktu) |
| Uang | Rupiah, bilangan bulat tanpa titik |
| Daftar dalam satu sel | dipisah `\|` (contoh `CAM-05\|CAM-07`) |
| Hari pemakaian stok | `tgl_mulai` s.d. `tgl_mulai + durasi_hari − 1`; paket 6 jam/campuran memakai +1 hari. **Dipakai sama** di notebook, cek ketersediaan API, dan kalender dashboard |
| Status booking | `menunggu_konfirmasi` → `dikonfirmasi` → `berlangsung` → `selesai`; atau `dibatalkan`. Data asli juga punya `data_tidak_lengkap` |
| Skenario uji | Baris dengan `skenario_uji` terisi **jangan dipakai** untuk analisis, KPI, atau melatih model |

## Relasi

```
customers (customer_id) 1 ──< bookings (booking_id) 1 ──< booking_items >── 1 cameras (camera_id)
customer_needs berdiri sendiri (data latih/uji rekomendasi), labelnya merujuk camera_id
```

Satu booking bisa berisi lebih dari satu kamera, jadi `camera_id` ada di `booking_items`, **bukan** di `bookings`. Ini berbeda dengan draf skema awal di workflow.

---

## `cameras.csv` (7 baris, data asli)

| Kolom | Tipe | Keterangan |
|---|---|---|
| camera_id | text, PK | `CAM-01` … `CAM-07` |
| model | text | Nama model |
| brand | text | Canon / Fujifilm / Sony / Nikon |
| tipe | text | `mirrorless` / `digicam` / `instan` |
| megapixel | float | Resolusi efektif |
| jenis_sensor | text | `CMOS` / `CCD` (CCD sering dicari untuk tampilan "vintage") |
| ukuran_sensor | text | `APS-C`, `1/2.3 inci`, `1/5 inci` |
| video_res | text | `1080p` / `720p` / `tidak_ada` |
| video_max_p | int | 1080 / 720 / 0 (versi angka untuk fitur model) |
| berat_g | int | Berat (gram, termasuk baterai bila tersedia) |
| zoom_optik_x | float | Zoom optik (mirrorless: rasio lensa kit) |
| layar_flip_selfie | bool | Layar bisa dibalik untuk selfie/vlog |
| wifi | bool | Ada Wi-Fi/transfer ke HP |
| cetak_instan | bool | Bisa langsung mencetak foto |
| harga_6jam | int, null | Harga paket 6 jam; kosong = tidak ada paket 6 jam |
| harga_sewa_harian | int | Harga 24 jam |
| tarif_6jam_dipakai | int | Harga yang dikenakan untuk sewa ≤ 6 jam (= harga 24 jam bila tidak ada paket 6 jam) — **asumsi** |
| stok_unit | int | Jumlah unit (total 8) |
| tag_kegunaan | text list | Draf tag kegunaan — konfirmasi pemilik |
| spek_terverifikasi | bool | `False` untuk Nikon Coolpix (model persis belum diketahui) |
| sumber_spek | text | URL sumber spesifikasi |

## `bookings_clean.csv` (313 baris, data asli dianonimkan) dan `bookings.csv` (1.079 baris, sintetis)

| Kolom | Tipe | Keterangan |
|---|---|---|
| booking_id | text, PK | |
| customer_id | text, FK | `CUST-R…` (asli, berurutan, tidak bisa ditelusuri balik) / `CUST-S…` (sintetis) |
| created_at | datetime | Waktu customer mengisi form / memesan |
| tgl_mulai | date | Tanggal mulai sewa |
| tgl_selesai | date | Tanggal kembali (`tgl_mulai + durasi_hari`; paket 6 jam = hari yang sama) |
| jam_mulai | `HH:MM`, null | Hanya untuk paket 6 jam bila diketahui |
| paket | text | `harian` / `6jam` / `campuran` (mis. 2 hari 6 jam) |
| durasi_hari | int | Jumlah blok 24 jam |
| jumlah_paket_6jam | int | Jumlah blok 6 jam |
| durasi_jam | int | `durasi_hari×24 + jumlah_paket_6jam×6` |
| hari_pakai_stok | int | Jumlah hari kalender yang memakai stok |
| jumlah_unit | int | Jumlah kamera dalam booking |
| total_harga | int | Σ subtotal item |
| status | text | Lihat konvensi |
| lead_time_hari | int | Hari antara pemesanan dan mulai sewa |
| tanggal_diragukan | bool | *(asli saja)* tanggal sewa sebelum tanggal isi form dan tidak bisa diperbaiki otomatis |
| row_excel | int | *(asli saja)* nomor baris di file form mentah, untuk audit |
| skenario_uji | text, null | *(sintetis saja)* `bentrok_stok`, `tanggal_terbalik`, `tanggal_kosong`, `kamera_tidak_ada`, `durasi_nol` |
| sumber | text | `asli` / `sintetis` |

## `booking_items_clean.csv` / `booking_items.csv`

| Kolom | Tipe | Keterangan |
|---|---|---|
| item_id | text, PK | |
| booking_id | text, FK | |
| camera_id | text, FK | |
| qty | int | Selalu 1 (satu baris per unit) |
| subtotal | int | `durasi_hari × harga_sewa_harian + jumlah_paket_6jam × tarif_6jam_dipakai` |
| diganti_dari | text, null | *(sintetis)* kamera yang semula diminta tetapi penuh; berguna untuk insight "permintaan tak terlayani" |

## `customers_dummy.csv` (450 baris, sintetis)

| Kolom | Tipe | Keterangan |
|---|---|---|
| customer_id | text, PK | `CUST-S0001` … |
| nama_dummy | text | Nama fiktif (Faker `id_ID`), hanya untuk tampilan demo |
| segmen | text | `SMA` / `mahasiswa` / `kreator` |
| kota | text | Sementara `Dalam kota` / `Luar kota` — ganti dengan nama kota setelah dikonfirmasi |
| terdaftar_at | datetime | Sebelum booking pertama |
| jumlah_booking | int | Booking sintetis non-uji |

## `customer_needs.csv` (800 baris, sintetis berlabel)

| Kolom | Tipe | Keterangan |
|---|---|---|
| need_id | text, PK | `ND-0001` … |
| segmen | text | Seperti di customers |
| jenis_acara | text | `wisuda` / `acara_sekolah` / `konten` / `travel` / `lainnya` — **sama dengan enum kontrak API** |
| tujuan_foto | text | `potret`, `foto_grup`, `selfie`, `pemandangan`, `vlog`, `estetik_vintage`, `panggung_jarak_jauh`, `cetak_langsung` |
| prioritas_kualitas | text | `rendah` / `sedang` / `tinggi` |
| butuh_video | bool | |
| anggaran_per_hari | int | Anggaran per paket sewa (harian: dibanding harga 24 jam; 6 jam: dibanding tarif 6 jam) |
| paket | text | `harian` / `6jam` |
| durasi_hari | int | 0 untuk paket 6 jam |
| label_kamera_relevan | text list | 0–3 camera_id yang relevan, urut dari paling cocok |
| label_kamera_utama | text, null | Kamera paling cocok (untuk Hit@1 / NDCG) |
| jumlah_label | int | 0–3 |
| sumber_label | text | `aturan` / `aturan+noise` |
| skenario_uji | text, null | `anggaran_di_bawah_termurah` |
| catatan | text, null | `tidak_ada_kamera_sesuai_kriteria` bila label kosong → API harus mengembalikan pesan, bukan error |

## `customer_needs_validasi_pemilik.xlsx`

30 sampel (6 per jenis acara) dengan nama kamera yang mudah dibaca. Pemilik mengisi kolom **setuju (ya/tidak)**, **kamera yang lebih tepat**, dan **catatan**. Hasilnya dipakai untuk mengoreksi matriks `AFINITAS` di notebook 02.

## `cleaning_log.csv`

Jejak setiap perbaikan pada data asli: `row_excel`, `langkah` (`buang_baris_kosong`, `unit`, `durasi`, `tanggal`, `duplikat`), `keterangan`.
