"""Napi összesítő + grafikon az SQLite naplóból.

    .venv\\Scripts\\python.exe gree_report.py                 # tegnap + ma
    .venv\\Scripts\\python.exe gree_report.py --days 7
    .venv\\Scripts\\python.exe gree_report.py --date 2026-12-06

Kimenet: konzol táblázat, reports\\napi_osszesito.csv, reports\\nap_YYYY-MM-DD.png
A "becsult_kwh" KALIBRÁLATLAN modell (config.ESTIMATE), nem mérés!
"""

from __future__ import annotations

import argparse
import csv
import sqlite3
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

import config as C  # noqa: E402
import calibration as CAL  # noqa: E402

PALETTE = ["#257de0", "#f47230", "#1a9e8f", "#8b5cf6", "#c58a12", "#d6336c"]  # kategorikus slotok, sorrendben
COLORS = {room: PALETTE[i % len(PALETTE)] for i, room in enumerate(C.DEVICES)}
OUTDOOR = "#666666"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
LOCAL_TZ = C.LOCAL_TZ  # a settings.json időzónája


def to_local(ts_utc: str) -> datetime:
    return datetime.fromisoformat(ts_utc).replace(tzinfo=timezone.utc).astimezone(LOCAL_TZ)


def cop(t_out: float) -> float:
    e = C.ESTIMATE
    return min(e["cop_max"], max(e["cop_min"], e["cop_at_0c"] + e["cop_slope_per_k"] * t_out))


def est_power_w(room: str, r: dict, t_out: float | None, scale: float | None = None) -> float | None:
    """Becsült elektromos teljesítmény [W] egy percre. Kalibrálatlan!"""
    e = C.ESTIMATE
    if not r["ok"]:
        return None
    if not r["pow"]:
        return e["standby_w"]
    if r["mode"] != 4 or t_out is None or r["temsen_c"] is None:
        return None  # csak fűtésre van modell
    if _get(r, "defrost") == 1:
        return e["defrost_w"]  # leolvasztás: a kompresszor jár, hőt nem ad a szobának
    st = demand_state(r)
    if st == "idle":
        return e["idle_w"]
    if st == "max":
        return e["max_input_w"] + e["running_extra_w"]
    if scale is None:
        scale = CAL.scale()  # villanyóra-kalibráció szorzója (alapból 1)
    q = max(0.0, e[room]["ua_w_per_k"] * (r["settem"] - t_out))  # tartási hőigény a beállított hőfokon
    p = scale * e["demand"][st] * q / cop(t_out)
    return min(e["max_input_w"], p) + e["running_extra_w"]


def _get(r, key):
    """dict és sqlite3.Row esetén is (a Row-nak nincs .get-je)."""
    try:
        return r[key]
    except (KeyError, IndexError):
        return None


def demand_state(r: dict) -> str | None:
    """'idle' | 'max' | '1' | '0' | '-1' a (bent - beállított) különbség alapján."""
    tin, tset = r["temsen_c"], r["settem"]  # dict és sqlite3.Row is lehet
    if tin is None or tset is None:
        return None
    d = round(tin - tset)
    if d >= 2:
        return "idle"
    if d <= -2:
        return "max"
    return str(d)


def load(db: sqlite3.Connection, d0: datetime, d1: datetime):
    u0 = d0.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    u1 = d1.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    db.row_factory = sqlite3.Row
    weather = {
        row["ts_utc"]: row
        for row in db.execute(
            "SELECT * FROM weather WHERE ts_utc >= strftime('%Y-%m-%dT%H:%M:%S', ?, '-60 minutes') AND ts_utc < ? ORDER BY ts_utc",
            (u0, u1),
        )
    }
    readings = list(
        db.execute("SELECT * FROM readings WHERE ts_utc >= ? AND ts_utc < ? ORDER BY ts_utc", (u0, u1))
    )
    return readings, weather


def weather_at(weather: dict, ts_utc: str):
    """A percet tartalmazó 15 perces rácspont (lefelé kerekítve)."""
    dt = datetime.fromisoformat(ts_utc)
    slot = dt.replace(minute=dt.minute - dt.minute % 15, second=0)
    for back in range(5):  # hiányzó sáv esetén max. 1 órát lépünk vissza
        w = weather.get((slot - timedelta(minutes=15 * back)).strftime("%Y-%m-%dT%H:%M:%S"))
        if w is not None:
            return w
    return None


def window_kwh(db, d0: datetime, d1: datetime) -> dict:
    """Becsült kWh helyiségenként egy tetszőleges [d0, d1) időablakra (pl. gördülő 24 óra / 30 nap)."""
    readings, weather = load(db, d0, d1)
    wh = {room: 0.0 for room in C.DEVICES}
    for r in readings:
        w = weather_at(weather, r["ts_utc"])
        p = est_power_w(r["room"], r, w["temp_c"] if w else None)
        if p is not None and r["room"] in wh:
            wh[r["room"]] += p / 60.0
    return {room: round(v / 1000, 2) for room, v in wh.items()}


def summarize_day(db, day: date):
    d0 = datetime(day.year, day.month, day.day, tzinfo=LOCAL_TZ)
    readings, weather = load(db, d0, d0 + timedelta(days=1))
    per = defaultdict(lambda: defaultdict(float))
    series = defaultdict(list)
    for r in readings:
        w = weather_at(weather, r["ts_utc"])
        t_out = w["temp_c"] if w else None
        p = est_power_w(r["room"], r, t_out)
        s = per[r["room"]]
        s["perc"] += 1
        s["ok"] += r["ok"]
        if r["ok"]:
            s["be_perc"] += 1 if r["pow"] else 0
            s["futes_perc"] += 1 if (r["pow"] and r["mode"] == 4) else 0
            if r["temsen_c"] is not None:
                s["bent_sum"] += r["temsen_c"]; s["bent_n"] += 1
            if r["pow"] and r["settem"] is not None:
                s["set_sum"] += r["settem"]; s["set_n"] += 1
            if r["pow"] and r["mode"] == 4 and t_out is not None and r["temsen_c"] is not None:
                s["fokora"] += max(0.0, r["temsen_c"] - t_out) / 60.0
        if p is not None:
            s["wh"] += p / 60.0
        series[r["room"]].append((to_local(r["ts_utc"]), r, p))
    temps = [w["temp_c"] for k, w in weather.items() if k >= d0.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")]
    rows = []
    for room in C.DEVICES:
        s = per.get(room)
        if not s:
            continue
        rows.append({
            "nap": day.isoformat(), "helyiseg": room,
            "lefedettseg_pct": round(100 * s["ok"] / 1440, 1),
            "be_ora": round(s["be_perc"] / 60, 2), "futes_ora": round(s["futes_perc"] / 60, 2),
            "atl_bent_c": round(s["bent_sum"] / s["bent_n"], 1) if s["bent_n"] else None,
            "atl_beallitott_c": round(s["set_sum"] / s["set_n"], 1) if s["set_n"] else None,
            "kint_atl_c": round(sum(temps) / len(temps), 1) if temps else None,
            "kint_min_c": min(temps) if temps else None, "kint_max_c": max(temps) if temps else None,
            "fokora_futes": round(s["fokora"], 1),
            "becsult_kwh_KALIBRALATLAN": round(s["wh"] / 1000, 2),
        })
    return rows, series, weather, d0


def plot_day(series, weather, d0: datetime, path) -> None:
    plt.rcParams.update({
        "font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2,
        "ytick.color": INK2, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
        "axes.spines.top": False, "axes.spines.right": False,
    })
    fig, (ax1, ax2, ax3) = plt.subplots(
        3, 1, figsize=(12.5, 8.5), sharex=True, gridspec_kw={"height_ratios": [3, 2, 1]}
    )
    wx = sorted((to_local(k), w) for k, w in weather.items())
    if wx:
        ax1.plot([t for t, _ in wx], [w["temp_c"] for _, w in wx], color=OUTDOOR, lw=2, label="kint (Open-Meteo)")
        ax3.fill_between([t for t, _ in wx], [w["shortwave_wm2"] or 0 for _, w in wx], step="post",
                         color="#f2a600", alpha=0.35, lw=0)
        ax3.plot([t for t, _ in wx], [w["shortwave_wm2"] or 0 for _, w in wx], color="#d28e05", lw=1.2,
                 drawstyle="steps-post")
    for room, pts in series.items():
        c = COLORS.get(room, INK)
        ok = [(t, r, p) for t, r, p in pts if r["ok"]]
        if not ok:
            continue
        ax1.plot([t for t, *_ in ok], [r["temsen_c"] for _, r, _ in ok], color=c, lw=2, label=f"{room} " + C.tr("bent", "indoor"))
        ax1.plot([t for t, *_ in ok], [r["settem"] if r["pow"] else None for _, r, _ in ok], color=c, lw=1.5,
                 ls=(0, (4, 3)), drawstyle="steps-post", label=f"{room} " + C.tr("beállított", "setpoint"))
        ax2.plot([t for t, *_ in ok], [p for *_, p in ok], color=c, lw=1.5, label=room)
        t_last, r_last, _ = ok[-1]
        ax1.annotate(room, (t_last, r_last["temsen_c"]), xytext=(4, 0), textcoords="offset points",
                     color=INK, fontsize=8, va="center")
    ax1.set_ylabel("°C")
    ax1.set_title(C.tr("Hőmérsékletek", "Temperatures") + f" – {d0:%Y-%m-%d}", loc="left", color=INK, fontsize=11)
    ax1.legend(loc="upper left", bbox_to_anchor=(1.01, 1), frameon=False, fontsize=8)
    ax2.set_ylabel("W")
    ax2.set_title(C.tr("Becsült elektromos teljesítmény (KALIBRÁLATLAN modell, nem mérés)",
                           "Estimated electrical power (UNCALIBRATED model, not a measurement)"), loc="left",
                  color=INK, fontsize=10)
    ax2.legend(loc="upper left", bbox_to_anchor=(1.01, 1), frameon=False, fontsize=8)
    ax2.set_ylim(bottom=0)
    ax3.set_ylabel("W/m²")
    ax3.set_title(C.tr("Napsugárzás (globál, vízszintes)", "Solar radiation (global horizontal)"), loc="left", color=INK, fontsize=10)
    ax3.set_ylim(0, max(100, ax3.get_ylim()[1]))
    ax3.set_xlim(d0, d0 + timedelta(days=1))
    ax3.xaxis.set_major_locator(mdates.HourLocator(byhour=range(0, 24, 2), tz=LOCAL_TZ))
    ax3.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M", tz=LOCAL_TZ))
    fig.tight_layout()
    fig.savefig(path, dpi=110, facecolor="white")
    plt.close(fig)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date")
    ap.add_argument("--days", type=int, default=2)
    a = ap.parse_args()
    C.REPORT_DIR.mkdir(exist_ok=True)
    db = sqlite3.connect(C.DB_PATH)
    days = [date.fromisoformat(a.date)] if a.date else [
        C.today_local() - timedelta(days=i) for i in range(a.days - 1, -1, -1)
    ]
    all_rows = []
    for day in days:
        rows, series, weather, d0 = summarize_day(db, day)
        if not rows:
            print(f"{day}: " + C.tr("nincs adat", "no data"))
            continue
        all_rows += rows
        png = C.REPORT_DIR / f"nap_{day.isoformat()}.png"
        plot_day(series, weather, d0, png)
        print(f"{day}: " + C.tr("grafikon", "chart") + f" -> {png}")
    if not all_rows:
        return 1
    cols = list(all_rows[0].keys())
    print("\n" + " | ".join(cols))
    for r in all_rows:
        print(" | ".join(str(r[c]) for c in cols))
    out = C.REPORT_DIR / "napi_osszesito.csv"
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols, delimiter=";")
        w.writeheader()
        w.writerows(all_rows)
    print("\nCSV (" + C.tr("Excel-barát", "Excel-friendly") + f", ';') -> {out}")
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
