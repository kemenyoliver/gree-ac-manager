"""Klíma webapp: naplózó + REST API + PWA frontend egy folyamatban.

    .venv\\Scripts\\python.exe server.py        # http://127.0.0.1:8765
Kívülről: `tailscale serve --bg 8765`  ->  https://<gép>.<tailnet>.ts.net (csak a tailneten)
"""

from __future__ import annotations

import asyncio
import json
import logging
import sqlite3
import sys
import time
import urllib.request
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone

import uvicorn
from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

import config as C
import gree_report as R
import calibration as CAL
import schedule as S
from gree_logger import Collector, CommandError, home_name, setup_logging, temsen_c

log = logging.getLogger("server")
STATIC = C.BASE / "web"
HOST, PORT = "127.0.0.1", 8765

collector: Collector | None = None
sched_state: dict = {}


async def scheduler_loop() -> None:
    """Váltáskor (és induláskor / alvás után pótlólag) beállítja az aktuális sáv hőfokát."""
    global sched_state
    sched_state = S.load_state()
    if C.READONLY:
        log.info(T("csak olvasó mód: a menetrend nem fut", "read-only mode: the schedule is not running"))
        return
    await asyncio.sleep(5)  # az első státusz-lekérdezés fusson le előbb
    while True:
        try:
            cfg = await asyncio.to_thread(S.load)
            if cfg["enabled"]:
                now = C.now_local()
                kind, _ = S.day_kind(cfg, now.date())
                away = await asyncio.to_thread(S.away_today, now.date())
                for name, room in collector.rooms.items():
                    if not cfg["rooms"].get(name, {}).get(kind):
                        continue  # a mai naptípusra nincs menetrend (pl. hétvége) -> kézi vezérlés, nem nyúlunk hozzá
                    slot = S.current_slot(cfg, name, now)
                    if slot is None or sched_state.get(name, {}).get("id") == slot.id:
                        continue
                    if away and slot.start.date() == now.date():
                        continue  # „ma nem vagyok otthon”: a mai váltások kimaradnak (visszakapcsolva pótlódik)
                    last = room.last or {}
                    entry = {"id": slot.id, "temp": slot.temp, "at": now.isoformat(timespec="seconds")}
                    if not cfg["power_on"] and last.get("Mod") not in (None, 4):
                        entry["result"] = "skipped_not_heat"   # a webapp fordítja
                    else:
                        props = dict(cfg["common"]) | {"SetTem": slot.temp}
                        if cfg["power_on"]:
                            props |= {"Pow": 1, "Mod": 4}
                        try:
                            await room.command(collector.db, props, source="menetrend")
                            entry["result"] = "set"
                        except Exception as e:  # noqa: BLE001  -> 20 mp múlva újra próbálja
                            log.warning(T("menetrend %s: %r", "schedule %s: %r"), name, e)
                            continue
                    sched_state[name] = entry
                    await asyncio.to_thread(S.save_state, sched_state)
                    log.info(T("menetrend %s: %s", "schedule %s: %s"), name, entry)
        except Exception:  # noqa: BLE001
            log.exception(T("menetrend hiba", "schedule error"))
        await asyncio.sleep(20)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global collector
    collector = Collector()
    tasks = [asyncio.create_task(collector.run_forever()), asyncio.create_task(scheduler_loop())]
    yield
    for t in tasks:
        t.cancel()
    await collector.aclose()


app = FastAPI(lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json")
T = C.tr


@app.middleware("http")
async def request_lang(request: Request, call_next):
    """A webapp az X-Lang fejlécben küldi a választott nyelvet (hu/en); az API szövegei ezt követik."""
    C.set_request_lang(request.headers.get("X-Lang"))
    return await call_next(request)


def ro_db() -> sqlite3.Connection:
    db = sqlite3.connect(f"file:{C.DB_PATH}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    return db


def z(dt_iso: str | None) -> str | None:
    return dt_iso + "Z" if dt_iso else None


def zdt(dt: datetime | None) -> str | None:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if dt else None


# ---------------------------------------------------------------- cache-elt segédek

_cache: dict[str, tuple[float, object]] = {}


async def cached(key: str, ttl: float, fn):
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < ttl:
        return hit[1]
    val = await asyncio.to_thread(fn)
    _cache[key] = (time.monotonic(), val)
    return val


def _weather_now() -> dict | None:
    with ro_db() as db:
        r = db.execute(
            "SELECT * FROM weather WHERE ts_utc <= strftime('%Y-%m-%dT%H:%M:%S','now') ORDER BY ts_utc DESC LIMIT 1"
        ).fetchone()
        return dict(r) | {"ts_utc": z(r["ts_utc"])} if r else None


def _today_summary() -> dict:
    with ro_db() as db:
        rows, *_ = R.summarize_day(db, C.today_local())
    return {r["helyiseg"]: r for r in rows}


def _forecast_raw() -> dict:
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={C.LAT}&longitude={C.LON}"
        "&hourly=temperature_2m,relative_humidity_2m,shortwave_radiation,cloud_cover,wind_speed_10m,precipitation_probability"
        "&daily=temperature_2m_min,temperature_2m_max,sunrise,sunset,sunshine_duration"
        "&forecast_days=3&timezone=UTC"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "gree-ac-web/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


# ---------------------------------------------------------------- API


@app.get("/api/state")
async def api_state():
    wnow = await cached("wnow", 30, _weather_now)
    today = await cached("today", 60, _today_summary)
    t_out = wnow["temp_c"] if wnow else None
    rooms = {}
    for name, r in collector.rooms.items():
        d = r.last or {}
        row = {
            "ok": 1 if r.last else 0, "pow": d.get("Pow"), "mode": d.get("Mod"),
            "temsen_c": temsen_c(d.get("TemSen")), "settem": d.get("SetTem"), "defrost": d.get("Defrost"),
        }
        est = R.est_power_w(name, row, t_out) if r.last else None
        dstate = R.demand_state(row) if d.get("Pow") and d.get("Mod") == 4 else None
        online = r.last_ok_utc is not None and (datetime.now(timezone.utc) - r.last_ok_utc).total_seconds() < 180
        rooms[name] = {
            "online": online, "last_ok": zdt(r.last_ok_utc), "props": d,
            "temp_in": row["temsen_c"],
            "est_w": round(est) if est is not None else None,
            "demand": "defrost" if d.get("Defrost") == 1 and d.get("Pow") else dstate,
            "envtem_c": temsen_c(d.get("EnvTem")), "cpstem": d.get("CpsTem"),
            "out_sensor_c": temsen_c(d.get("TemsSenOut")),
            "cop_est": round(R.cop(t_out), 2) if t_out is not None else None,
            "today": today.get(name),
            "ip": r.ip, "mac": r.mac, "hid": r.hid, "cipher": r.cipher,
        }
    return {"now": zdt(datetime.now(timezone.utc)), "last_poll": zdt(collector.last_poll_utc),
            "weather": wnow, "rooms": rooms, "home": C.HOME_NAME or home_name(),
            "presence": await asyncio.to_thread(_presence)}


def _presence() -> dict:
    """Mai jelenlét + van-e egyáltalán mára menetrend (hétvégén / kikapcsolt menetrendnél nincs mit kihagyni)."""
    cfg = S.load()
    today = C.today_local()
    kind, hol = S.day_kind(cfg, today)
    has = cfg["enabled"] and any(cfg["rooms"].get(r, {}).get(kind) for r in C.DEVICES)
    return {"date": today.isoformat(), "away": S.away_today(today), "has_schedule": bool(has),
            "day_kind": kind, "holiday": S.holiday_name(hol)}


@app.post("/api/presence")
async def api_presence(body: dict = Body(...)):
    """{"away": true|false} – csak a mai napra szól, éjfélkor magától visszaáll „otthon”-ra."""
    away = body.get("away")
    if not isinstance(away, bool):
        raise HTTPException(400, T("away: true/false kell", "away: expected true/false"))
    await asyncio.to_thread(S.set_away, C.today_local(), away)
    return await asyncio.to_thread(_presence)


@app.get("/api/config")
async def api_config():
    """A frontendnek: helyiségek sorrendben, megjelenítendő névvel; pénznem; háttér."""
    return {"devices": [{"id": k, "name": v["name"]} for k, v in C.DEVICES.items()],
            "currency": C.CURRENCY, "price_per_kwh": C.PRICE_FT_PER_KWH, "backend": C.BACKEND,
            "home": C.HOME_NAME or home_name(), "language": C.LANG_SETTING,
            "has_location": C.HAS_LOCATION}


@app.post("/api/rooms/{room}/set")
async def api_set(room: str, request: Request, props: dict = Body(...)):
    r = collector.rooms.get(room)
    if r is None:
        raise HTTPException(404, T("ismeretlen helyiség", "unknown room"))
    who = request.headers.get("Tailscale-User-Login", "local")
    try:
        state = await r.command(collector.db, props, source=f"webapp:{who}")
    except CommandError as e:
        raise HTTPException(400, str(e))
    except RuntimeError as e:
        raise HTTPException(502, str(e))
    _cache.pop("today", None)
    return {"room": room, "props": state}


def _history(day: date) -> dict:
    d0 = datetime(day.year, day.month, day.day, tzinfo=R.LOCAL_TZ)
    with ro_db() as db:
        readings, weather = R.load(db, d0, d0 + timedelta(days=1))
    out = {name: [] for name in C.DEVICES}
    for r in readings:
        w = R.weather_at(weather, r["ts_utc"])
        p = R.est_power_w(r["room"], r, w["temp_c"] if w else None)
        if r["room"] in out:
            out[r["room"]].append([
                z(r["ts_utc"]), r["temsen_c"] if r["ok"] else None,
                r["settem"] if r["ok"] and r["pow"] else None,
                r["pow"] if r["ok"] else None, r["mode"] if r["ok"] else None,
                round(p) if p is not None else None,
            ])
    wx = [[z(k), w["temp_c"], w["shortwave_wm2"], w["rh_pct"]] for k, w in sorted(weather.items())]
    return {"date": day.isoformat(), "cols": ["t", "temp_in", "settem", "pow", "mode", "est_w"],
            "rooms": out, "weather": wx}


@app.get("/api/history")
async def api_history(day: str | None = None):
    d = date.fromisoformat(day) if day else C.today_local()
    return await asyncio.to_thread(_history, d)


def _daily(days: int) -> list[dict]:
    rows = []
    with ro_db() as db:
        for i in range(days - 1, -1, -1):
            r, *_ = R.summarize_day(db, C.today_local() - timedelta(days=i))
            rows += r
    return rows


@app.get("/api/daily")
async def api_daily(days: int = 30):
    days = max(1, min(days, 366))
    return await cached(f"daily{days}", 300, lambda: _daily(days))


@app.get("/api/forecast")
async def api_forecast():
    if not C.HAS_LOCATION:
        raise HTTPException(503, T("nincs megadva hely (settings.json \"location\")", "no location set (settings.json \"location\")"))
    try:
        f = await cached("forecast", 1800, _forecast_raw)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, T("Open-Meteo hiba: ", "Open-Meteo error: ") + repr(e))
    h = f["hourly"]
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:00")
    idx = [i for i, t in enumerate(h["time"]) if t >= now][:36]
    # becsült fogyasztás a következő 24 órára (csak fűtés): óránként a menetrend szerinti
    # hőfokkal, ha a menetrend aktív, különben a jelenlegi beállított hőfokkal
    cfg = await asyncio.to_thread(S.load)
    est = {}
    for name, r in collector.rooms.items():
        d = r.last or {}
        if not d or not d.get("Pow") or d.get("Mod") != 4:
            est[name] = {"kwh_24h": 0.0 if d and not d.get("Pow") else None, "settem": d.get("SetTem")}
            continue
        wh = 0.0
        for i in idx[:24]:
            target = d.get("SetTem")
            if cfg["enabled"]:
                t_local = datetime.fromisoformat(h["time"][i]).replace(tzinfo=timezone.utc).astimezone(C.LOCAL_TZ).replace(tzinfo=None)
                slot = S.current_slot(cfg, name, t_local + timedelta(minutes=30))
                target = slot.temp if slot else target
            row = {"ok": 1, "pow": 1, "mode": 4, "temsen_c": target, "settem": target}  # tartás
            wh += R.est_power_w(name, row, h["temperature_2m"][i]) or 0.0
        est[name] = {"kwh_24h": round(wh / 1000, 1), "settem": d.get("SetTem"),
                     "basis": "schedule" if cfg["enabled"] else "setpoint"}
    return {
        "hourly": [
            [h["time"][i] + ":00Z", h["temperature_2m"][i], h["shortwave_radiation"][i],
             h["cloud_cover"][i], h["precipitation_probability"][i], h["wind_speed_10m"][i]]
            for i in idx
        ],
        "daily": f["daily"],
        "est_next24h": est,
    }


def _month_past(today: date) -> dict:
    """A hónap eddigi napjai (ma nélkül) helyiségenként, kWh."""
    out = {name: 0.0 for name in C.DEVICES}
    yesterday = {name: None for name in C.DEVICES}
    with ro_db() as db:
        d = today.replace(day=1)
        while d < today:
            rows, *_ = R.summarize_day(db, d)
            for r in rows:
                out[r["helyiseg"]] += r["becsult_kwh_KALIBRALATLAN"]
                if d == today - timedelta(days=1):
                    yesterday[r["helyiseg"]] = r["becsult_kwh_KALIBRALATLAN"]
            d += timedelta(days=1)
        if today.day == 1:  # tegnap az előző hónapban volt
            rows, *_ = R.summarize_day(db, today - timedelta(days=1))
            for r in rows:
                yesterday[r["helyiseg"]] = r["becsult_kwh_KALIBRALATLAN"]
    return {"month": out, "yesterday": yesterday}


def _rolling(hours: int) -> dict:
    now = datetime.now(timezone.utc)
    with ro_db() as db:
        return R.window_kwh(db, now - timedelta(hours=hours), now)


@app.get("/api/energy")
async def api_energy():
    st = await api_state()
    today = C.today_local()
    past = await cached(f"month{today.isoformat()}", 600, lambda: _month_past(today))
    r24 = await cached("roll24", 60, lambda: _rolling(24))
    r30 = await cached("roll30d", 600, lambda: _rolling(24 * 30))
    rooms = {}
    for name, r in st["rooms"].items():
        t = (r["today"] or {}).get("becsult_kwh_KALIBRALATLAN") or 0.0
        rooms[name] = {
            "now_w": r["est_w"] if r["online"] else None,
            "today_kwh": round(t, 2),
            "yesterday_kwh": past["yesterday"][name],
            "month_kwh": round(past["month"][name] + t, 1),
            "last24h_kwh": r24.get(name), "last30d_kwh": r30.get(name),
        }
    tot = lambda k: round(sum((v[k] or 0) for v in rooms.values()), 2)  # noqa: E731
    days_in_month = (today.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    elapsed = (C.now_local() - datetime(today.year, today.month, 1)).total_seconds() / 86400
    month_tot = tot("month_kwh")
    return {
        "price_ft_per_kwh": C.PRICE_FT_PER_KWH,
        "rooms": rooms,
        "total": {"now_w": tot("now_w"), "today_kwh": tot("today_kwh"), "month_kwh": month_tot,
                  "last24h_kwh": tot("last24h_kwh"), "last30d_kwh": tot("last30d_kwh"),
                  "yesterday_kwh": tot("yesterday_kwh"),
                  # egyszerű havi előrevetítés az eddigi napi átlagból
                  "month_projection_kwh": round(month_tot / elapsed * days_in_month.day, 0) if elapsed > 0.5 else None},
        "estimate": True,
        "calibrated": bool(CAL.load().get("applied")), "scale": CAL.scale(),
    }


def _schedule_view() -> dict:
    cfg = S.load()
    now = C.now_local()
    kind, hol = S.day_kind(cfg, now.date())
    rooms = {}
    for name in C.DEVICES:
        cur = S.current_slot(cfg, name, now)
        rooms[name] = {
            "current": {"start": cur.start.isoformat(), "temp": cur.temp, "kind": cur.kind} if cur else None,
            "next": [{"start": s.start.isoformat(), "temp": s.temp, "kind": s.kind} for s in S.upcoming(cfg, name, now)],
            "applied": sched_state.get(name),
        }
    year = now.year
    hols = sorted((d, n) for d, n in (S.hu_holidays(year) | S.hu_holidays(year + 1)).items() if d >= now.date())[:4]
    return {"config": cfg, "today_kind": kind, "holiday": S.holiday_name(hol), "rooms": rooms, "away_today": S.away_today(now.date()),
            "next_holidays": [[d.isoformat(), S.holiday_name(n)] for d, n in hols]}


@app.get("/api/schedule")
async def api_schedule():
    return await asyncio.to_thread(_schedule_view)


@app.put("/api/schedule")
async def api_schedule_put(cfg: dict = Body(...)):
    try:
        await asyncio.to_thread(S.save, cfg)
    except (ValueError, TypeError, KeyError, IndexError) as e:
        raise HTTPException(400, T("hibás menetrend: ", "invalid schedule: ") + str(e))
    return await asyncio.to_thread(_schedule_view)


# ---------------------------------------------------------------- villanyóra + kalibráció

def _meter_view() -> dict:
    cal = CAL.load()
    with ro_db() as db:
        reads = [dict(r) | {"ts_utc": z(r["ts_utc"])} for r in db.execute("SELECT * FROM meter_readings ORDER BY ts_utc DESC")]
        ivs = CAL.intervals(db)
    return {"readings": reads, "intervals": ivs, "fit": CAL.fit(ivs, cal.get("base_kwh_day_fixed")),
            "calibration": cal, "min_hours": CAL.MIN_HOURS, "base_suggestion": CAL.base_suggestion(ivs)}


@app.get("/api/meter")
async def api_meter():
    return await asyncio.to_thread(_meter_view)


@app.post("/api/meter")
async def api_meter_add(body: dict = Body(...)):
    try:
        ts = datetime.fromisoformat(str(body["ts"]).replace("Z", "+00:00")).astimezone(timezone.utc)
        kwh = float(body["kwh"])
    except (KeyError, ValueError, TypeError):
        raise HTTPException(400, T("hibás időpont vagy óraállás", "invalid time or meter reading"))
    if not 0 <= kwh < 10_000_000:
        raise HTTPException(400, T("az óraállás nem tűnik érvényesnek", "the meter reading does not look valid"))
    if ts > datetime.now(timezone.utc) + timedelta(minutes=10):
        raise HTTPException(400, T("jövőbeli időpont", "time is in the future"))
    ts_s = ts.strftime("%Y-%m-%dT%H:%M:%S")
    db = collector.db
    prev = db.execute("SELECT kwh FROM meter_readings WHERE ts_utc < ? ORDER BY ts_utc DESC LIMIT 1", (ts_s,)).fetchone()
    nxt = db.execute("SELECT kwh FROM meter_readings WHERE ts_utc > ? ORDER BY ts_utc LIMIT 1", (ts_s,)).fetchone()
    if (prev and kwh < prev[0]) or (nxt and kwh > nxt[0]):
        raise HTTPException(400, T("az óraállás nem lehet kisebb egy korábbi (vagy nagyobb egy későbbi) leolvasásnál",
                                  "a reading cannot be lower than an earlier one (or higher than a later one)"))
    try:
        db.execute("INSERT INTO meter_readings (ts_utc, kwh, note, created_utc) VALUES (?,?,?,?)",
                   (ts_s, kwh, (body.get("note") or "")[:200], datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")))
        db.commit()
    except sqlite3.IntegrityError:
        raise HTTPException(400, T("erre az időpontra már van leolvasás", "there is already a reading at this time"))
    return await asyncio.to_thread(_meter_view)


_DATE_RE = None


def _parse_bulk(text: str) -> tuple[list[tuple[str, float, str]], list[str]]:
    """Soronként: dátum [idő] ; óraállás [; megjegyzés]. Elválasztó: ; tab vagy szóköz(ök).
    Dátum: 2026-06-15, 2026.06.15, 2026.06.15., 2026/06/15; idő (nem kötelező): 07:30 – alapból 12:00 helyi idő."""
    import re

    global _DATE_RE
    _DATE_RE = _DATE_RE or re.compile(
        r"^\s*(\d{4})[-./](\d{1,2})[-./](\d{1,2})\.?(?:[ T]+(\d{1,2})[:.](\d{2}))?\s*[;\t ]\s*([0-9][0-9  .,]*?)\s*(?:[;\t]\s*(.*))?$")
    rows, errors = [], []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = _DATE_RE.match(line)
        if not m:
            if n == 1 and not any(ch.isdigit() for ch in line[:4]):
                continue  # fejléc-sor
            errors.append(T(f"{n}. sor: nem értelmezhető", f"line {n}: cannot parse") + f" ({line.strip()[:40]})")
            continue
        y, mo, d, hh, mm, num, note = m.groups()
        num = num.replace(" ", "").replace(" ", "")
        if "," in num and "." in num:          # 12.345,6 -> 12345.6
            num = num.replace(".", "").replace(",", ".")
        else:
            num = num.replace(",", ".")
        try:
            local = datetime(int(y), int(mo), int(d), int(hh or 12), int(mm or 0), tzinfo=C.LOCAL_TZ)
            kwh = float(num)
        except ValueError:
            errors.append(T(f"{n}. sor: hibás dátum vagy szám", f"line {n}: invalid date or number") + f" ({line.strip()[:40]})")
            continue
        if local.astimezone(timezone.utc) > datetime.now(timezone.utc):
            errors.append(T(f"{n}. sor: jövőbeli időpont", f"line {n}: time is in the future"))
            continue
        rows.append((local.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"), kwh, (note or "").strip()[:200]))
    return rows, errors


@app.post("/api/meter/bulk")
async def api_meter_bulk(body: dict = Body(...)):
    rows, errors = _parse_bulk(str(body.get("text", "")))
    if not rows and not errors:
        raise HTTPException(400, T("nincs beolvasható sor", "no readable lines"))
    db = collector.db
    existing = {r[0]: r[1] for r in db.execute("SELECT ts_utc, kwh FROM meter_readings")}
    seen = set()
    for ts, _, _ in rows:
        if ts in existing or ts in seen:
            errors.append(f"{ts[:16]} UTC: " + T("erre az időpontra már van leolvasás", "there is already a reading at this time"))
        seen.add(ts)
    merged = sorted(list(existing.items()) + [(ts, kwh) for ts, kwh, _ in rows])
    for (t0, k0), (t1, k1) in zip(merged, merged[1:]):
        if k1 < k0:
            errors.append(T("csökkenő óraállás", "decreasing meter reading") + f": {t0[:10]} {k0:g} kWh → {t1[:10]} {k1:g} kWh")
    if errors:
        raise HTTPException(400, T("Nem mentettem semmit, javítsd ezeket: ", "Nothing was saved, please fix these: ") + " | ".join(errors[:8]) + (" …" if len(errors) > 8 else ""))
    now_s = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    with db:
        db.executemany("INSERT INTO meter_readings (ts_utc, kwh, note, created_utc) VALUES (?,?,?,?)",
                       [(ts, kwh, note, now_s) for ts, kwh, note in rows])
    view = await asyncio.to_thread(_meter_view)
    view["imported"] = len(rows)
    return view


@app.delete("/api/meter/{rid}")
async def api_meter_del(rid: int):
    collector.db.execute("DELETE FROM meter_readings WHERE id = ?", (rid,))
    collector.db.commit()
    return await asyncio.to_thread(_meter_view)


@app.post("/api/calibration")
async def api_calibration(body: dict = Body(...)):
    """action: "settings" (alapfogyasztás megadása/törlése), "apply" (illesztett szorzó élesítése), "reset"."""
    action = body.get("action")
    cal = dict(CAL.load())
    if action == "settings":
        v = body.get("base_kwh_day_fixed")
        if v in (None, ""):
            cal["base_kwh_day_fixed"] = None
        else:
            try:
                v = float(v)
            except (TypeError, ValueError):
                raise HTTPException(400, T("hibás alapfogyasztás", "invalid base consumption"))
            if not 0 <= v <= 100:
                raise HTTPException(400, T("az alapfogyasztás 0–100 kWh/nap között legyen", "base consumption must be between 0 and 100 kWh/day"))
            cal["base_kwh_day_fixed"] = v
    elif action == "apply":
        view = await asyncio.to_thread(_meter_view)
        f = view["fit"]
        if not f["ok"]:
            raise HTTPException(400, T("nem alkalmazható: ", "cannot be applied: ") + f["msg"])
        cal.update(scale=f["scale"], base_kwh_day=f["base_kwh_day"], applied=True, n=f["n"], r2=f["r2"],
                   updated=C.now_local().isoformat(timespec="minutes"))
    elif action == "reset":
        cal.update(scale=1.0, applied=False, updated=C.now_local().isoformat(timespec="minutes"))
    else:
        raise HTTPException(400, T("ismeretlen művelet", "unknown action"))
    await asyncio.to_thread(CAL.save, cal)
    _cache.clear()  # minden becslés (napi, havi, előrejelzés) újraszámolódik az új szorzóval
    return await asyncio.to_thread(_meter_view)


@app.get("/api/events")
async def api_events(limit: int = 30):
    def q():
        with ro_db() as db:
            return [dict(r) | {"ts_utc": z(r["ts_utc"])} for r in
                    db.execute("SELECT * FROM events ORDER BY id DESC LIMIT ?", (min(limit, 500),))]
    return await asyncio.to_thread(q)


@app.get("/api/model")
async def api_model():
    return {"estimate": C.ESTIMATE, "lat": C.LAT, "lon": C.LON, "poll_s": C.POLL_SECONDS}


# ---------------------------------------------------------------- frontend

@app.get("/sw.js")
async def sw():
    return FileResponse(STATIC / "sw.js", media_type="application/javascript",
                        headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"})


@app.get("/")
async def index():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


app.mount("/", StaticFiles(directory=STATIC), name="static")


@app.exception_handler(Exception)
async def on_error(request: Request, exc: Exception):
    log.exception(T("API hiba %s", "API error %s"), request.url.path)
    return JSONResponse({"detail": T("belső hiba", "internal error")}, status_code=500)


if __name__ == "__main__":
    if sys.platform == "win32" and sys.stdout is not None:
        sys.stdout.reconfigure(encoding="utf-8")
    setup_logging(filename="server.log")
    port = int(C.ENV.get("GREE_PORT", PORT))
    server = uvicorn.Server(uvicorn.Config(app, host=HOST, port=port, log_config=None, access_log=False))
    # a felhős (aiomqtt) rész Windows alatt SelectorEventLoop-ot igényel (a Proactorban nincs add_reader)
    C.run_async(server.serve())
