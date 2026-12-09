# AC Control – Gree klímák saját webappból

[English](README.md) · **Magyar**

Saját, telefonra telepíthető webapp (PWA) **Gree-platformú split klímák** (Gree, Syen, Azuri és más Gree-modulos
gépek) vezérlésére, naplózására és a fogyasztás becslésére. Két módon tud kommunikálni a klímákkal:

- **`local`** – közvetlenül a helyi hálózaton (UDP 7000, a Gree+ app „helyi” protokollja). Felhő nem kell, de a
  szervernek otthon, a klímákkal egy hálózaton kell futnia.
- **`cloud`** – a Gree+ felhőn át (nem hivatalos protokoll, a [greeclimate-davo22](https://github.com/davo22/greeclimate)
  könyvtárral). Bárhol futhat (pl. VPS-en), csak internet kell.

<p align="center">
  <img src="docs/screenshots/overview-desktop-dark.png" alt="Áttekintés asztali gépen, sötét mód" width="820">
</p>
<p align="center">
  <img src="docs/screenshots/overview-phone-light.png" alt="Áttekintés telefonon, világos mód" width="260">
  &nbsp;
  <img src="docs/screenshots/schedule-phone-dark.png" alt="Fűtési menetrend telefonon, sötét mód" width="260">
</p>
<p align="center">
  <img src="docs/screenshots/statistics-desktop-light.png" alt="Statisztika: napi fogyasztás és villanyóra-kalibrálás" width="820">
</p>
<p align="center"><sub>Áttekintés (asztali, sötét) · Áttekintés és menetrend (telefon) · Statisztika (asztali, világos) – a képeken angol felület látszik, de magyarul is elérhető</sub></p>

## Funkciók

- Minden fő funkció: be/ki, üzemmód, hőfok, ventilátor, turbo/csendes/alvás, health, fény, X-fan, 8 °C-os
  fagyvédelem, lamellák, hangjelzés.
- **Heti menetrend** (munkanap / hétvége, a magyar munkaszüneti napok hétvégének számítanak – kapcsolható).
- **„Ma otthon vagyok / nem vagyok otthon”** kapcsoló az Áttekintésen: „nem vagyok otthon” esetén a mai menetrend
  kimarad, éjfélkor magától visszaáll.
- **Fogyasztásbecslés** (a klímák nem küldenek fogyasztási adatot): adatlap + termosztát-állapot + kinti
  hőmérséklet (Open-Meteo) alapján; villanyóra-leolvasásokkal **kalibrálható** (Statisztika lap).
- Napi grafikonok, 24 órás / 30 napos összesítő, időjárás a fejlécben, sötét mód.
- **Magyar és angol felület** (Rendszer lap → Nyelv; alapból a böngésző nyelve vagy a `settings.json` `language` kulcsa).

## Telepítés

Python 3.11+ kell.

```powershell
git clone https://github.com/kemenyoliver/gree-ac-manager.git
cd gree-ac-manager
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
# csak felhős módhoz (függőségek nélkül – a netifaces C-fordítót igényelne, és nem kell):
.venv\Scripts\python.exe -m pip install --no-deps greeclimate-davo22==2.7.6
```

(Linuxon/macOS-en `.venv/bin/python`.)

### 1. Klímák felderítése

```powershell
# helyi hálózaton (a klímákkal egy hálózaton futtatva):
.venv\Scripts\python.exe tools/discover.py --local --bcast 192.168.1.255
# vagy a Gree+ fiókból (előbb a .env kitöltése, lásd lent):
.venv\Scripts\python.exe tools/discover.py --cloud
```

A kimenet végén egy bemásolható `devices` lista van. A felderítés csak olvas, vezérlő parancsot nem küld.

### 2. `settings.json`

Másold a `settings.example.json`-t `settings.json` néven, és töltsd ki:

| kulcs | jelentés |
|---|---|
| `language` | `hu`, `en` vagy `auto` (a webapp alapnyelve; `auto`: a böngészőé). A szerver naplói `auto` esetén angolok. A webappban a Rendszer lapon bárki átválthatja. |
| `devices[]` | `id` (kisbetű, belső azonosító), `name` (megjelenített név), `mac`, `ip` (helyi módhoz), `ua_w_per_k` (a helyiség hőveszteség-tényezője a becsléshez: ≈ alapterület m² × belmagasság m × 1,6) |
| `backend` | `local` vagy `cloud` (a `.env` `GREE_BACKEND` változója felülírja) |
| `cloud_region` | a Gree+ fiók régiója / országa (pl. `Europe`, `Hungary`) |
| `broadcast` | a helyi hálózat broadcast címe (helyi módban az IP-váltás utáni újrakereséshez) |
| `location` | **kötelező:** az otthonod szélessége / hosszúsága az időjáráshoz (Open-Meteo), pl. `{"lat": 47.5, "lon": 19.04}`. Nincs alapértelmezett érték; nélküle nincs időjárás és fűtési fogyasztásbecslés. |
| `timezone` | a menetrend és a napi összesítők időzónája |
| `price_per_kwh`, `currency` | áramár a költségbecsléshez |
| `home_name` | a fejlécben megjelenő név (üresen: felhős módban a Gree+ „home” neve) |
| `estimate` | (haladó) a fogyasztási modell paraméterei, ha más a klíma adatlapja – lásd `config.py` |

### 3. `.env` (csak felhős módhoz)

Másold a `.env.example`-t `.env` néven: `GREE_USER`, `GREE_PASS`, `GREE_REGION`. Javasolt egy külön, meghívott
Gree+ tagfiók (Gree+ app → Otthon → Tagok meghívása), így a telefonos belépésed nem jelentkezik ki.
A `.env` és a `settings.json` nem kerül a gitbe.

### 4. Indítás

```powershell
.venv\Scripts\python.exe server.py      # http://127.0.0.1:8765
```

- Windows: a Feladatütemezőben egy bejelentkezéskor / rendszerindításkor induló feladat, ami a fenti parancsot
  futtatja (munkakönyvtár: a projekt mappája).
- Linux: egy egyszerű systemd unit elég (`ExecStart=/opt/gree-ac/.venv/bin/python /opt/gree-ac/server.py`,
  `WorkingDirectory=/opt/gree-ac`, `Restart=always`).

Kipróbáláshoz: `GREE_READONLY=1` – ilyenkor a menetrend nem fut, és a vezérlés le van tiltva.

## Biztonság

**A webappban nincs beléptetés.** A szerver ezért csak a `127.0.0.1`-en figyel; távoli eléréshez egy privát
hálózat kell elé, pl. [Tailscale](https://tailscale.com): `tailscale serve --bg --https=8443 http://127.0.0.1:8765`.
**Ne tedd ki nyilvános
internetre** reverse proxyval, hitelesítés nélkül.

## Megjegyzések

- A fogyasztás **becslés**. Pontosításhoz a Statisztika lapon villanyóra-leolvasásokat lehet felvinni
  (egyenként vagy tömegesen), ebből a program skálázó szorzót illeszt.
- A felhős mód nem hivatalos, a Gree bármikor megváltoztathatja.
- Az ikonok újragenerálásához (`tools/make_icons.py`) Pillow kell: `pip install pillow`.

## Licenc

**GPL-3.0-or-later** – lásd [LICENSE](LICENSE). A program a GPL-3.0 licencű `greeclimate` és
`greeclimate-davo22` könyvtárakra épül, ezért ugyanezt a licencet használja. A többi függőség, az ikonok
eredete (Feather / Lucide) és az időjárásadat ([Open-Meteo](https://open-meteo.com), CC BY 4.0) licence:
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

A „Gree” és „Gree+” a Gree Electric Appliances, Inc. védjegye. Ez a projekt **nem hivatalos**, a Gree-hez
semmilyen módon nem kapcsolódik, és nem is támogatja. Használat saját felelősségre.
