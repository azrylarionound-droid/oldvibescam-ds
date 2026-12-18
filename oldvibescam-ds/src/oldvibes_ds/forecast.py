"""BQ7: weekly demand forecast per camera type (mirrorless / digicam / instan).

Target   y[tipe][t] = camera units whose rental STARTS in week t (Monday-Sunday).
Data     real bookings, contiguous period 2026-05-04 .. 2026-11-09 by default:
         Jan-Apr 2026 has (almost) no form data and weeks after the form cutoff
         (2026-11-19) are incomplete, so both are left out of training and testing.
Test     walk-forward, one week ahead: to predict week t a model only sees weeks < t.
Models   naive (last week), ma4 (mean of last 4 weeks), ridge on feature set "dasar"
         (lag1 + type) and on "rekayasa" (lags 1-3, 4-week mean, trend, month, type).
         numpy only; notebook 04 adds sklearn RandomForest / GradientBoosting on the
         same rows via `build_rows`.
"""
from __future__ import annotations

import datetime as dt
import math
from collections import Counter

import numpy as np

TIPE = ["mirrorless", "digicam", "instan"]
DEFAULT_START = dt.date(2026, 5, 4)
DEFAULT_END = dt.date(2026, 11, 9)      # last full week before the form cutoff
MIN_HISTORY = 4


def week_start(d: dt.date) -> dt.date:
    return d - dt.timedelta(days=d.weekday())


def weekly_series(rentals: list[dict], start: dt.date = DEFAULT_START, end: dt.date = DEFAULT_END,
                  tipe_list: list[str] = TIPE) -> tuple[list[dt.date], dict[str, np.ndarray]]:
    """Weeks (Mondays) from start to end inclusive, and units started per week for each type."""
    start, end = week_start(start), week_start(end)
    weeks = [start + dt.timedelta(weeks=i) for i in range((end - start).days // 7 + 1)]
    idx = {w: i for i, w in enumerate(weeks)}
    series = {t: np.zeros(len(weeks)) for t in tipe_list}
    for r in rentals:
        if r["tgl_mulai"] and r["tipe"] in series:
            i = idx.get(week_start(r["tgl_mulai"]))
            if i is not None:
                series[r["tipe"]][i] += r["qty"]
    return weeks, series


# ---------------- features ----------------
FEATURE_SETS = {
    "dasar": ["lag1"],
    "rekayasa": ["lag1", "lag2", "lag3", "rata4", "tren", "bulan_sin", "bulan_cos"],
}


def feature_row(history: np.ndarray, t: int, week: dt.date, tipe: str, feature_set: str, n_weeks: int) -> dict:
    """Features to predict week t from history[0..t-1] (never looks at history[t])."""
    h = history[:t]
    m = week.month
    full = {
        "lag1": h[-1], "lag2": h[-2], "lag3": h[-3], "rata4": float(np.mean(h[-4:])),
        "tren": t / max(n_weeks, 1),
        "bulan_sin": math.sin(2 * math.pi * m / 12), "bulan_cos": math.cos(2 * math.pi * m / 12),
    }
    row = {k: float(full[k]) for k in FEATURE_SETS[feature_set]}
    for tp in TIPE:
        row[f"tipe_{tp}"] = float(tipe == tp)
    return row


def build_rows(weeks: list[dt.date], series: dict[str, np.ndarray], feature_set: str) -> list[dict]:
    """One row per (type, week) with enough history; keys: features + tipe, minggu, t, y."""
    rows = []
    for tipe, y in series.items():
        for t in range(MIN_HISTORY, len(weeks)):
            r = feature_row(y, t, weeks[t], tipe, feature_set, len(weeks))
            r.update({"tipe": tipe, "minggu": weeks[t], "t": t, "y": float(y[t])})
            rows.append(r)
    return rows


def feature_names(feature_set: str) -> list[str]:
    return FEATURE_SETS[feature_set] + [f"tipe_{t}" for t in TIPE]


# ---------------- models ----------------
class Ridge:
    """Ridge regression with standardised inputs and an unpenalised intercept (numpy only)."""

    def __init__(self, alpha: float = 1.0):
        self.alpha = alpha

    def fit(self, X: np.ndarray, y: np.ndarray) -> "Ridge":
        self.mu, self.sd = X.mean(0), X.std(0)
        self.sd[self.sd == 0] = 1.0
        Z = (X - self.mu) / self.sd
        Z1 = np.hstack([np.ones((len(Z), 1)), Z])
        P = self.alpha * np.eye(Z1.shape[1])
        P[0, 0] = 0.0
        self.w = np.linalg.solve(Z1.T @ Z1 + P, Z1.T @ y)
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        Z = (X - self.mu) / self.sd
        return np.hstack([np.ones((len(Z), 1)), Z]) @ self.w


def _matrix(rows: list[dict], names: list[str]) -> np.ndarray:
    return np.array([[r[n] for n in names] for r in rows], dtype=float)


def walk_forward(weeks: list[dt.date], series: dict[str, np.ndarray], model: str, n_test: int = 8,
                 alpha: float = 1.0, regressor_factory=None) -> list[dict]:
    """One-week-ahead predictions for the last n_test weeks.

    model: "naive", "ma4", "ridge_dasar", "ridge_rekayasa", or "<name>_<feature_set>" together with
    regressor_factory (any object with fit/predict, e.g. a sklearn estimator) for notebook models.
    Returns rows {minggu, tipe, y, pred}.
    """
    test_t = list(range(len(weeks) - n_test, len(weeks)))
    out = []
    if model in ("naive", "ma4"):
        for t in test_t:
            for tipe, y in series.items():
                pred = y[t - 1] if model == "naive" else float(np.mean(y[t - 4:t]))
                out.append({"minggu": weeks[t], "tipe": tipe, "y": float(y[t]), "pred": float(pred)})
        return out
    fs = model.split("_", 1)[1]
    rows = build_rows(weeks, series, fs)
    names = feature_names(fs)
    for t in test_t:
        train = [r for r in rows if r["t"] < t]
        test = [r for r in rows if r["t"] == t]
        reg = regressor_factory() if regressor_factory else Ridge(alpha)
        reg.fit(_matrix(train, names), np.array([r["y"] for r in train]))
        preds = reg.predict(_matrix(test, names))
        for r, p in zip(test, preds):
            out.append({"minggu": r["minggu"], "tipe": r["tipe"], "y": r["y"], "pred": float(max(p, 0.0))})
    return out


# ---------------- metrics ----------------
def error_metrics(y: np.ndarray, pred: np.ndarray) -> dict:
    e = pred - y
    return {"MAE": float(np.mean(np.abs(e))), "RMSE": float(np.sqrt(np.mean(e ** 2))),
            "WAPE": float(np.sum(np.abs(e)) / np.sum(np.abs(y))) if np.sum(np.abs(y)) else float("nan"),
            "bias": float(np.mean(e))}


def evaluate(preds: list[dict]) -> dict:
    """Metrics per type-week ('per_tipe') and for the weekly total of all types ('total')."""
    y = np.array([p["y"] for p in preds])
    pr = np.array([p["pred"] for p in preds])
    tot_y, tot_p = Counter(), Counter()
    for p in preds:
        tot_y[p["minggu"]] += p["y"]
        tot_p[p["minggu"]] += p["pred"]
    ws = sorted(tot_y)
    return {"per_tipe": error_metrics(y, pr),
            "total": error_metrics(np.array([tot_y[w] for w in ws]), np.array([tot_p[w] for w in ws]))}


def compare_models(weeks, series, n_test: int = 8, alpha: float = 1.0) -> list[dict]:
    rows = []
    for m in ("naive", "ma4", "ridge_dasar", "ridge_rekayasa"):
        ev = evaluate(walk_forward(weeks, series, m, n_test, alpha))
        rows.append({"model": m, **{f"{k}_tipe": v for k, v in ev["per_tipe"].items()},
                     **{f"{k}_total": v for k, v in ev["total"].items()}})
    return sorted(rows, key=lambda r: r["MAE_tipe"])


# ---------------- future forecast + stock risk ----------------
def forecast_future(weeks, series, horizon: int = 4, model: str = "ridge_rekayasa", alpha: float = 1.0,
                    residuals: list[dict] | None = None) -> list[dict]:
    """Recursive forecast for the `horizon` weeks after the last week, trained on all weeks.

    model: "naive", "ma4", "ridge_dasar" or "ridge_rekayasa" (pick the best from compare_models).
    residuals: the walk_forward rows of the same model; their per-type errors give an 80% band
    [pred - q90, pred - q10], widened to always contain pred and clipped at 0. Per type, so a rarely rented camera gets a narrow band.
    """
    bands = {}
    for tipe in series:
        e = [r["pred"] - r["y"] for r in (residuals or []) if r["tipe"] == tipe]
        bands[tipe] = tuple(float(q) for q in np.percentile(e, [10, 90])) if e else (0.0, 0.0)
    reg, names, fs = None, None, None
    if model.startswith("ridge_"):
        fs = model.split("_", 1)[1]
        names = feature_names(fs)
        rows = build_rows(weeks, series, fs)
        reg = Ridge(alpha).fit(_matrix(rows, names), np.array([r["y"] for r in rows]))
    ext = {t: [float(v) for v in y] for t, y in series.items()}
    last, n_total, out = weeks[-1], len(weeks) + horizon, []
    for h in range(1, horizon + 1):
        wk = last + dt.timedelta(weeks=h)
        for tipe in series:
            hist = ext[tipe]
            if model == "naive":
                p = hist[-1]
            elif model == "ma4":
                p = float(np.mean(hist[-4:]))
            else:
                x = feature_row(np.array(hist), len(hist), wk, tipe, fs, n_total)
                p = float(reg.predict(_matrix([x], names))[0])
            p = max(p, 0.0)
            hist.append(p)
            q10, q90 = bands[tipe]
            out.append({"minggu_mulai": wk.isoformat(), "tipe": tipe, "model": model, "prediksi_unit": p,
                        "batas_bawah": max(p - max(q90, 0.0), 0.0), "batas_atas": p - min(q10, 0.0)})
    return out


def stock_risk(forecast: list[dict], rentals: list[dict], cameras: list[dict]) -> list[dict]:
    """Add expected weekly utilisation per type: predicted units x average stock-days per rental
    divided by (units owned x 7). risiko: tinggi >= 0.8 (or upper band >= 1.0), sedang >= 0.5."""
    units = Counter()
    for c in cameras:
        units[c["tipe"]] += c["stok_unit"]
    days = {}
    for tp in units:
        d = [r["hari_pakai_stok"] for r in rentals if r["tipe"] == tp]
        days[tp] = float(np.mean(d)) if d else 1.0
    out = []
    for f in forecast:
        cap = units[f["tipe"]] * 7
        util = f["prediksi_unit"] * days[f["tipe"]] / cap
        util_hi = f["batas_atas"] * days[f["tipe"]] / cap
        risk = "tinggi" if util >= 0.8 or util_hi >= 1.0 else ("sedang" if util >= 0.5 else "rendah")
        out.append({**f, "stok_unit": units[f["tipe"]], "rata_hari_per_sewa": days[f["tipe"]],
                    "perkiraan_utilisasi": float(util), "risiko_stok": risk})
    return out
