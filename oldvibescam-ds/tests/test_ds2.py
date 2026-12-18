"""DS2 checks: python -m unittest discover -s tests   (numpy only)."""
import datetime as dt
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

import numpy as np
from oldvibes_ds import analysis as A, forecast as F
from oldvibes_ds.data import load_cameras, load_rentals

CAMS = [{"camera_id": "C1", "model": "A", "tipe": "mirrorless", "stok_unit": 1},
        {"camera_id": "C2", "model": "B", "tipe": "digicam", "stok_unit": 2}]


def rent(cam, day, days=1, sub=50000, bid=None, cust="X", tipe=None, lead=1, paket="harian"):
    return {"booking_id": bid or f"{cam}{day}", "customer_id": cust, "camera_id": cam,
            "tipe": tipe or ("mirrorless" if cam == "C1" else "digicam"), "tgl_mulai": day,
            "hari_pakai_stok": days, "qty": 1, "subtotal": sub, "lead_time_hari": lead,
            "paket": paket, "durasi_jam": 24 * days}


D = dt.date(2026, 6, 1)  # a Monday


class Analysis(unittest.TestCase):
    def test_overbooking_counts_days_over_stock(self):
        rs = [rent("C1", D, 2, bid="a"), rent("C1", D + dt.timedelta(days=1), 1, bid="b"),
              rent("C2", D, bid="c"), rent("C2", D, bid="d")]
        over = {r["camera_id"]: r["hari_melebihi_stok"] for r in A.overbooking(rs, CAMS)}
        self.assertEqual(over, {"C1": 1, "C2": 0})   # C2 has 2 units

    def test_per_unit_and_utilisation(self):
        rs = [rent("C2", D, 2), rent("C2", D + dt.timedelta(days=9), 1)]
        row = [r for r in A.camera_performance(rs, CAMS) if r["camera_id"] == "C2"][0]
        self.assertEqual(row["sewa_per_unit"], 1.0)
        self.assertAlmostEqual(row["utilisasi"], 3 / (2 * 10))

    def test_monthly_trend_keeps_empty_months(self):
        rs = [rent("C1", dt.date(2026, 1, 5)), rent("C1", dt.date(2026, 4, 5))]
        self.assertEqual(A.empty_months(A.monthly_trend(rs)), ["2026-02", "2026-03"])

    def test_lead_time_per_booking_and_negative_dropped(self):
        rs = [rent("C1", D, bid="a", lead=2), rent("C2", D, bid="a", lead=2), rent("C1", D, bid="b", lead=-3)]
        s = A.lead_time_summary(rs)
        self.assertEqual(s["n"], 1)
        self.assertEqual(s["median"], 2.0)

    def test_repeat_customers(self):
        rs = [rent("C1", D, bid="a", cust="P"), rent("C1", D, bid="b", cust="P"), rent("C2", D, bid="c", cust="Q")]
        self.assertEqual(A.repeat_customers(rs)["customer_repeat"], 1)


class Forecast(unittest.TestCase):
    def setUp(self):
        self.weeks = [D + dt.timedelta(weeks=i) for i in range(12)]
        self.series = {t: np.arange(12, dtype=float) + k for k, t in enumerate(F.TIPE)}

    def test_weekly_series_buckets_by_monday(self):
        rs = [rent("C1", D + dt.timedelta(days=6)), rent("C1", D + dt.timedelta(days=7))]
        weeks, s = F.weekly_series(rs, D, D + dt.timedelta(weeks=1))
        self.assertEqual(list(s["mirrorless"]), [1.0, 1.0])

    def test_features_never_use_target_week(self):
        y = self.series["digicam"].copy()
        a = F.feature_row(y, 6, self.weeks[6], "digicam", "rekayasa", 12)
        y[6] = 999
        b = F.feature_row(y, 6, self.weeks[6], "digicam", "rekayasa", 12)
        self.assertEqual(a, b)

    def test_walk_forward_trains_only_on_past(self):
        seen = []

        class Spy:
            def fit(self, X, y):
                seen.append(len(y)); return self

            def predict(self, X):
                return np.zeros(len(X))

        F.walk_forward(self.weeks, self.series, "spy_dasar", n_test=3, regressor_factory=Spy)
        # rows start at week 4; test weeks 9,10,11 -> (t-4) weeks x 3 types of history
        self.assertEqual(seen, [5 * 3, 6 * 3, 7 * 3])

    def test_baselines(self):
        p = F.walk_forward(self.weeks, self.series, "naive", n_test=1)
        self.assertEqual({r["tipe"]: r["pred"] for r in p}["mirrorless"], 10.0)
        p = F.walk_forward(self.weeks, self.series, "ma4", n_test=1)
        self.assertEqual({r["tipe"]: r["pred"] for r in p}["mirrorless"], 8.5)

    def test_ridge_learns_linear_trend(self):
        ev = F.evaluate(F.walk_forward(self.weeks, self.series, "ridge_rekayasa", n_test=3, alpha=1e-6))
        self.assertLess(ev["per_tipe"]["MAE"], 0.5)

    def test_future_forecast_shape_and_band(self):
        res = F.walk_forward(self.weeks, self.series, "ma4", n_test=4)
        fc = F.forecast_future(self.weeks, self.series, horizon=2, model="ma4", residuals=res)
        self.assertEqual(len(fc), 2 * len(F.TIPE))
        for f in fc:
            self.assertLessEqual(f["batas_bawah"], f["prediksi_unit"] + 1e-9)
            self.assertGreaterEqual(f["batas_atas"], f["prediksi_unit"] - 1e-9)

    def test_stock_risk_levels(self):
        cams = [{"tipe": "mirrorless", "stok_unit": 1}]
        fc = [{"tipe": "mirrorless", "prediksi_unit": 6.0, "batas_atas": 6.0}]
        rs = [{"tipe": "mirrorless", "hari_pakai_stok": 1}]
        self.assertEqual(F.stock_risk(fc, rs, cams)[0]["risiko_stok"], "tinggi")


class RealData(unittest.TestCase):
    """Accuracy checks against DS1's processed files."""

    @classmethod
    def setUpClass(cls):
        cls.cams = load_cameras(ROOT)
        cls.real = load_rentals(ROOT, "asli")

    def test_items_reconcile_with_booking_totals(self):
        import csv
        with open(os.path.join(ROOT, "data", "processed", "bookings_clean.csv"), encoding="utf-8") as f:
            rec = A.reconcile(self.real, list(csv.DictReader(f)))
        self.assertEqual(rec["selisih"], 0)

    def test_no_personal_columns(self):
        keys = set(self.real[0])
        self.assertFalse(keys & {"nama", "no_hp", "instagram", "username"})

    def test_overbooking_matches_ds1_report(self):
        self.assertEqual(sum(r["hari_melebihi_stok"] for r in A.overbooking(self.real, self.cams)), 24)

    def test_total_units_is_eight(self):
        self.assertEqual(sum(c["stok_unit"] for c in self.cams), 8)


if __name__ == "__main__":
    unittest.main()
