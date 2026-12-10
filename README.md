4# Battery Server

Lightweight Python HTTP server that exposes this computer's battery percentage as plain text on port ```8888``` which can be changed. Built for polling from Stormworks: Build and Rescue Lua scripts to drive in-game vehicle displays.

## Features

- **Battery endpoint:** `GET /battery_raw` returns the battery percentage as plain text (e.g. `85.0`).
- **Human-readable endpoint:** `GET /` returns `Battery: 85.0%`.
- **No-battery fallback:** returns `0.0` with HTTP 200 when no battery or charge info is available, instead of an error.
- **Active NIC detection:** only network interfaces that are up and have a real IPv4 address are considered. Loopback and `169.254.x.x` addresses are ignored.
- **Default NIC selection:** Ethernet is preferred over Wi-Fi, then higher link speed, then higher MAC address.
- **Manual NIC selection:** choose a NIC from the menu (option 3, shown when 2 or more NICs are active) or with `--nic`/`-n`.
- **NIC details (Windows):** adapter name, description and link speed from PowerShell `Get-NetAdapter`.
- **Wi-Fi details (Windows, verbose):** radio type, band, channel and rate from `netsh wlan show interfaces`, parsed independently of the Windows language.
- **Duplex mode (verbose):** shown per NIC where the OS reports it.
- **Configurable port:** `--port`/`-p` (default `8888`), or change it in the menu (option 2). Values outside 1–65535 are rejected.
- **Port-in-use check:** the server verifies the port is free before reporting a successful start.
- **Listens on all interfaces:** binds to `0.0.0.0`, so both `127.0.0.1` (for Stormworks on the same PC) and the NIC's IP (for other devices) work.
- **Interactive menu:** start the server, set the port, select a NIC, or exit. The exit option number adjusts automatically depending on whether the NIC option is shown.
- **Verbose mode:** `--verbose`/`-v` prints the detected NICs and the active IP and port.

## Requirements

- Python 3.8+
- `flask`
- `psutil`

Install:

```
pip install flask psutil
```

## Usage

```sh
python3 .\battery_server.py
python3 .\battery_server.py -p 9000
python3 .\battery_server.py -n "Wi-Fi" -v
python3 .\battery_server.py -v
```

Then choose `1` in the menu to start the server.

Test it in a browser or with curl:

```bash
curl http://127.0.0.1:8888/battery_raw
```

## Stormworks usage

If Stormworks runs on the same computer as this server, use `127.0.0.1` and the port you chose.

## Notes

- This is a development-server setup (Flask's built-in server). It's intended for a private home network, not public deployment.
- Because the server listens on all interfaces, other devices on the same network can read the battery level. Use `host="127.0.0.1"` on untrusted networks.
- The Windows-specific features (`Get-NetAdapter`, `netsh`) are skipped on other operating systems.

MIT License Copyright (c) 2026 ponysairlines
