"""Gree+ cloud probe – READ ONLY (login, device list, status query; NO commands).
Gree+ felhő próba – CSAK OLVASÁS (belépés, eszközlista, státusz-lekérdezés; parancs NINCS).

Prerequisite / Előfeltétel:
    .venv\\Scripts\\python.exe -m pip install aiohttp aiomqtt
    .venv\\Scripts\\python.exe -m pip install --no-deps greeclimate-davo22   (unofficial, GPL-3.0)
Credentials come from .env (they are not stored in the script and never printed):
    GREE_USER=...        GREE_PASS=...        GREE_REGION=Europe

    .venv\\Scripts\\python.exe tools/cloud_probe.py
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config as C  # noqa: E402

COLS = C.STATUS_COLS + ["Defrost", "OutEnvTem", "CompressorFqy", "CompressorTem", "InEvaTem", "hid", "ver"]


def load_env() -> dict:
    env = {}
    p = Path(__file__).resolve().parent.parent / ".env"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    env.update({k: v for k, v in os.environ.items() if k.startswith("GREE_")})
    return env


SERVERS = ["Australia", "China Mainland", "East South Asia", "Europe", "India", "Middle East",
           "North American", "Russia", "South American"]
EU_COUNTRIES = {"hungary", "magyarország", "magyarorszag", "austria", "germany", "slovakia", "romania",
                "croatia", "slovenia", "serbia", "poland", "czechia", "czech republic", "italy"}


def region_server(value: str) -> str:
    """A Gree+ appban látható ország -> felhőszerver neve (pl. Hungary -> Europe)."""
    v = (value or "").strip()
    if v in SERVERS:
        return v
    if v.lower() in EU_COUNTRIES:
        return "Europe"
    raise SystemExit(C.tr("Ismeretlen régió", "Unknown region") + f": {v!r}. " + C.tr("Lehetséges", "Possible") + f": {SERVERS}")


async def main() -> int:
    env = load_env()
    if not env.get("GREE_USER") or not env.get("GREE_PASS"):
        print(C.tr("Hiányzik a GREE_USER / GREE_PASS (.env).", "GREE_USER / GREE_PASS missing (.env)."))
        return 2
    C.quiet_cloud_logs()
    from greeclimate_davo22.cloud_device import CloudDevice
    from greeclimate_davo22.cloud_discovery import CloudDiscovery
    from greeclimate_davo22.cloud_gateway import GreeCloudGateway
    from greeclimate_davo22.deviceinfo import DeviceInfo

    disc = CloudDiscovery(username=env["GREE_USER"], password=env["GREE_PASS"], server=region_server(env.get("GREE_REGION", "Europe")))
    try:
        await disc.authenticate()
        print(C.tr("Belépés: OK", "Login: OK"))
        infos = await disc.scan()
        print(C.tr("Felhőben látható eszközök", "Devices visible in the cloud") + f": {len(infos)}")
        ours = {v["mac"]: room for room, v in C.DEVICES.items()}
        gateway = GreeCloudGateway(disc.api)   # régi (3.2 alatti) modulok TLS-átjárója
        for info in infos:
            room = ours.get(info.mac.replace(":", "").lower(), "?")
            print(f"- {room:8s} mac={info.mac} name={info.name!r} ver={info.version} mid={info.mid} online={info.online}")
            if room == "?" or not info.online:
                continue
            dev = CloudDevice(
                disc.mqtt_client,
                DeviceInfo(ip="cloud", port=0, mac=info.mac, name=info.name, model=info.model, version=info.version),
                device_key=info.key, gateway=gateway, parent_mac=info.parent_mac or None,
            )
            try:
                await dev.bind()   # MQTT-feliratkozás + első "status"; ha nincs válasz, a másik útvonalat próbálja
                transport = "MQTT" if dev.uses_mqtt else C.tr("régi TLS-átjáró", "legacy TLS gateway")
                st = await dev.request_status(COLS, timeout=20)   # "status" – nem vezérlés
                print("    " + C.tr("útvonal", "route") + f": {transport}")
                print("    " + C.tr("státusz", "status") + f": {json.dumps(st, ensure_ascii=False)}")
                missing = [c for c in COLS if c not in st]
                print("    " + C.tr("nem jött", "not returned") + f": {missing}")
            except Exception as e:  # noqa: BLE001
                print("    " + C.tr("útvonal", "route") + f": {'MQTT' if dev.uses_mqtt else C.tr('régi TLS-átjáró', 'legacy TLS gateway')}; " + C.tr("lekérdezési hiba", "query error") + f": {e!r}")
            finally:
                await dev.close()
    finally:
        await disc.close()
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
    # az aiomqtt Windows alatt SelectorEventLoop-ot igényel (a Proactorban nincs add_reader)
    sys.exit(C.run_async(main()))
