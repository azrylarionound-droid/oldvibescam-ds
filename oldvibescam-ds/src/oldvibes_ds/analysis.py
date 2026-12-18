"""Answers to the business questions (BQ1-BQ6). Each function returns a list of dict rows,
ready for pandas.DataFrame(rows) in the notebook or a CSV for the dashboard.

BQ1 Kamera/tipe mana yang paling diminati dan paling menghasilkan, absolut dan per unit?
BQ2 Bagaimana tren permintaan dan kapan musim ramai (bulan, hari dalam minggu)?
BQ3 Seberapa sering permintaan melebihi stok, di kamera mana?
BQ4 Bagaimana pola paket (6 jam vs harian) dan kontribusinya ke pendapatan?
BQ5 Berapa hari sebelum sewa customer memesan (lead time)?
BQ6 Seberapa banyak customer yang menyewa lagi (repeat)?
"""
from __future__ import annotations

import datetime as dt
from collections import Counter, defaultdict

import numpy as np

HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]


def _active_days(rentals: list[dict]) -> int:
    dates = [r["tgl_mulai"] for r in rentals if r["tgl_mulai"]]
    return (max(dates) - min(dates)).days + 1 if dates else 0


# ---------------- BQ1 ----------------
def camera_performance(rentals: list[dict], cameras: list[dict], period_days: int | None = None) -> list[dict]:
    """Bookings, revenue, per-unit figures and utilization per camera, best revenue/unit first.

    utilisasi = unit-days used / (units x days in the period).
    """
    period_days = period_days or _active_days(rentals)
    rows = []
    for c in cameras:
        rs = [r for r in rentals if r["camera_id"] == c["camera_id"]]
        units = c["stok_unit"]
        sewa = sum(r["qty"] for r in rs)
        pendapatan = sum(r["subtotal"] for r in rs)
        hari_pakai = sum(r["hari_pakai_stok"] * r["qty"] for r in rs)
        rows.append({
            "camera_id": c["camera_id"], "model": c["model"], "tipe": c["tipe"], "stok_unit": units,
            "jumlah_sewa": sewa, "pendapatan": pendapatan,
            "sewa_per_unit": sewa / units, "pendapatan_per_unit": pendapatan / units,
            "utilisasi": hari_pakai / (units * period_days) if period_days else 0.0,
        })
    total = sum(r["pendapatan"] for r in rows) or 1
    for r in rows:
        r["porsi_pendapatan"] = r["pendapatan"] / total
    return sorted(rows, key=lambda r: -r["pendapatan_per_unit"])


def by_type(rentals: list[dict], cameras: list[dict]) -> list[dict]:
    units = Counter()
    for c in cameras:
        units[c["tipe"]] += c["stok_unit"]
    rows = []
    for tipe, u in units.items():
        rs = [r for r in rentals if r["tipe"] == tipe]
        rows.append({"tipe": tipe, "stok_unit": u, "jumlah_sewa": sum(r["qty"] for r in rs),
                     "pendapatan": sum(r["subtotal"] for r in rs),
                     "sewa_per_unit": sum(r["qty"] for r in rs) / u})
    return sorted(rows, key=lambda r: -r["jumlah_sewa"])


# ---------------- BQ2 ----------------
def monthly_trend(rentals: list[dict]) -> list[dict]:
    """Rentals and revenue per month of tgl_mulai, including empty months (shows the data gap)."""
    dates = [r["tgl_mulai"] for r in rentals if r["tgl_mulai"]]
    if not dates:
        return []
    agg = defaultdict(lambda: [0, 0.0])
    for r in rentals:
        if r["tgl_mulai"]:
            k = r["tgl_mulai"].strftime("%Y-%m")
            agg[k][0] += r["qty"]
            agg[k][1] += r["subtotal"]
    start, end = min(dates).replace(day=1), max(dates).replace(day=1)
    rows, m = [], start
    while m <= end:
        k = m.strftime("%Y-%m")
        rows.append({"bulan": k, "jumlah_sewa": agg[k][0], "pendapatan": agg[k][1]})
        m = (m + dt.timedelta(days=32)).replace(day=1)
    return rows


def weekday_pattern(rentals: list[dict]) -> list[dict]:
    c = Counter(r["tgl_mulai"].weekday() for r in rentals if r["tgl_mulai"])
    total = sum(c.values()) or 1
    return [{"hari": HARI[i], "jumlah_sewa": c[i], "porsi": c[i] / total} for i in range(7)]


def empty_months(trend: list[dict]) -> list[str]:
    """Months inside the range with zero rentals: a data gap to explain, not real zero demand."""
    return [r["bulan"] for r in trend if r["jumlah_sewa"] == 0]


# ---------------- BQ3 ----------------
def stock_usage(rentals: list[dict]) -> dict[tuple[str, dt.date], int]:
    """(camera_id, day) -> units in use. A rental uses stock from tgl_mulai for hari_pakai_stok days
    (rule from docs/kamus_data.md, the same rule the availability check must use)."""
    use: Counter = Counter()
    for r in rentals:
        if r["tgl_mulai"]:
            for k in range(r["hari_pakai_stok"]):
                use[(r["camera_id"], r["tgl_mulai"] + dt.timedelta(days=k))] += r["qty"]
    return use


def overbooking(rentals: list[dict], cameras: list[dict]) -> list[dict]:
    """Per camera: days on which demand exceeded the units owned."""
    stok = {c["camera_id"]: c["stok_unit"] for c in cameras}
    over = Counter()
    extra = Counter()
    for (cam, _day), n in stock_usage(rentals).items():
        if n > stok[cam]:
            over[cam] += 1
            extra[cam] += n - stok[cam]
    model = {c["camera_id"]: c["model"] for c in cameras}
    rows = [{"camera_id": c, "model": model[c], "hari_melebihi_stok": over[c], "unit_kurang_total": extra[c]}
            for c in stok]
    return sorted(rows, key=lambda r: -r["hari_melebihi_stok"])


# ---------------- BQ4 ----------------
def package_mix(rentals: list[dict]) -> list[dict]:
    agg = defaultdict(lambda: [0, 0.0])
    for r in rentals:
        agg[r["paket"]][0] += r["qty"]
        agg[r["paket"]][1] += r["subtotal"]
    tot_n = sum(v[0] for v in agg.values()) or 1
    tot_p = sum(v[1] for v in agg.values()) or 1
    rows = [{"paket": k, "jumlah_sewa": n, "porsi_sewa": n / tot_n, "pendapatan": p, "porsi_pendapatan": p / tot_p,
             "rata_rata_per_sewa": p / n if n else 0.0} for k, (n, p) in agg.items()]
    return sorted(rows, key=lambda r: -r["jumlah_sewa"])


def duration_mix(rentals: list[dict]) -> list[dict]:
    c = Counter(int(r["durasi_jam"]) for r in rentals if r["durasi_jam"])
    total = sum(c.values()) or 1
    return [{"durasi_jam": h, "jumlah_sewa": n, "porsi": n / total} for h, n in sorted(c.items())]


# ---------------- BQ5 ----------------
LEAD_BINS = [(0, 0, "hari yang sama"), (1, 1, "H-1"), (2, 3, "H-2 s.d. H-3"), (4, 7, "H-4 s.d. H-7"),
             (8, 14, "H-8 s.d. H-14"), (15, 10_000, "> 2 minggu")]


def lead_time_summary(rentals: list[dict]) -> dict:
    """Lead time per booking (not per item). Negative lead times are data errors and are skipped."""
    seen, vals = set(), []
    for r in rentals:
        if r["booking_id"] in seen or r["lead_time_hari"] is None:
            continue
        seen.add(r["booking_id"])
        if r["lead_time_hari"] >= 0:
            vals.append(r["lead_time_hari"])
    v = np.array(vals)
    bins = [{"kelompok": lab, "jumlah_booking": int(((v >= lo) & (v <= hi)).sum()),
             "porsi": float(((v >= lo) & (v <= hi)).mean()) if len(v) else 0.0} for lo, hi, lab in LEAD_BINS]
    return {"n": len(v), "median": float(np.median(v)) if len(v) else None,
            "p75": float(np.percentile(v, 75)) if len(v) else None,
            "porsi_maks_3_hari": float((v <= 3).mean()) if len(v) else None, "kelompok": bins}


# ---------------- BQ6 ----------------
def repeat_customers(rentals: list[dict]) -> dict:
    per_cust = Counter()
    for bid, cust in {(r["booking_id"], r["customer_id"]) for r in rentals}:
        per_cust[cust] += 1
    n = len(per_cust)
    repeat = [c for c, k in per_cust.items() if k > 1]
    dist = Counter(min(k, 4) for k in per_cust.values())
    return {"jumlah_customer": n, "customer_repeat": len(repeat), "porsi_repeat": len(repeat) / n if n else 0.0,
            "booking_dari_repeat": sum(per_cust[c] for c in repeat),
            "sebaran": [{"jumlah_booking": ("4+" if k == 4 else k), "jumlah_customer": dist[k]} for k in sorted(dist)]}


# ---------------- accuracy checks ----------------
def reconcile(rentals: list[dict], bookings_csv_rows: list[dict]) -> dict:
    """Cross-check analysis totals against the raw processed CSV (item subtotals vs booking totals)."""
    ids = {r["booking_id"] for r in rentals}
    booking_total = sum(float(b["total_harga"] or 0) for b in bookings_csv_rows if b["booking_id"] in ids)
    item_total = sum(r["subtotal"] for r in rentals)
    return {"booking_dianalisis": len(ids), "item_dianalisis": len(rentals), "total_harga_booking": booking_total,
            "total_subtotal_item": item_total, "selisih": booking_total - item_total}
