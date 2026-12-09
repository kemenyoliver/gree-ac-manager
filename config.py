"""Közös beállítások. / Shared settings."""

import contextvars
import json
import os
import re
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo  # Windows alatt a "tzdata" csomag kell hozzá

BASE = Path(__file__).resolve().parent
SETTINGS_PATH = Path(os.environ.get("GREE_SETTINGS", BASE / "settings.json"))


def _load_settings() -> dict:
    """settings.json (a settings.example.json mintájára) – helyiségek, hely, áramár, háttér.
    Hiányában üres beállítás: a szerver elindul, de nincs klíma (lásd README)."""
    if not SETTINGS_PATH.exists():
        return {}
    try:
        return json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    except ValueError as e:
        raise SystemExit(f"invalid {SETTINGS_PATH.name}: {e}")


SETTINGS = _load_settings()

# ---- nyelv / language ---------------------------------------------------------------
# settings.json "language": "hu" | "en" | "auto" (auto: a webapp a böngésző nyelvét követi; a szerver
# naplói és a parancssori eszközök ilyenkor angolul írnak). GREE_LANG környezeti változó felülírja.
LANG_SETTING = (os.environ.get("GREE_LANG") or SETTINGS.get("language") or "auto").strip().lower()
LANG = LANG_SETTING if LANG_SETTING in ("hu", "en") else "en"
_req_lang: contextvars.ContextVar[str | None] = contextvars.ContextVar("lang", default=None)


def set_request_lang(v: str | None) -> None:
    """A webapp kérésének nyelve (X-Lang fejléc) – az API szövegei (hibaüzenetek stb.) ezt követik."""
    _req_lang.set(v if v in ("hu", "en") else None)


def lang() -> str:
    return _req_lang.get() or LANG


def tr(hu: str, en: str) -> str:
    """Kétnyelvű szöveg: a kérés (vagy a szerver) nyelve szerint."""
    return hu if lang() == "hu" else en

# A menetrend és a napi összesítők a beállított időzóna szerint számolnak,
# függetlenül a futtató gép (pl. UTC-s VPS) időzónájától.
LOCAL_TZ = ZoneInfo(SETTINGS.get("timezone") or "Europe/Budapest")


def now_local() -> datetime:
    """Magyar helyi idő, időzóna nélküli (naiv) datetime-ként."""
    return datetime.now(LOCAL_TZ).replace(tzinfo=None)


def today_local() -> date:
    return now_local().date()


def run_async(coro):
    """asyncio.run Windows alatt SelectorEventLoop-pal (az aiomqtt-nek kell; a Proactorban nincs add_reader).
    Python 3.11-kompatibilis: az asyncio.run(loop_factory=...) csak 3.12-től van, az asyncio.Runner 3.11-től."""
    import asyncio
    import sys

    if sys.platform == "win32":
        with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
            return runner.run(coro)
    return asyncio.run(coro)


def quiet_cloud_logs() -> None:
    """A greeclimate-davo22 importkor DEBUG-ra állítja a naplózást, ami a belépési tokent és az e-mail címet
    is kiírja. Ezt importálás ELŐTT hívd: a mi beállításunk után a könyvtár basicConfig-ja hatástalan."""
    import logging

    if not logging.getLogger().handlers:
        logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    for name in ("greeclimate_davo22", "aiohttp", "aiomqtt"):
        logging.getLogger(name).setLevel(logging.WARNING)


def load_env() -> dict:
    """A .env (KULCS=érték) + a GREE_* környezeti változók. Jelszót soha ne naplózz!"""
    env = {}
    p = BASE / ".env"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    env.update({k: v for k, v in os.environ.items() if k.startswith("GREE_")})
    return env


ENV = load_env()
# "local": UDP a helyi hálózaton (a gépnek otthon kell lennie)
# "cloud": Gree+ felhőn át (bárhol futhat, internet kell) – nem hivatalos protokoll!
BACKEND = (ENV.get("GREE_BACKEND") or SETTINGS.get("backend") or "local").strip().lower()
# GREE_READONLY=1: csak olvasás – a menetrend nem fut, és a vezérlő parancsok le vannak tiltva (teszteléshez)
READONLY = ENV.get("GREE_READONLY", "").strip() in ("1", "true", "yes")
CLOUD_SERVERS = ["Australia", "China Mainland", "East South Asia", "Europe", "India", "Middle East",
                 "North American", "Russia", "South American"]
_EU = {"hungary", "magyarország", "magyarorszag", "austria", "germany", "slovakia", "romania",
       "croatia", "slovenia", "serbia", "poland", "czechia", "italy"}


def cloud_region() -> str:
    v = (ENV.get("GREE_REGION") or SETTINGS.get("cloud_region") or "Europe").strip()
    return v if v in CLOUD_SERVERS else ("Europe" if v.lower() in _EU else v)


DB_PATH = Path(os.environ.get("GREE_DB", BASE / "data" / "gree.sqlite"))  # teszthez felülírható
LOG_DIR = BASE / "logs"
REPORT_DIR = BASE / "reports"



def _location() -> tuple[float | None, float | None]:
    """settings.json "location": {"lat": .., "lon": ..} – kötelező az időjáráshoz, nincs alapértelmezés.
    Hiányában az időjárás (és így a fűtési fogyasztásbecslés) ki van kapcsolva."""
    loc = SETTINGS.get("location") or {}
    try:
        lat, lon = float(loc["lat"]), float(loc["lon"])
    except (KeyError, TypeError, ValueError):
        return None, None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise SystemExit(f"settings.json: invalid location {loc!r}")
    return lat, lon


LAT, LON = _location()
HAS_LOCATION = LAT is not None
HOME_NAME = (SETTINGS.get("home_name") or "").strip() or None

# helyiség-azonosító -> eszköz (MAC alapján azonosítunk, az IP csak kiindulópont a helyi módhoz)
_ID_RE = re.compile(r"^[a-z0-9_-]{1,32}$")
DEVICES: dict[str, dict] = {}
for _d in SETTINGS.get("devices") or []:
    _id = str(_d.get("id", "")).strip().lower()
    if not _ID_RE.match(_id):
        raise SystemExit(f"settings.json: invalid device id {_id!r} (use lowercase letters, digits, _ or -)")
    DEVICES[_id] = {
        "name": str(_d.get("name") or _id),
        "mac": str(_d.get("mac", "")).replace(":", "").replace("-", "").lower(),
        "ip": str(_d.get("ip") or ""),
        "ua_w_per_k": float(_d.get("ua_w_per_k", 100.0)),
    }
BROADCAST = SETTINGS.get("broadcast") or "255.255.255.255"

POLL_SECONDS = 30   # élő "Most" értékhez; a readings tábla percre kerekít (a perc utolsó mérése marad)
WEATHER_EVERY_SECONDS = 15 * 60
TEMSEN_OFFSET = 40  # igazolva: app 18/19 °C == nyers 58/59

STATUS_COLS = [
    "Pow", "Mod", "SetTem", "TemSen", "TemUn", "TemRec", "WdSpd", "Health", "Lig",
    "SwUpDn", "SwingLfRig", "Quiet", "Tur", "SwhSlp", "StHt", "SvSt", "Blo", "AllErr",
    "rssi",  # Wi-Fi jel (nem minden modul küldi)
    "Defrost",  # leolvasztás
    # további mezők (nem minden modul ismeri; amelyik nem, None marad):
    "EnvTem",      # kompenzált benti hőm. (+40) = TemSen + CpsTem
    "CpsTem",      # fűtési hőmérséklet-kompenzáció [K]
    "TemsSenOut",  # (+40) talán a kültéri egység érzékelője – ellenőrizetlen
    "DFPoint",     # valószínűleg leolvasztási beállítás
    "Buzzer_ON_OFF",  # 1 = hangjelzés KI
]

MODE_NAMES = {0: "Auto", 1: "Cool", 2: "Dry", 3: "Fan", 4: "Heat"}

# Áramár a költségbecsléshez (alapértelmezés: magyar rezsicsökkentett bruttó ár, Ft/kWh)
PRICE_FT_PER_KWH = float(SETTINGS.get("price_per_kwh", 36.0))
CURRENCY = str(SETTINGS.get("currency") or "Ft")

# ---- Fogyasztásbecslés (a klímák nem küldenek fogyasztási adatot) ------------
# Alapértékek egy ~3,5 kW-os Gree-platformú split adatlapjáról (pl. Azuri AZI-WO35VG): fűtés 3,81 kW,
# névleges felvett 990 W (tartomány 180–1500 W), SCOP 4,0–4,1  -> COP(+7 °C) ≈ 3,85
#
# Tartási igény:  Q = UA * (T_beállított - T_kint)  [W hő]
# Termosztát-állapot a (bent - beállított) különbség szerint (TemSen egész fok!):
#   >= +2 K: üresjárat (kompresszor áll)        -> idle_w
#      +1 K: részterhelés / ki-be kapcsolgatás   -> Q * demand[+1]
#       0 K: tartás                              -> Q
#      -1 K: felfűtés                            -> Q * demand[-1]
#   <= -2 K: teljes gőz                          -> max_input_w
# Elektromos: P = clamp(f*Q / COP(T_kint), 0, max_input_w) + running_extra_w
# A helyiségenkénti hőveszteség-tényező (ua_w_per_k) a settings.json devices[] elemeiben van
# (durván: alapterület m2 * belmagasság m * 1,6 W/(m3K)); a modell többi paramétere a
# settings.json "estimate" kulcsában felülírható (más klímatípushoz más adatlap-értékek).
ESTIMATE = {
    "cop_at_0c": 3.18, "cop_slope_per_k": 0.096, "cop_min": 1.8, "cop_max": 4.8,  # COP(7)=3,85, COP(-7)=2,5
    "min_input_w": 180.0, "rated_input_w": 990.0, "max_input_w": 1500.0,
    "demand": {"2": 0.0, "1": 0.35, "0": 1.0, "-1": 1.4},
    "idle_w": 30.0,           # bekapcsolva, kompresszor áll: ventilátor + elektronika
    "defrost_w": 900.0,       # leolvasztás (Defrost=1): a kompresszor ~névlegesen jár, a beltéri ventilátor áll
    "running_extra_w": 25.0,  # beltéri ventilátor + elektronika kompresszor-üzem mellett
    "standby_w": 3.0,
}
ESTIMATE.update(SETTINGS.get("estimate") or {})
for _id, _d in DEVICES.items():
    ESTIMATE[_id] = {"ua_w_per_k": _d["ua_w_per_k"]}
