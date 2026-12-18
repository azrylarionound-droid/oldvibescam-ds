"""Run every DS2 result without notebooks (numpy only) and write the forecast for the dashboard.
    python run_check.py
"""
import csv, json, os, sys
sys.path.insert(0, "src")
from oldvibes_ds import analysis as A, forecast as F
from oldvibes_ds.data import load_cameras, load_rentals

cams = load_cameras()
real = load_rentals(source="asli")
r = lambda d: {k: (round(v, 3) if isinstance(v, float) else v) for k, v in d.items()}
print(f"item sewa asli: {len(real)}")
print("BQ1:"); [print("  ", r(x)) for x in A.camera_performance(real, cams)]
print("BQ1 tipe:", [r(x) for x in A.by_type(real, cams)])
trend = A.monthly_trend(real)
print("BQ2 bulan kosong:", A.empty_months(trend))
print("BQ2 hari:", [(x["hari"], x["jumlah_sewa"]) for x in A.weekday_pattern(real)])
print("BQ3:", [(x["camera_id"], x["hari_melebihi_stok"]) for x in A.overbooking(real, cams)])
print("BQ4:", [r(x) for x in A.package_mix(real)])
lt = A.lead_time_summary(real); print("BQ5:", {k: v for k, v in lt.items() if k != "kelompok"})
print("BQ6:", r({k: v for k, v in A.repeat_customers(real).items() if k != "sebaran"}))
with open("data/processed/bookings_clean.csv", encoding="utf-8") as f:
    print("cek:", A.reconcile(real, list(csv.DictReader(f))))

weeks, series = F.weekly_series(real)
print(f"\nBQ7 minggu: {weeks[0]} .. {weeks[-1]} ({len(weeks)}), total per tipe:", {k: int(v.sum()) for k, v in series.items()})
table = F.compare_models(weeks, series, n_test=8)
for row in table:
    print("  ", r(row))
best = table[0]["model"]   # lowest MAE per type-week
print("model terbaik:", best)
res = F.walk_forward(weeks, series, best, n_test=8)
fc = F.stock_risk(F.forecast_future(weeks, series, horizon=4, model=best, residuals=res), real, cams)
os.makedirs("data/forecast", exist_ok=True)
with open("data/forecast/prediksi_permintaan_mingguan.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(fc[0]))
    w.writeheader()
    for x in fc:
        w.writerow({k: (round(v, 2) if isinstance(v, float) else v) for k, v in x.items()})
for x in fc: print("  ", r(x))

syn = load_rentals(source="sintetis")
sw, ss = F.weekly_series(syn, start=F.week_start(min(x["tgl_mulai"] for x in syn if x["tgl_mulai"])), end=F.DEFAULT_END)
print(f"\nsintetis {sw[0]}..{sw[-1]} ({len(sw)} minggu)")
for row in F.compare_models(sw, ss, n_test=12):
    print("  ", r(row))

# ---- analysis tables for DS1's dashboard ----
def dump(name, rows):
    os.makedirs("data/analysis", exist_ok=True)
    with open(f"data/analysis/{name}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        for x in rows:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in x.items()})

dump("bq1_performa_kamera", A.camera_performance(real, cams))
dump("bq2_tren_bulanan", trend)
dump("bq2_pola_hari", A.weekday_pattern(real))
dump("bq3_overbooking", A.overbooking(real, cams))
dump("bq4_paket", A.package_mix(real))
dump("bq5_lead_time", lt["kelompok"])
dump("bq6_repeat", A.repeat_customers(real)["sebaran"])
dump("bq7_perbandingan_model", table)
print("\nekspor: data/analysis/*.csv, data/forecast/prediksi_permintaan_mingguan.csv")
