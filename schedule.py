"""Heti fűtési menetrend: tárolás (data/schedule.json), validálás, aktuális sáv számítása.

Szabály: egy sor = "HH:MM-től ennyi °C", a következő sorig érvényes. A nap első sora előtt
az előző nap (annak naptípusa szerinti) utolsó sora él. Munkanap / hétvége; a magyar
munkaszüneti napok hétvégének számítanak (kapcsolható).
"""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from datetime import date, datetime, timedelta

import config as C

PATH = C.DB_PATH.parent / "schedule.json"
STATE_PATH = C.DB_PATH.parent / "schedule_state.json"
PRESENCE_PATH = C.DB_PATH.parent / "presence.json"
_lock = threading.Lock()

DEFAULT = {
    "enabled": True,
    "power_on": False,              # True: a váltás be is kapcsolja (és fűtésre állítja) a gépet
    "holidays_as_weekend": True,
    "common": {"WdSpd": 0, "SwUpDn": 6, "Tur": 0, "Quiet": 0, "SwhSlp": 0},
    # helyiségenként {"workday": [["HH:MM", °C], ...], "weekend": [...]}; üres lista = aznap kézi vezérlés
    "rooms": {room: {"workday": [], "weekend": []} for room in C.DEVICES},
}
COMMON_ALLOWED = {"WdSpd": range(0, 6), "SwUpDn": range(0, 12), "Tur": (0, 1), "Quiet": (0, 2), "SwhSlp": (0, 1)}


# ---------------------------------------------------------------- ünnepnapok

def _easter(y: int) -> date:
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = (h + l - 7 * m + 114) % 31 + 1
    return date(y, month, day)


def hu_holidays(y: int) -> dict[date, str]:
    e = _easter(y)
    return {
        date(y, 1, 1): "Újév", date(y, 3, 15): "Nemzeti ünnep", e - timedelta(days=2): "Nagypéntek",
        e + timedelta(days=1): "Húsvéthétfő", date(y, 5, 1): "A munka ünnepe",
        e + timedelta(days=50): "Pünkösdhétfő", date(y, 8, 20): "Államalapítás",
        date(y, 10, 23): "Nemzeti ünnep", date(y, 11, 1): "Mindenszentek",
        date(y, 12, 24): "Szenteste", date(y, 12, 25): "Karácsony", date(y, 12, 26): "Karácsony",
    }


_HOLIDAY_EN = {
    "Újév": "New Year's Day", "Nemzeti ünnep": "National Day", "Nagypéntek": "Good Friday",
    "Húsvéthétfő": "Easter Monday", "A munka ünnepe": "Labour Day", "Pünkösdhétfő": "Whit Monday",
    "Államalapítás": "State Foundation Day", "Mindenszentek": "All Saints' Day", "Szenteste": "Christmas Eve",
    "Karácsony": "Christmas",
}


def holiday_name(name: str | None) -> str | None:
    """A (magyar) ünnepnap neve a kérés nyelvén."""
    return name if name is None else C.tr(name, _HOLIDAY_EN.get(name, name))


# ---------------------------------------------------------------- tárolás

def _validate(cfg: dict) -> dict:
    out = {
        "enabled": bool(cfg.get("enabled", True)),
        "power_on": bool(cfg.get("power_on", False)),
        "holidays_as_weekend": bool(cfg.get("holidays_as_weekend", True)),
        "common": {},
        "rooms": {},
    }
    for k, v in (cfg.get("common") or {}).items():
        if k not in COMMON_ALLOWED or not isinstance(v, int) or v not in COMMON_ALLOWED[k]:
            raise ValueError(C.tr("érvénytelen közös beállítás", "invalid common setting") + f": {k}={v!r}")
        out["common"][k] = v
    for room, days in (cfg.get("rooms") or {}).items():
        if room not in C.DEVICES:
            raise ValueError(C.tr("ismeretlen helyiség", "unknown room") + f": {room}")
        out["rooms"][room] = {}
        for kind in ("workday", "weekend"):
            rows = []
            for row in days.get(kind) or []:
                t, temp = row[0], row[1]
                hh, mm = (int(x) for x in str(t).split(":"))
                if not (0 <= hh < 24 and 0 <= mm < 60):
                    raise ValueError(C.tr("érvénytelen időpont", "invalid time") + f": {t}")
                if not isinstance(temp, int) or not 16 <= temp <= 30:
                    raise ValueError(C.tr("érvénytelen hőfok", "invalid temperature") + f": {temp}")
                rows.append([f"{hh:02d}:{mm:02d}", temp])
            rows.sort()
            if len({r[0] for r in rows}) != len(rows):
                raise ValueError(f"{room}/{kind}: " + C.tr("ismétlődő időpont", "duplicate time"))
            out["rooms"][room][kind] = rows
    return out


def load() -> dict:
    with _lock:
        if not PATH.exists():
            PATH.parent.mkdir(parents=True, exist_ok=True)
            PATH.write_text(json.dumps(DEFAULT, ensure_ascii=False, indent=2), encoding="utf-8")
            return json.loads(json.dumps(DEFAULT))
        return _validate(json.loads(PATH.read_text(encoding="utf-8")))


def save(cfg: dict) -> dict:
    cfg = _validate(cfg)
    with _lock:
        PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    return cfg


def load_state() -> dict:
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(st: dict) -> None:
    STATE_PATH.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")


# ---------------------------------------------------------------- jelenlét (ma otthon vagyok / nem)

def away_today(d: date) -> bool:
    """True, ha erre a napra „nem vagyok otthon” van beállítva: ekkor a menetrend aznap kimarad."""
    try:
        st = json.loads(PRESENCE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return d.isoformat() in (st.get("away_dates") or [])


def set_away(d: date, away: bool) -> None:
    with _lock:
        try:
            st = json.loads(PRESENCE_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            st = {}
        # csak a mai és jövőbeli napokat őrizzük meg
        dates = {x for x in (st.get("away_dates") or []) if x >= d.isoformat()}
        (dates.add if away else dates.discard)(d.isoformat())
        PRESENCE_PATH.parent.mkdir(parents=True, exist_ok=True)
        PRESENCE_PATH.write_text(json.dumps({"away_dates": sorted(dates)}, indent=2), encoding="utf-8")


# ---------------------------------------------------------------- számítás

def day_kind(cfg: dict, d: date) -> tuple[str, str | None]:
    hol = hu_holidays(d.year).get(d) if cfg.get("holidays_as_weekend", True) else None
    if hol or d.weekday() >= 5:
        return "weekend", hol
    return "workday", None


@dataclass
class Slot:
    id: str
    start: datetime
    temp: int
    kind: str


def _transitions(cfg: dict, room: str, d: date) -> list[Slot]:
    kind, _ = day_kind(cfg, d)
    rows = cfg["rooms"].get(room, {}).get(kind, [])
    out = []
    for t, temp in rows:
        hh, mm = (int(x) for x in t.split(":"))
        start = datetime(d.year, d.month, d.day, hh, mm)
        out.append(Slot(f"{start:%Y-%m-%dT%H:%M}|{temp}", start, temp, kind))
    return out


def current_slot(cfg: dict, room: str, now: datetime) -> Slot | None:
    """Az utolsó, now-nál nem későbbi váltás (max. 7 napot néz vissza)."""
    for back in range(0, 8):
        d = now.date() - timedelta(days=back)
        past = [s for s in _transitions(cfg, room, d) if s.start <= now]
        if past:
            return past[-1]
    return None


def upcoming(cfg: dict, room: str, now: datetime, n: int = 3) -> list[Slot]:
    out = []
    for fwd in range(0, 8):
        d = now.date() + timedelta(days=fwd)
        out += [s for s in _transitions(cfg, room, d) if s.start > now]
        if len(out) >= n:
            break
    return out[:n]
