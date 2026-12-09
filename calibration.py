"""Villanyóra-leolvasásos kalibrálás.

Két egymást követő leolvasás között (i. időszak):
    ΔE_i  = mért háztartási fogyasztás [kWh]          (villanyóra)
    M_i   = a modell szerinti klíma-fogyasztás [kWh]   (kalibrálatlan, mindkét klíma együtt)
    t_i   = az időszak hossza [nap]
Illesztett modell:   ΔE_i ≈ B * t_i + s * M_i
    B = klímák nélküli alapfogyasztás [kWh/nap] (hűtő, világítás, főzés …) – megadható fixen is
    s = a klíma-modell korrekciós szorzója (a hőveszteség/igény-rész szorzója, lásd gree_report.est_power_w)
"""

from __future__ import annotations

import json
import math
import sqlite3
from datetime import datetime, timezone

import config as C

PATH = C.DB_PATH.parent / "calibration.json"
MIN_COVERAGE = 0.7          # ennél kevesebb naplózott perccel az időszak nem számít
MIN_HOURS = 6               # túl rövid időszakban a háztartási zaj elnyomja a klímát
S_RANGE = (0.2, 5.0)        # ezen kívüli szorzó gyanús (rossz leolvasás / alapfogyasztás)

_cache: dict = {"mtime": None, "data": None, "checked": 0.0}
_DEFAULT = {"scale": 1.0, "applied": False, "base_kwh_day_fixed": None}


def load() -> dict:
    """Aktuális kalibráció (alapból s = 1, nincs alkalmazva). Fájl-mtime alapján cache-elve;
    a fájlt legfeljebb 5 mp-enként nézi meg (a modell percenként hívja, pl. 30 napnál ~86 ezerszer)."""
    import time

    now = time.monotonic()
    if _cache["data"] is not None and now - _cache["checked"] < 5:
        return _cache["data"]
    _cache["checked"] = now
    try:
        mt = PATH.stat().st_mtime
    except OSError:
        _cache["data"], _cache["mtime"] = dict(_DEFAULT), None
        return _cache["data"]
    if _cache["mtime"] != mt:
        try:
            _cache["data"] = json.loads(PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _cache["data"] = dict(_DEFAULT)
        _cache["mtime"] = mt
    return _cache["data"]


def save(data: dict) -> dict:
    PATH.parent.mkdir(parents=True, exist_ok=True)
    PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    _cache.update(mtime=None, data=None, checked=0.0)   # azonnal érvényes legyen
    return load()


def scale() -> float:
    c = load()
    return float(c.get("scale", 1.0)) if c.get("applied") else 1.0


def _parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts).replace(tzinfo=timezone.utc)


def intervals(db: sqlite3.Connection) -> list[dict]:
    """A leolvasások közti időszakok mért és modellezett fogyasztással (s = 1-gyel)."""
    import gree_report as R  # körkörös import elkerülése

    db.row_factory = sqlite3.Row
    reads = list(db.execute("SELECT * FROM meter_readings ORDER BY ts_utc"))
    out = []
    for a, b in zip(reads, reads[1:]):
        t0, t1 = _parse(a["ts_utc"]), _parse(b["ts_utc"])
        minutes = (t1 - t0).total_seconds() / 60
        rows, weather = R.load(db, t0, t1)
        model_wh, covered = 0.0, {name: 0 for name in C.DEVICES}
        for r in rows:
            w = R.weather_at(weather, r["ts_utc"])
            p = R.est_power_w(r["room"], r, w["temp_c"] if w else None, scale=1.0)
            if p is not None:
                model_wh += p / 60
                covered[r["room"]] = covered.get(r["room"], 0) + 1
        cov = min(covered.values()) / minutes if minutes > 0 and covered else 0.0
        model_kwh = model_wh / 1000 / cov if cov > 0 else None   # hiányzó percek pótlása arányosan
        d_e = b["kwh"] - a["kwh"]
        usable = cov >= MIN_COVERAGE and minutes >= MIN_HOURS * 60 and d_e >= 0 and model_kwh is not None
        why = None
        if d_e < 0:
            why = C.tr("csökkenő óraállás", "decreasing reading")
        elif minutes < MIN_HOURS * 60:
            why = C.tr(f"rövidebb {MIN_HOURS} óránál", f"shorter than {MIN_HOURS} hours")
        elif cov < MIN_COVERAGE:
            why = C.tr("kevés naplózott adat", "too little logged data") + f" ({cov:.0%})"
        out.append({
            "from_id": a["id"], "to_id": b["id"], "from": a["ts_utc"] + "Z", "to": b["ts_utc"] + "Z",
            "days": round(minutes / 1440, 3), "measured_kwh": round(d_e, 2),
            "per_day": round(d_e / (minutes / 1440), 2) if minutes > 0 else None,
            "model_kwh": round(model_kwh, 2) if model_kwh is not None else None,
            "coverage": round(cov, 3), "usable": usable, "why": why,
        })
    return out


def base_suggestion(ivs: list[dict]) -> dict | None:
    """Javaslat a klímák nélküli alapfogyasztásra a naplózás ELŐTTI (klíma-adat nélküli) időszakokból.

    Havi bontásban (az időszak közepe szerinti hónap) napi átlagot számol; a javaslat a legalacsonyabb
    havi átlag – ez jellemzően egy fűtés és hűtés nélküli hónap (pl. május, szeptember). A felhasználó dönt."""
    old = [i for i in ivs if i["coverage"] < 0.05 and i["days"] >= 1 and i["measured_kwh"] >= 0]
    if not old:
        return None
    months: dict[str, list[float]] = {}
    for i in old:
        mid = _parse(i["from"].rstrip("Z")) + (_parse(i["to"].rstrip("Z")) - _parse(i["from"].rstrip("Z"))) / 2
        key = mid.astimezone(C.LOCAL_TZ).strftime("%Y-%m")
        m = months.setdefault(key, [0.0, 0.0])
        m[0] += i["measured_kwh"]; m[1] += i["days"]
    by_month = [{"month": k, "kwh_day": round(v[0] / v[1], 2), "days": round(v[1], 1)}
                for k, v in sorted(months.items()) if v[1] >= 3]
    if not by_month:
        return None
    best = min(by_month, key=lambda x: x["kwh_day"])
    return {"by_month": by_month, "suggested_kwh_day": best["kwh_day"], "from_month": best["month"]}


def fit(ivs: list[dict], base_fixed: float | None) -> dict:
    use = [i for i in ivs if i["usable"] and i["model_kwh"]]
    res: dict = {"n": len(use), "base_kwh_day": None, "scale": None, "r2": None, "ok": False, "msg": ""}
    if base_fixed is not None:
        if not use:
            res["msg"] = C.tr("Legalább 2 leolvasás kell (min. 6 óra különbséggel), naplózott adatokkal.",
                              "At least 2 readings are needed (at least 6 hours apart), with logged data.")
            return res
        num = sum(i["measured_kwh"] - base_fixed * i["days"] for i in use)
        den = sum(i["model_kwh"] for i in use)
        s, b = (num / den if den > 0 else None), base_fixed
    else:
        if len(use) < 3:
            res["msg"] = C.tr(f"Az alapfogyasztás becsléséhez legalább 3 időszak (4 leolvasás) kell – most {len(use)} van. "
                              "Ha megadod a klímák nélküli átlagos napi fogyasztást, már 1 időszak is elég.",
                              f"Estimating the base consumption needs at least 3 periods (4 readings) – there are {len(use)} now. "
                              "If you enter the average daily consumption without the ACs, 1 period is enough.")
            return res
        # legkisebb négyzetek: ΔE = B*t + s*M  (2 ismeretlen, normálegyenletek)
        stt = sum(i["days"] ** 2 for i in use); smm = sum(i["model_kwh"] ** 2 for i in use)
        stm = sum(i["days"] * i["model_kwh"] for i in use)
        set_ = sum(i["days"] * i["measured_kwh"] for i in use); sem = sum(i["model_kwh"] * i["measured_kwh"] for i in use)
        det = stt * smm - stm ** 2
        if abs(det) < 1e-9:
            res["msg"] = C.tr("Az időszakok túl hasonlók (azonos időjárás/hossz) – kell egy hidegebb vagy enyhébb nap is.",
                              "The periods are too similar (same weather/length) – a colder or milder day is needed too.")
            return res
        b = (set_ * smm - sem * stm) / det
        s = (stt * sem - stm * set_) / det
        if b < 0:  # negatív alapfogyasztás fizikailag értelmetlen -> B = 0, csak s
            b = 0.0
            s = sem / smm if smm > 0 else None
    if s is None:
        res["msg"] = C.tr("A modell nulla fogyasztást becsült ezekre az időszakokra.", "The model estimated zero consumption for these periods.")
        return res
    pred = [b * i["days"] + s * i["model_kwh"] for i in use]
    meas = [i["measured_kwh"] for i in use]
    mean = sum(meas) / len(meas)
    ss_tot = sum((m - mean) ** 2 for m in meas)
    ss_res = sum((m - p) ** 2 for m, p in zip(meas, pred))
    res.update(base_kwh_day=round(b, 2), scale=round(s, 3),
               r2=round(1 - ss_res / ss_tot, 3) if ss_tot > 0 and len(use) >= 3 else None,
               rmse_kwh=round(math.sqrt(ss_res / len(use)), 2))
    if not S_RANGE[0] <= s <= S_RANGE[1]:
        res["msg"] = C.tr(f"A szorzó ({s:.2f}) gyanúsan messze van 1-től – ellenőrizd a leolvasásokat "
                          "és az alapfogyasztást, mielőtt alkalmazod.",
                          f"The factor ({s:.2f}) is suspiciously far from 1 – check the readings "
                          "and the base consumption before applying it.")
    else:
        res["ok"] = True
        res["msg"] = (C.tr("Alkalmazható.", "Can be applied.") if len(use) >= 3
                  else C.tr("Alkalmazható, de 3+ időszakkal megbízhatóbb.", "Can be applied, but 3+ periods are more reliable."))
    return res
