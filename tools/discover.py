"""Discover Gree ACs to fill in settings.json – READ ONLY, never sends a control command.
Gree klímák felderítése a settings.json kitöltéséhez – CSAK OLVASÁS, vezérlő parancsot nem küld.

    .venv\\Scripts\\python.exe tools/discover.py --local                  # UDP broadcast on the LAN
    .venv\\Scripts\\python.exe tools/discover.py --local --bcast 192.168.1.255
    .venv\\Scripts\\python.exe tools/discover.py --cloud                  # Gree+ account (GREE_USER / GREE_PASS in .env)

The output ends with a "devices" list to paste; adjust "id" and "ua_w_per_k"
(ua_w_per_k ≈ floor area m² × ceiling height m × 1.6).
"""

from __future__ import annotations

import argparse
import asyncio
import ipaddress
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config as C  # noqa: E402


def slug(name: str, used: set[str]) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")[:24] or "klima"
    base, i = s, 2
    while s in used:
        s, i = f"{base}_{i}", i + 1
    used.add(s)
    return s


async def scan_local(bcast: str, wait: float) -> list[dict]:
    from greeclimate.discovery import Discovery

    disc = Discovery()
    try:
        infos = await disc.scan(wait_for=wait, target_addresses=[ipaddress.IPv4Address(bcast)])
    finally:
        disc.close()
    return [{"name": i.name or i.mac, "mac": i.mac.replace(":", "").lower(), "ip": i.ip} for i in infos]


async def scan_cloud() -> list[dict]:
    env = C.ENV
    if not env.get("GREE_USER") or not env.get("GREE_PASS"):
        raise SystemExit(C.tr("Hiányzik a GREE_USER / GREE_PASS a .env-ből.", "GREE_USER / GREE_PASS missing from .env."))
    C.quiet_cloud_logs()
    try:
        from greeclimate_davo22.cloud_discovery import CloudDiscovery
    except ImportError:
        raise SystemExit(C.tr("A felhős módhoz kell", "Cloud mode needs") + ": python -m pip install --no-deps greeclimate-davo22==2.7.6")
    disc = CloudDiscovery(username=env["GREE_USER"], password=env["GREE_PASS"], server=C.cloud_region())
    try:
        await disc.authenticate()
        homes = await disc.api.get_homes()
        out = []
        for h in homes:
            for d in await disc.api.get_devices(h.id):
                out.append({"name": d.name or d.mac, "mac": d.mac.replace(":", "").lower(), "ip": "",
                            "home": h.name, "online": getattr(d, "online", None)})
        return out
    finally:
        await disc.close()


async def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--local", action="store_true", help=C.tr("UDP broadcast a helyi hálózaton", "UDP broadcast on the local network"))
    g.add_argument("--cloud", action="store_true", help=C.tr("a Gree+ fiók eszközlistája", "device list of the Gree+ account"))
    ap.add_argument("--bcast", default=C.BROADCAST, help=C.tr("broadcast cím", "broadcast address") + f" ({C.tr('alap', 'default')}: {C.BROADCAST})")
    ap.add_argument("--wait", type=float, default=5.0, help=C.tr("várakozás másodpercben (helyi mód)", "wait time in seconds (local mode)"))
    a = ap.parse_args()

    found = await (scan_cloud() if a.cloud else scan_local(a.bcast, a.wait))
    if not found:
        print(C.tr("Nem találtam klímát.", "No AC found.") + ("" if a.cloud else C.tr(" Próbáld a hálózatod broadcast címével: --bcast 192.168.x.255",
                                                                               " Try your network's broadcast address: --bcast 192.168.x.255")))
        return 1
    print(C.tr("Talált klímák", "ACs found") + f": {len(found)}")
    for d in found:
        extra = f"  home={d['home']!r} online={d['online']}" if a.cloud else f"  ip={d['ip']}"
        print(f"- {d['name']!r}  mac={d['mac']}{extra}")
    used: set[str] = set()
    devices = []
    for n, d in enumerate(found, 1):
        name = d["name"]
        if re.fullmatch(r"[0-9a-fA-F]{6,12}", name or ""):   # helyben a modul neve gyakran csak a MAC (vége) / locally the name is often just the MAC
            name = C.tr(f"Klíma {n}", f"AC {n}")
        devices.append({"id": slug(name, used), "name": name, "mac": d["mac"], "ip": d["ip"], "ua_w_per_k": 100})
    print("\n" + C.tr('A settings.json "devices" listájába:', 'For the "devices" list in settings.json:'))
    print(json.dumps(devices, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(C.run_async(main()))
