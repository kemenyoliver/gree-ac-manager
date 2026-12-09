# AC Control – your own web app for Gree air conditioners

**English** · [Magyar](README.hu.md)

A self-hosted, installable web app (PWA) to control and log **Gree-platform split air conditioners**
(Gree, Syen, Azuri and other units with a Gree Wi-Fi module) and to estimate their energy use.
It can talk to the units in two ways:

- **`local`** – directly on your home network (UDP 7000, the "local" protocol of the Gree+ app). No cloud
  needed, but the server has to run at home, on the same network as the ACs.
- **`cloud`** – through the Gree+ cloud (unofficial protocol, via the
  [greeclimate-davo22](https://github.com/davo22/greeclimate) library). Runs anywhere (e.g. on a VPS); only
  needs internet access.

The user interface is available in **English and Hungarian**.

<p align="center">
  <img src="docs/screenshots/overview-desktop-dark.png" alt="Overview on desktop, dark mode" width="820">
</p>
<p align="center">
  <img src="docs/screenshots/overview-phone-light.png" alt="Overview on a phone, light mode" width="260">
  &nbsp;
  <img src="docs/screenshots/schedule-phone-dark.png" alt="Heating schedule on a phone, dark mode" width="260">
</p>
<p align="center">
  <img src="docs/screenshots/statistics-desktop-light.png" alt="Statistics: daily consumption and meter calibration" width="820">
</p>
<p align="center"><sub>Overview (desktop, dark) · Overview and schedule (phone) · Statistics (desktop, light)</sub></p>

## Features

- All the main functions: power, mode, temperature, fan, turbo / quiet / sleep, health, light, X-fan, 8 °C
  frost protection, louvres, beep.
- **Weekly schedule** (workday / weekend; Hungarian public holidays can count as weekends – switchable).
- **"I'm home / I'm away today"** switch on the Overview: when away, today's schedule is skipped and the switch
  resets itself at midnight.
- **Energy estimate** (the units do not report consumption): based on the datasheet, the thermostat state and
  the outdoor temperature (Open-Meteo); it can be **calibrated** with electricity meter readings (Statistics tab).
- Daily charts, rolling 24-hour / 30-day totals, weather in the header, dark mode.
- **English and Hungarian UI** (System tab → Language; by default the browser language or the `language`
  key in `settings.json`).

## Installation

Python 3.11+ is required.

```powershell
git clone https://github.com/kemenyoliver/gree-ac-manager.git
cd gree-ac-manager
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
# cloud mode only (without dependencies – netifaces would need a C compiler and is not needed):
.venv\Scripts\python.exe -m pip install --no-deps greeclimate-davo22==2.7.6
```

(On Linux / macOS use `.venv/bin/python`.)

### 1. Discover your ACs

```powershell
# on the local network (run it on the same network as the ACs):
.venv\Scripts\python.exe tools/discover.py --local --bcast 192.168.1.255
# or from your Gree+ account (fill in .env first, see below):
.venv\Scripts\python.exe tools/discover.py --cloud
```

The output ends with a `devices` list you can paste into `settings.json`. Discovery only reads; it never
sends a control command.

### 2. `settings.json`

Copy `settings.example.json` to `settings.json` and fill it in:

| key | meaning |
|---|---|
| `language` | `hu`, `en` or `auto` (default UI language; `auto` follows the browser). With `auto` the server logs are in English. Anyone can switch the language on the System tab. |
| `devices[]` | `id` (lowercase internal id), `name` (display name), `mac`, `ip` (for local mode), `ua_w_per_k` (heat-loss factor of the room for the estimate: ≈ floor area m² × ceiling height m × 1.6) |
| `backend` | `local` or `cloud` (overridden by `GREE_BACKEND` in `.env`) |
| `cloud_region` | region / country of the Gree+ account (e.g. `Europe`, `Hungary`) |
| `broadcast` | broadcast address of the local network (used in local mode to find a unit again after an IP change) |
| `location` | **required:** latitude / longitude of your home for the weather (Open-Meteo), e.g. `{"lat": 47.5, "lon": 19.04}`. There is no default; without it there is no weather data and no heating energy estimate. |
| `timezone` | time zone of the schedule and the daily totals |
| `price_per_kwh`, `currency` | electricity price for the cost estimate |
| `home_name` | name shown in the header (empty: in cloud mode the Gree+ "home" name) |
| `estimate` | (advanced) parameters of the consumption model, if your unit's datasheet differs – see `config.py` |

### 3. `.env` (cloud mode only)

Copy `.env.example` to `.env`: `GREE_USER`, `GREE_PASS`, `GREE_REGION`. A separate, invited Gree+ member
account is recommended (Gree+ app → Home → Invite members), so your phone login does not get logged out.
`.env` and `settings.json` are never committed to git.

### 4. Start

```powershell
.venv\Scripts\python.exe server.py      # http://127.0.0.1:8765
```

- Windows: a Task Scheduler task that runs the command above at logon / startup (working directory: the
  project folder).
- Linux: a simple systemd unit is enough (`ExecStart=/opt/gree-ac/.venv/bin/python /opt/gree-ac/server.py`,
  `WorkingDirectory=/opt/gree-ac`, `Restart=always`).

To try it safely: `GREE_READONLY=1` – the schedule does not run and control is disabled.

## Security

**The web app has no login.** That is why the server only listens on `127.0.0.1`; for remote access put a
private network in front of it, e.g. [Tailscale](https://tailscale.com):
`tailscale serve --bg --https=8443 http://127.0.0.1:8765`. **Do not expose it to the public internet**
through a reverse proxy without authentication.

## Notes

- Consumption is an **estimate**. To make it more accurate, enter electricity meter readings on the
  Statistics tab (one by one or in bulk); the app fits a scaling factor from them.
- The cloud mode is unofficial; Gree may change it at any time.
- Regenerating the icons (`tools/make_icons.py`) needs Pillow: `pip install pillow`.

## License

**GPL-3.0-or-later** – see [LICENSE](LICENSE). The project builds on the GPL-3.0 licensed `greeclimate` and
`greeclimate-davo22` libraries, so it uses the same license. The other dependencies, the origin of the icons
(Feather / Lucide) and the weather data ([Open-Meteo](https://open-meteo.com), CC BY 4.0) are listed in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

"Gree" and "Gree+" are trademarks of Gree Electric Appliances, Inc. This project is **unofficial**; it is not
affiliated with, endorsed or supported by Gree. Use at your own risk.
