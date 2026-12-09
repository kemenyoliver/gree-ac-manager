"""Gree klímák felderítése és státusz-lekérdezése -- CSAK OLVASÁS.

Küldött csomagtípusok: "scan" (broadcast), "bind" (kulcscsere), "status" (lekérdezés).
Vezérlő ("cmd") csomagot a script SOHA nem küld: nincs benne set_property /
push_state_update hívás.

Használat:
    .venv\\Scripts\\python.exe tools/gree_probe.py                 # auto broadcast a LAN-ra
    .venv\\Scripts\\python.exe tools/gree_probe.py --bcast 192.168.0.255
    .venv\\Scripts\\python.exe tools/gree_probe.py --ip 192.168.0.50 --ip 192.168.0.51   # unicast scan
    .venv\\Scripts\\python.exe tools/gree_probe.py --no-experimental
"""

from __future__ import annotations

import argparse
import asyncio
import ipaddress
import json
import logging
import sys
from datetime import datetime
from pathlib import Path

import ifaddr
from greeclimate.device import Device
from greeclimate.discovery import Discovery
from greeclimate.network import Response

OUT_DIR = Path(__file__).with_name("out")

# 1) A greeclimate Props enumban definiált mezők
LIB_COLS = [
    "Pow", "Mod", "SetTem", "TemSen", "TemUn", "TemRec", "WdSpd", "Air", "Blo",
    "Health", "SwhSlp", "SlpMod", "Lig", "SwingLfRig", "SwUpDn", "Quiet", "Tur",
    "StHt", "SvSt", "HeatCoolType",
]
# 2) gree-remote / közösségi dokumentáció szerinti további mezők
DOC_COLS = ["OutEnvTem", "hid", "AllErr", "Dfltr", "time", "rssi", "ver", "MidType"]

# 3) KÍSÉRLETI: nem dokumentált a split klímákra. Részben más Gree eszközcsaládok
#    (okos konnektor 80801, IR-vezérlő 80221/80222, PV-vezérlő) mezőnevei, részben találgatás.
EXPERIMENTAL_COLS = {
    "teljesitmeny_energia (mas Gree eszkozokbol)": [
        "RealTimePower", "RealTimeVoltage", "RealTimeEleCurrent", "EnergyOfTime",
        "IntradayElect", "IntradayElectPow", "Savpow", "TotalEle", "ElcEn", "Electnumzero",
    ],
    "teljesitmeny_energia (talalgatas)": [
        "Power", "Elec", "EleCon", "PowCon", "Wat", "Watt", "Kwh", "Energy", "CurPow", "Emeter",
    ],
    "kompresszor_kulteri (talalgatas)": [
        "CompFre", "CmpFre", "CompFreq", "Frequency", "OutTem", "OutPipTem", "InPipTem",
        "DfrSt", "Dfrost", "OutFan",
    ],
    "egyeb (mas Gree eszkozokbol / talalgatas)": [
        "InTem", "HumSen", "DwatSen", "JFerr", "ErrorCode1", "AntiDirectBlow", "LigSen",
        "SwhSw", "Intellblo1", "AppTimer",
    ],
}

REQUEST_TIMEOUT = 6.0


def setup_raw_logging(path: Path) -> None:
    """A greeclimate DEBUG szinten naplózza a visszafejtett nyers csomagokat -> fájlba."""
    h = logging.FileHandler(path, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(name)s %(levelname)s %(message)s"))
    lg = logging.getLogger("greeclimate")
    lg.setLevel(logging.DEBUG)
    lg.addHandler(h)


def lan_broadcasts() -> list[ipaddress.IPv4Address]:
    """Csak valódi LAN interfészek (WSL / Hyper-V / Tailscale / loopback kihagyva)."""
    skip = ("wsl", "vethernet", "hyper-v", "tailscale", "loopback", "vmware", "virtualbox")
    out = []
    for ad in ifaddr.get_adapters():
        name = (ad.nice_name or "").lower()
        if any(s in name for s in skip):
            continue
        for ip in ad.ips:
            if not isinstance(ip.ip, str):
                continue
            iface = ipaddress.IPv4Interface(f"{ip.ip}/{ip.network_prefix}")
            if iface.ip.is_private and not iface.ip.is_loopback and not iface.ip.is_link_local:
                if iface.network.prefixlen < 32:
                    out.append(iface.network.broadcast_address)
    return sorted(set(out))


class StatusReader:
    """Egy státusz-kérés -> egy DATA válasz, sorban."""

    def __init__(self, dev: Device):
        self.dev = dev
        self.queue: asyncio.Queue[dict] = asyncio.Queue()
        dev.add_handler(Response.DATA, lambda data: self.queue.put_nowait(dict(data)))

    async def read(self, cols: list[str]) -> dict | None:
        while not self.queue.empty():
            self.queue.get_nowait()
        await self.dev.update_state(columns=cols)  # "status" csomag, nem vezérlés
        try:
            return await asyncio.wait_for(self.queue.get(), REQUEST_TIMEOUT)
        except asyncio.TimeoutError:
            return None


def decode_temsen(raw):
    if not isinstance(raw, int):
        return None
    return {"nyers": raw, "ha_+40_offset": raw - 40, "offset_nelkul": raw}


async def probe_device(info, experimental: bool) -> dict:
    rep: dict = {
        "ip": info.ip, "port": info.port, "mac": info.mac, "name": info.name,
        "brand": info.brand, "model": info.model, "scan_ver": info.version, "mid": info.mid,
    }
    dev = Device(info, timeout=10, bind_timeout=6)
    try:
        await dev.bind()
    except Exception as e:  # noqa: BLE001
        rep["bind_error"] = repr(e)
        dev.close()
        return rep
    cipher = type(dev.device_cipher).__name__
    rep["cipher"] = {"CipherV1": "V1 (AES-128-ECB, regi)", "CipherV2": "V2 (AES-128-GCM, ujabb)"}.get(
        cipher, cipher
    )
    # a bind után a lib magától kér egy alap-státuszt; megvárjuk, hogy ne keveredjen
    try:
        await asyncio.wait_for(dev._valid_state.wait(), REQUEST_TIMEOUT)
    except asyncio.TimeoutError:
        pass
    await asyncio.sleep(0.5)

    reader = StatusReader(dev)
    rep["lib_cols"] = await reader.read(LIB_COLS)
    rep["doc_cols"] = await reader.read(DOC_COLS)
    rep["hid"] = (rep["doc_cols"] or {}).get("hid") or dev.hid
    rep["TemSen"] = decode_temsen((rep["lib_cols"] or {}).get("TemSen"))

    if experimental:
        exp = {}
        for group, cols in EXPERIMENTAL_COLS.items():
            res = await reader.read(cols)
            exp[group] = {
                "valasz": res,
                "nem_visszakuldott": None if res is None else [c for c in cols if c not in res],
                "nem_nulla": None if res is None else {k: v for k, v in res.items() if v not in (0, "", None)},
            }
            await asyncio.sleep(0.3)
        rep["KISERLETI"] = exp
    dev.close()
    return rep


def print_report(rep: dict) -> None:
    print("=" * 72)
    print(f"{rep.get('name')}  @ {rep['ip']}:{rep['port']}")
    print(f"  MAC: {rep['mac']}   brand/model: {rep.get('brand')}/{rep.get('model')}   mid: {rep.get('mid')}")
    print(f"  scan ver: {rep.get('scan_ver')}")
    if "bind_error" in rep:
        print(f"  BIND HIBA: {rep['bind_error']}")
        return
    print(f"  titkositas: {rep['cipher']}")
    print(f"  hid (firmware): {rep.get('hid')}")
    print(f"  TemSen: {rep.get('TemSen')}")
    for key in ("lib_cols", "doc_cols"):
        print(f"  [{key}] nyers: {json.dumps(rep.get(key), ensure_ascii=False)}")
    for group, r in (rep.get("KISERLETI") or {}).items():
        print(f"  [KISERLETI: {group}]")
        print(f"     nyers valasz : {json.dumps(r['valasz'], ensure_ascii=False)}")
        print(f"     nem jott     : {r['nem_visszakuldott']}")
        print(f"     NEM NULLA    : {r['nem_nulla']}")


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bcast", action="append", help="broadcast cím (többször is)")
    ap.add_argument("--ip", action="append", help="unicast scan célcím (ha a broadcast nem megy)")
    ap.add_argument("--wait", type=int, default=6)
    ap.add_argument("--no-experimental", action="store_true")
    a = ap.parse_args()

    OUT_DIR.mkdir(exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    raw_log = OUT_DIR / f"probe_raw_{ts}.log"
    setup_raw_logging(raw_log)

    targets = [ipaddress.IPv4Address(x) for x in (a.ip or [])] + [
        ipaddress.IPv4Address(x) for x in (a.bcast or [])
    ]
    if not targets:
        targets = lan_broadcasts()
    print(f"Scan célcímek: {[str(t) for t in targets]}  (várakozás {a.wait} s)")

    disc = Discovery()
    infos = await disc.scan(wait_for=a.wait, target_addresses=targets)
    disc.close()
    print(f"Talált eszközök: {len(infos)}")
    if not infos:
        print("Nincs válasz. Lehetséges ok: Windows tűzfal (lásd README), más alhálózat, AP-izoláció.")
        return 2

    reports = []
    for info in infos:
        rep = await probe_device(info, experimental=not a.no_experimental)
        print_report(rep)
        reports.append(rep)

    out = OUT_DIR / f"probe_{ts}.json"
    out.write_text(json.dumps(reports, ensure_ascii=False, indent=2), encoding="utf-8")
    print("=" * 72)
    print(f"JSON riport : {out}")
    print(f"Nyers csomagnapló: {raw_log}")
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(asyncio.run(main()))
