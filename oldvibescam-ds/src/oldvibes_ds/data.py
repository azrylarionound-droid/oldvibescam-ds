"""Load DS1's cleaned data (data/processed, data/synthetic) into plain Python records.

Standard library only, so the same numbers come out in Colab, on a laptop and in tests.
Every booking item becomes one "rental" record joined with its booking and camera:

  booking_id, item_id, customer_id, camera_id, model, tipe, created_at (datetime|None),
  tgl_mulai (date|None), hari_pakai_stok, durasi_jam, paket, qty, subtotal,
  lead_time_hari (float|None), status, sumber
"""
from __future__ import annotations

import csv
import datetime as dt
import os

# The Google Form export ends here (last submission 2026-11-19). Rentals that start later
# were mostly not booked yet when the data was exported, so weeks after this are incomplete.
FORM_CUTOFF = dt.date(2026, 11, 19)

# Status values that are not real demand.
EXCLUDED_STATUS = {"data_tidak_lengkap", "dibatalkan"}


def _read(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _date(s: str) -> dt.date | None:
    return dt.date.fromisoformat(s[:10]) if s else None


def _datetime(s: str) -> dt.datetime | None:
    if not s:
        return None
    return dt.datetime.fromisoformat(s.split(".")[0])


def _num(s: str, default: float | None = 0.0) -> float | None:
    return float(s) if s not in ("", None) else default


def load_cameras(root: str = ".") -> list[dict]:
    cams = _read(os.path.join(root, "data", "processed", "cameras.csv"))
    for c in cams:
        c["stok_unit"] = int(c["stok_unit"])
        c["harga_sewa_harian"] = int(float(c["harga_sewa_harian"]))
    return cams


def load_rentals(root: str = ".", source: str = "asli", keep_excluded: bool = False) -> list[dict]:
    """source='asli' (real, anonymized) or 'sintetis'. Synthetic test scenarios are always dropped."""
    if source == "asli":
        bk = _read(os.path.join(root, "data", "processed", "bookings_clean.csv"))
        items = _read(os.path.join(root, "data", "processed", "booking_items_clean.csv"))
    elif source == "sintetis":
        bk = _read(os.path.join(root, "data", "synthetic", "bookings.csv"))
        items = _read(os.path.join(root, "data", "synthetic", "booking_items.csv"))
    else:
        raise ValueError("source harus 'asli' atau 'sintetis'")
    cams = {c["camera_id"]: c for c in load_cameras(root)}
    bookings = {b["booking_id"]: b for b in bk if not b.get("skenario_uji")}
    out = []
    for it in items:
        b = bookings.get(it["booking_id"])
        if b is None or it["camera_id"] not in cams:
            continue
        if not keep_excluded and b["status"] in EXCLUDED_STATUS:
            continue
        cam = cams[it["camera_id"]]
        out.append({
            "booking_id": b["booking_id"], "item_id": it["item_id"], "customer_id": b["customer_id"],
            "camera_id": it["camera_id"], "model": cam["model"], "tipe": cam["tipe"],
            "created_at": _datetime(b["created_at"]), "tgl_mulai": _date(b["tgl_mulai"]),
            "hari_pakai_stok": int(_num(b["hari_pakai_stok"], 1) or 1),
            "durasi_jam": _num(b["durasi_jam"], None), "paket": b["paket"] or "tidak_diketahui",
            "qty": int(it["qty"] or 1), "subtotal": _num(it["subtotal"], 0.0),
            "lead_time_hari": _num(b["lead_time_hari"], None), "status": b["status"], "sumber": b["sumber"],
        })
    return out
