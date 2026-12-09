"""Gree mag: kapcsolat, státusz-lekérdezés, (engedélylistás) vezérlés, naplózás SQLite-ba.

Önállóan (csak naplózás, vezérlés nélkül):
    .venv\\Scripts\\python.exe gree_logger.py            # végtelen ciklus
    .venv\\Scripts\\python.exe gree_logger.py --once     # egy kör (teszt)
A webapp (server.py) ugyanezt a Collector-t használja, és azon keresztül vezérel.
"""

from __future__ import annotations

import argparse
import asyncio
import ipaddress
import json
import logging
import sqlite3
import sys
import urllib.request
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler

from greeclimate.device import Device
from greeclimate.deviceinfo import DeviceInfo
from greeclimate.discovery import Discovery
from greeclimate.network import Response

import config as C

log = logging.getLogger("gree_logger")

SCHEMA = """
CREATE TABLE IF NOT EXISTS readings (
    ts_utc      TEXT NOT NULL,      -- 'YYYY-MM-DDTHH:MM:SS' UTC
    room        TEXT NOT NULL,
    ok          INTEGER NOT NULL,   -- 1 = jött válasz
    pow INTEGER, mode INTEGER, settem INTEGER, temsen_raw INTEGER, temsen_c REAL,
    wdspd INTEGER, health INTEGER, lig INTEGER, swupdn INTEGER, swinglfrig INTEGER,
    quiet INTEGER, tur INTEGER, swhslp INTEGER, stht INTEGER, svst INTEGER, blo INTEGER,
    allerr INTEGER,
    raw_json    TEXT,
    PRIMARY KEY (ts_utc, room)
);
CREATE TABLE IF NOT EXISTS weather (
    ts_utc      TEXT PRIMARY KEY,   -- 15 perces rács, UTC
    temp_c REAL, rh_pct REAL, wind_kmh REAL, shortwave_wm2 REAL,
    fetched_utc TEXT
);
CREATE TABLE IF NOT EXISTS device_info (
    room TEXT PRIMARY KEY, mac TEXT, ip TEXT, hid TEXT, cipher TEXT, updated_utc TEXT
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts_utc TEXT NOT NULL, room TEXT NOT NULL, source TEXT NOT NULL,
    props_json TEXT NOT NULL, ok INTEGER NOT NULL, detail TEXT
);
CREATE INDEX IF NOT EXISTS ix_readings_room_ts ON readings(room, ts_utc);
CREATE TABLE IF NOT EXISTS meter_readings (      -- villanyóra-leolvasások (kalibráláshoz)
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts_utc TEXT NOT NULL UNIQUE,                  -- a leolvasás időpontja, UTC
    kwh REAL NOT NULL,                            -- az óra állása (kWh, összesített)
    note TEXT,
    created_utc TEXT NOT NULL
);
"""

# Utólag hozzáadott readings-oszlopok (meglévő adatbázisok bővítése induláskor)
MIGRATIONS = {
    "defrost": "INTEGER",        # Defrost (0/1)
    "envtem_c": "REAL",          # EnvTem - 40
    "cpstem": "INTEGER",         # CpsTem (kompenzáció, K)
    "out_sensor_c": "REAL",      # TemsSenOut - 40 (ellenőrzés alatt)
}

# ---- vezérlés: engedélylista ------------------------------------------------
ALLOWED = {
    "Pow": {0, 1},
    "Mod": set(range(0, 5)),          # 0 Auto 1 Hűtés 2 Szárítás 3 Ventilátor 4 Fűtés
    "SetTem": set(range(16, 31)),
    "WdSpd": set(range(0, 6)),        # 0 Auto, 1..5
    "Tur": {0, 1},
    "Quiet": {0, 1, 2},               # greeclimate: be = 2
    "SwhSlp": {0, 1}, "SlpMod": {0, 1},
    "Health": {0, 1}, "Lig": {0, 1}, "Blo": {0, 1}, "StHt": {0, 1}, "SvSt": {0, 1},
    "SwUpDn": set(range(0, 12)), "SwingLfRig": set(range(0, 7)),
    "TemUn": {0}, "TemRec": {0},
    "Buzzer_ON_OFF": {0, 1},          # 0 = csippan, 1 = csendes
}


class CommandError(ValueError):
    pass


def normalize_command(props: dict) -> dict:
    """Validálás + a protokoll szükséges kiegészítései."""
    if C.READONLY:
        raise CommandError(C.tr("csak olvasó mód (GREE_READONLY=1) – a vezérlés le van tiltva",
                                "read-only mode (GREE_READONLY=1) – control is disabled"))
    out = {}
    for k, v in props.items():
        if k not in ALLOWED:
            raise CommandError(C.tr("nem engedélyezett mező", "field not allowed") + f": {k}")
        if isinstance(v, bool):
            v = int(v)
        if not isinstance(v, int) or v not in ALLOWED[k]:
            raise CommandError(C.tr("érvénytelen érték", "invalid value") + f": {k}={v!r}")
        out[k] = v
    if not out:
        raise CommandError(C.tr("üres parancs", "empty command"))
    if "SetTem" in out:  # hőfok csak Celsiusban, egész fokban
        out.setdefault("TemUn", 0)
        out.setdefault("TemRec", 0)
    if "SwhSlp" in out:
        out.setdefault("SlpMod", out["SwhSlp"])
    if out.get("Tur") == 1:
        out["Quiet"] = 0
    if out.get("Quiet", 0) > 0:
        out["Tur"] = 0
    return out


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def open_db() -> sqlite3.Connection:
    C.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(C.DB_PATH)
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript(SCHEMA)
    have = {r[1] for r in db.execute("PRAGMA table_info(readings)")}
    for col, typ in MIGRATIONS.items():
        if col not in have:
            db.execute(f"ALTER TABLE readings ADD COLUMN {col} {typ}")
            log.info(C.tr("adatbázis: új oszlop readings.%s", "database: new column readings.%s"), col)
    # a korábbi sorokban a Defrost csak a raw_json-ban volt
    db.execute("""UPDATE readings SET defrost = json_extract(raw_json, '$.Defrost')
                  WHERE defrost IS NULL AND raw_json LIKE '%"Defrost"%'""")
    db.commit()
    return db


def temsen_c(raw):
    return raw - C.TEMSEN_OFFSET if isinstance(raw, int) and raw >= C.TEMSEN_OFFSET else raw


# ---------------------------------------------------------------- Gree


class Room:
    def __init__(self, name: str, ip: str, mac: str):
        self.name, self.ip, self.mac = name, ip, mac
        self.dev: Device | None = None
        self.data_q: asyncio.Queue[dict] = asyncio.Queue()
        self.res_q: asyncio.Queue[dict] = asyncio.Queue()
        self.lock = asyncio.Lock()
        self.fails = 0
        self.last: dict | None = None        # utolsó sikeres státusz
        self.last_ok_utc: datetime | None = None
        self.hid: str | None = None
        self.cipher: str | None = None

    def drop(self) -> None:
        if self.dev is not None:
            self.dev.close()
        self.dev = None

    async def _connect(self, db: sqlite3.Connection) -> None:
        info = DeviceInfo(self.ip, 7000, self.mac, self.name)
        dev = Device(info, timeout=10, bind_timeout=6)
        await dev.bind()
        dev.add_handler(Response.DATA, lambda data: self.data_q.put_nowait(dict(data)))
        dev.add_handler(Response.RESULT, lambda data: self.res_q.put_nowait(dict(data)))
        self.dev = dev
        await asyncio.sleep(1.0)  # a bind utáni automatikus státuszválasz (benne hid) lefusson
        self.hid, self.cipher = dev.hid, type(dev.device_cipher).__name__
        db.execute(
            "INSERT OR REPLACE INTO device_info VALUES (?,?,?,?,?,?)",
            (self.name, self.mac, self.ip, self.hid, self.cipher, iso(utcnow())),
        )
        db.commit()
        log.info(C.tr("%s: kapcsolódva %s (%s, %s)", "%s: connected %s (%s, %s)"), self.name, self.ip, self.cipher, self.hid)

    @staticmethod
    def _drain(q: asyncio.Queue) -> None:
        while not q.empty():
            q.get_nowait()

    async def _read_locked(self, db: sqlite3.Connection) -> dict | None:
        try:
            if self.dev is None:
                await self._connect(db)
            self._drain(self.data_q)
            await self.dev.update_state(columns=C.STATUS_COLS)  # status, nem cmd
            data = await asyncio.wait_for(self.data_q.get(), 6)
            self.fails = 0
            self.last, self.last_ok_utc = data, utcnow()
            return data
        except Exception as e:  # noqa: BLE001
            self.fails += 1
            log.warning(C.tr("%s: olvasási hiba (%d. egymás után): %r", "%s: read error (%d in a row): %r"), self.name, self.fails, e)
            self.drop()
            if self.fails % 5 == 0:
                await self._rediscover()
            return None

    async def read(self, db: sqlite3.Connection) -> dict | None:
        async with self.lock:
            return await self._read_locked(db)

    async def command(self, db: sqlite3.Connection, props: dict, source: str) -> dict:
        """Vezérlő parancs ("cmd"). Csak a webappból / kifejezett kérésre hívódik."""
        props = normalize_command(props)
        async with self.lock:
            ok, detail = False, None
            try:
                if self.dev is None:
                    await self._connect(db)
                self.dev._dirty.clear()
                for k, v in props.items():
                    self.dev._dirty[k] = v          # mindig küldjük, akkor is, ha a cache szerint egyezik
                    self.dev._properties[k] = v
                self._drain(self.res_q)
                await self.dev.push_state_update()
                res = await asyncio.wait_for(self.res_q.get(), 6)
                ok, detail = True, json.dumps(res, separators=(",", ":"))
            except Exception as e:  # noqa: BLE001
                detail = repr(e)
                log.warning(C.tr("%s: parancs hiba %s: %r", "%s: command error %s: %r"), self.name, props, e)
                self.drop()
            finally:
                if self.dev is not None:
                    self.dev._dirty.clear()
                db.execute(
                    "INSERT INTO events (ts_utc, room, source, props_json, ok, detail) VALUES (?,?,?,?,?,?)",
                    (iso(utcnow()), self.name, source, json.dumps(props), int(ok), detail),
                )
                db.commit()
            log.info(C.tr("%s: parancs %s -> %s", "%s: command %s -> %s"), self.name, props, "OK" if ok else "FAIL")
            await asyncio.sleep(0.4)
            state = await self._read_locked(db)  # friss állapot vissza
        if not ok:
            raise RuntimeError(C.tr("a klíma nem nyugtázta a parancsot", "the AC did not acknowledge the command") + f" ({detail})")
        return state or {}

    async def _rediscover(self) -> None:
        """Ha a DHCP új IP-t adott, MAC alapján megkeressük."""
        disc = Discovery()
        try:
            infos = await disc.scan(wait_for=4, target_addresses=[ipaddress.IPv4Address(C.BROADCAST)])
        finally:
            disc.close()
        for inf in infos:
            if inf.mac.replace(":", "").lower() == self.mac and inf.ip != self.ip:
                log.warning(C.tr("%s: új IP %s -> %s", "%s: new IP %s -> %s"), self.name, self.ip, inf.ip)
                self.ip = inf.ip


# ---------------------------------------------------------------- Gree+ felhő (nem hivatalos)


HOME_FILE = C.DB_PATH.parent / "home.json"


def save_home_name(name: str) -> None:
    try:
        HOME_FILE.write_text(json.dumps({"name": name}, ensure_ascii=False), encoding="utf-8")
    except OSError as e:
        log.warning(C.tr("home.json írása: %s", "writing home.json: %s"), e)


def home_name() -> str | None:
    """Gree+ home neve: .env GREE_HOME_NAME felülírja, különben a felhőből elmentett érték."""
    if C.ENV.get("GREE_HOME_NAME"):
        return C.ENV["GREE_HOME_NAME"]
    try:
        return json.loads(HOME_FILE.read_text(encoding="utf-8")).get("name") or None
    except (OSError, ValueError):
        return None


class CloudSession:
    """Egy közös belépés a Gree+ felhőbe (greeclimate-davo22); hiba után újra belép."""

    def __init__(self) -> None:
        self.disc = None
        self.gateway = None
        self.infos: dict[str, object] = {}
        self.devices: dict[str, object] = {}
        self.lock = asyncio.Lock()

    async def _start(self) -> None:
        C.quiet_cloud_logs()   # a könyvtár DEBUG-naplója tokent / e-mailt írna ki
        from greeclimate_davo22.cloud_discovery import CloudDiscovery
        from greeclimate_davo22.cloud_gateway import GreeCloudGateway

        env = C.ENV
        if not env.get("GREE_USER") or not env.get("GREE_PASS"):
            raise RuntimeError(C.tr("hiányzik a GREE_USER / GREE_PASS a .env-ből", "GREE_USER / GREE_PASS missing from .env"))
        self.disc = CloudDiscovery(username=env["GREE_USER"], password=env["GREE_PASS"], server=C.cloud_region())
        await self.disc.authenticate()
        infos = await self.disc.scan()
        self.infos = {i.mac.replace(":", "").lower(): i for i in infos}
        self.gateway = GreeCloudGateway(self.disc.api)
        log.info(C.tr("felhő: belépve, %d eszköz", "cloud: logged in, %d devices"), len(self.infos))
        try:
            await self._fetch_home_name()
        except Exception as e:  # nem kritikus
            log.warning(C.tr("felhő: a home nevét nem sikerült lekérni: %s", "cloud: could not fetch the home name: %s"), e)

    async def _fetch_home_name(self) -> None:
        """A Gree+ appban megadott 'home' neve (amelyikben a klímáink vannak) -> data/home.json."""
        api = self.disc.api
        homes = await api.get_homes()
        ours = {v["mac"] for v in C.DEVICES.values()}
        name = None
        for h in homes:
            devs = await api.get_devices(h.id)
            if any(d.mac.replace(":", "").lower() in ours for d in devs):
                name = h.name
                break
        if name is None and len(homes) == 1:
            name = homes[0].name
        if name:
            save_home_name(name)
            log.info(C.tr("felhő: home = %s", "cloud: home = %s"), name)

    async def device(self, mac: str):
        from greeclimate_davo22.cloud_device import CloudDevice
        from greeclimate_davo22.deviceinfo import DeviceInfo as CloudDI

        async with self.lock:
            if self.disc is None:
                await self._start()
            if mac in self.devices:
                return self.devices[mac]
            info = self.infos.get(mac)
            if info is None:
                raise RuntimeError(f"{mac}: " + C.tr("nincs a felhőfiók eszközei között", "not among the cloud account's devices"))
            dev = CloudDevice(
                self.disc.mqtt_client,
                CloudDI(ip="cloud", port=0, mac=info.mac, name=info.name, model=info.model, version=info.version),
                device_key=info.key, gateway=self.gateway, parent_mac=info.parent_mac or None,
            )
            await dev.bind()  # MQTT-feliratkozás / átjáró kiválasztása + első "status"
            self.devices[mac] = dev
            return dev

    async def reset(self) -> None:
        async with self.lock:
            for d in self.devices.values():
                try:
                    await d.close()
                except Exception:  # noqa: BLE001
                    pass
            self.devices.clear()
            if self.disc is not None:
                try:
                    await self.disc.close()
                except Exception:  # noqa: BLE001
                    pass
            self.disc = self.gateway = None
            log.info(C.tr("felhő: munkamenet lezárva, következő kérésnél újra belép", "cloud: session closed, will log in again on the next request"))


class CloudRoom(Room):
    """Ugyanaz a felület, mint a helyi Room-é, de a Gree+ felhőn keresztül."""

    def __init__(self, name: str, ip: str, mac: str, session: CloudSession):
        super().__init__(name, ip, mac)
        self.session = session
        self.ip = "cloud"   # a webapp fordítja

    def drop(self) -> None:  # a felhő-munkamenet közös, itt nincs mit lezárni
        pass

    async def _dev(self, db: sqlite3.Connection):
        dev = await self.session.device(self.mac)
        if self.cipher is None:
            self.cipher = "cloud (" + ("MQTT" if dev.uses_mqtt else "TLS gateway") + ")"
            db.execute("INSERT OR REPLACE INTO device_info VALUES (?,?,?,?,?,?)",
                       (self.name, self.mac, self.ip, dev.hid, self.cipher, iso(utcnow())))
            db.commit()
        return dev

    async def _read_locked(self, db: sqlite3.Connection) -> dict | None:
        try:
            dev = await self._dev(db)
            cols = C.STATUS_COLS + ([] if self.hid else ["hid"])
            data = await dev.request_status(cols, timeout=20)  # "status", nem vezérlés
            if not data:
                raise RuntimeError(C.tr("üres válasz", "empty response"))
            self.hid = data.pop("hid", None) or self.hid
            self.fails = 0
            self.last, self.last_ok_utc = data, utcnow()
            return data
        except Exception as e:  # noqa: BLE001
            self.fails += 1
            log.warning(C.tr("%s (felhő): olvasási hiba (%d.): %r", "%s (cloud): read error (%d): %r"), self.name, self.fails, e)
            if self.fails % 3 == 0:
                await self.session.reset()
            return None

    async def command(self, db: sqlite3.Connection, props: dict, source: str) -> dict:
        props = normalize_command(props)
        async with self.lock:
            ok, detail = False, None
            try:
                dev = await self._dev(db)
                reply = await dev.send_command(list(props), list(props.values()), strict_ack=True)
                if not reply or reply.get("r", 200) != 200:
                    raise RuntimeError(C.tr("nincs/hibás nyugta", "missing/invalid acknowledgement") + f": {reply}")
                ok, detail = True, json.dumps(reply, separators=(",", ":"))
            except Exception as e:  # noqa: BLE001
                detail = repr(e)
                log.warning(C.tr("%s (felhő): parancs hiba %s: %r", "%s (cloud): command error %s: %r"), self.name, props, e)
            finally:
                db.execute(
                    "INSERT INTO events (ts_utc, room, source, props_json, ok, detail) VALUES (?,?,?,?,?,?)",
                    (iso(utcnow()), self.name, source + ":felhő", json.dumps(props), int(ok), detail),
                )
                db.commit()
            log.info(C.tr("%s (felhő): parancs %s -> %s", "%s (cloud): command %s -> %s"), self.name, props, "OK" if ok else "FAIL")
            await asyncio.sleep(1.0)
            state = await self._read_locked(db)
        if not ok:
            raise RuntimeError(C.tr("a klíma nem nyugtázta a parancsot", "the AC did not acknowledge the command") + f" ({detail})")
        return state or {}


def store_reading(db: sqlite3.Connection, ts: str, room: str, d: dict | None) -> None:
    if d is None:
        db.execute("INSERT OR IGNORE INTO readings (ts_utc, room, ok) VALUES (?,?,0)", (ts, room))
        return
    raw = d.get("TemSen")
    row = {
        "ts_utc": ts, "room": room, "ok": 1, "pow": d.get("Pow"), "mode": d.get("Mod"),
        "settem": d.get("SetTem"), "temsen_raw": raw, "temsen_c": temsen_c(raw),
        "wdspd": d.get("WdSpd"), "health": d.get("Health"), "lig": d.get("Lig"), "swupdn": d.get("SwUpDn"),
        "swinglfrig": d.get("SwingLfRig"), "quiet": d.get("Quiet"), "tur": d.get("Tur"), "swhslp": d.get("SwhSlp"),
        "stht": d.get("StHt"), "svst": d.get("SvSt"), "blo": d.get("Blo"), "allerr": d.get("AllErr"),
        "defrost": d.get("Defrost"), "envtem_c": temsen_c(d.get("EnvTem")), "cpstem": d.get("CpsTem"),
        "out_sensor_c": temsen_c(d.get("TemsSenOut")),
        "raw_json": json.dumps(d, separators=(",", ":")),
    }
    db.execute(
        f"INSERT OR REPLACE INTO readings ({','.join(row)}) VALUES ({','.join('?' * len(row))})",
        tuple(row.values()),
    )


# ---------------------------------------------------------------- Open-Meteo


def fetch_weather_sync() -> list[tuple]:
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={C.LAT}&longitude={C.LON}"
        "&minutely_15=temperature_2m,relative_humidity_2m,wind_speed_10m,shortwave_radiation"
        "&past_minutely_15=96&forecast_minutely_15=2&timezone=UTC"  # +2: az aktuális sáv is legyen
    )
    req = urllib.request.Request(url, headers={"User-Agent": "gree-ac-logger/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        j = json.load(r)["minutely_15"]
    now = iso(utcnow())
    return [
        (t + ":00", j["temperature_2m"][i], j["relative_humidity_2m"][i],
         j["wind_speed_10m"][i], j["shortwave_radiation"][i], now)
        for i, t in enumerate(j["time"])
        if j["temperature_2m"][i] is not None
    ]


# ---------------------------------------------------------------- gyűjtő


class Collector:
    def __init__(self) -> None:
        self.db = open_db()
        self.backend = C.BACKEND
        if self.backend == "cloud":
            self.cloud = CloudSession()
            self.rooms = {n: CloudRoom(n, v["ip"], v["mac"], self.cloud) for n, v in C.DEVICES.items()}
        else:
            self.cloud = None
            self.rooms = {n: Room(n, v["ip"], v["mac"]) for n, v in C.DEVICES.items()}
        log.info(C.tr("háttér: %s", "backend: %s"), self.backend)
        self._last_weather = 0.0
        self.last_poll_utc: datetime | None = None

    async def update_weather(self) -> None:
        if not C.HAS_LOCATION:
            if not getattr(self, "_warned_loc", False):
                self._warned_loc = True
                log.warning(C.tr("nincs megadva hely (settings.json \"location\") – nincs időjárás és fűtési fogyasztásbecslés",
                                 "no location set (settings.json \"location\") – no weather and no heating energy estimate"))
            return
        try:
            rows = await asyncio.to_thread(fetch_weather_sync)
            self.db.executemany("INSERT OR REPLACE INTO weather VALUES (?,?,?,?,?,?)", rows)
            self.db.commit()
            log.info(C.tr("időjárás: %d sor frissítve (utolsó %s: %s °C)", "weather: %d rows updated (last %s: %s °C)"), len(rows), rows[-1][0], rows[-1][1])
        except Exception as e:  # noqa: BLE001
            log.warning(C.tr("Open-Meteo hiba: %r", "Open-Meteo error: %r"), e)

    async def poll_once(self) -> None:
        loop = asyncio.get_running_loop()
        if self._last_weather == 0.0 or loop.time() - self._last_weather >= C.WEATHER_EVERY_SECONDS:
            await self.update_weather()
            self._last_weather = loop.time()
        ts = iso(utcnow().replace(second=0, microsecond=0))  # percre kerekítve -> könnyű join
        for r in self.rooms.values():
            store_reading(self.db, ts, r.name, await r.read(self.db))
        self.db.commit()
        self.last_poll_utc = utcnow()

    async def run_forever(self) -> None:
        while True:
            try:
                await self.poll_once()
            except Exception:  # noqa: BLE001
                log.exception(C.tr("poll hiba", "poll error"))
            now = utcnow()  # a következő POLL_SECONDS-os határig alszunk (pl. :00 és :30)
            secs = now.second + now.microsecond / 1e6
            await asyncio.sleep(max(1.0, C.POLL_SECONDS - (secs % C.POLL_SECONDS)))

    def close(self) -> None:
        for r in self.rooms.values():
            r.drop()
        self.db.close()

    async def aclose(self) -> None:
        if self.cloud is not None:
            await self.cloud.reset()
        self.close()


def setup_logging(verbose: bool = False, filename: str = "gree_logger.log") -> None:
    C.LOG_DIR.mkdir(exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
    fh = RotatingFileHandler(C.LOG_DIR / filename, maxBytes=2_000_000, backupCount=5, encoding="utf-8")
    fh.setFormatter(fmt)
    root = logging.getLogger()
    root.setLevel(logging.DEBUG if verbose else logging.INFO)
    root.addHandler(fh)
    if sys.stdout is not None:  # pythonw.exe alatt nincs konzol
        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(fmt)
        root.addHandler(sh)
    logging.getLogger("greeclimate").setLevel(logging.WARNING)


async def _main(once: bool) -> None:
    c = Collector()
    try:
        if once:
            await c.poll_once()
        else:
            await c.run_forever()
    finally:
        await c.aclose()


if __name__ == "__main__":
    if sys.platform == "win32" and sys.stdout is not None:
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args()
    setup_logging(a.verbose)
    try:
        # a felhős (aiomqtt) rész Windows alatt SelectorEventLoop-ot igényel
        C.run_async(_main(a.once))
    except KeyboardInterrupt:
        pass
