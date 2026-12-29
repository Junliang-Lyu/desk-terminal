# Handoff notes (for the next developer or AI)

[中文](HANDOFF.md) | English

Last updated: 2026-12-29. Read this before the code.

## What this is
A personal, non-commercial "desk game terminal / desk pet": shows the status of Arknights (CN server, Endfield later),
triggers MAA to run dailies remotely, shows basic PC status, and has the character Closure react. Still experimental.

## Owner's requirements
- Good enough to want to use every day. Include what belongs, nothing that doesn't. No generic AI-looking design.
- Communicate in Chinese, short and direct.
- Keep documentation in both Chinese and English.
- Never touch the local game directory (account safety).
- No autostart on boot.
- Never send passwords or tokens through chat; never read or print `skland_token.json`.

## History
1. An old Huawei phone showing a web page. The Closure secondary page (`static/closure/`) turned out well and was approved.
2. Added read-only Skland queries (sanity, dailies) and MAA remote control (start, stop, skip, add/remove tasks).
3. Tried still art, generated images and looping video for the main screen (`static/room/`). Results were poor: **abandoned, do not revisit**.
4. The owner had wanted real hardware all along and ordered a Waveshare ESP32-S3 knob display on 2026-12-29, expected Jan 7–18.
5. Modelled a stand styled as a Rhodes Island terminal (`hardware/`).
6. Built the PC status API, the speech rules and a 360×360 round screen simulator (see "Structure").

## Hardware
ESP32-S3-Knob-Touch-LCD-1.8B-EN (black, no battery)
- 1.8" 360×360 round touch screen (ST77916 / CST816), rotary ring (no push; not a standard quadrature encoder)
- ESP32-S3R8 plus a second ESP32, 16MB flash, 8MB PSRAM
- Microphone, 3.5mm audio jack (no speaker), vibration motor, TF slot, 2.4GHz Wi-Fi
- About 66mm across, 22mm thick

Division of work: the PC collects data and runs rules and AI; the board only displays and sends input. Audio plays from the PC speakers.

## Structure
| File | Role |
|---|---|
| `server.py` / `start.bat` | Original server (port 8766) |
| `knob_server.py` / `knob_start.bat` | Original server plus round screen API; run one or the other |
| `bridge.py` `maa.py` `skland.py` | Status API, MAA remote control, Skland |
| `pc.py` | CPU, RAM, GPU, battery, disk, idle time, activity category |
| `companion.py` | When Closure speaks and what she says; optional DeepSeek rewrite |
| `knob.py` | `GET /api/knob`, `POST /api/knob/poke` (both need the key `k`) |
| `static/knob/index.html` | Round screen simulator: wheel = knob, click = confirm, hold = back |
| `static/closure/index.html` | Closure page for phones |
| `hardware/` | Stand model sources (Partdown CAD text format) |

The key lives in `.key` (generated on first run); the URL is `.../static/knob/index.html#KEY`.

## Design decisions
- Four screens: home (clock, sanity ring, Closure), sanity, PC, dailies.
- Speech: events are announced at once; small talk at least 30 minutes apart, and 2 hours for the same kind.
- Privacy: only a category such as "gaming" or "coding" is kept. Window titles are never recorded or sent.
- AI is off by default and turns on only if `deepseek_key.txt` exists.

## Status and what is unverified
- The simulator and speech rules were tested only in the cloud with fake data.
- The Windows-specific parts of `pc.py` (CPU, RAM, battery, foreground app, GPU) are **not yet tested on the real PC**.
- The stand has not been printed. The knob ring's start height (10mm from the back), body diameter and USB direction are estimates.
- Known issue: the stand pocket is cut for 66mm, but the body that sits in it is estimated at 63mm, so it would wobble and turn with the knob. Tighten it after measuring and add thin foam tape.

## To do
1. Run `knob_start.bat` on the PC and check the PC status screen.
2. When the board arrives: measure it, confirm port positions, fix the stand, export print files (consider a non-slip pad).
3. Write firmware (e.g. LVGL): follow the simulator layout; turn Closure into pre-rendered frame animation; handle the non-quadrature knob signal.
4. Endfield screen, voice (mic → speech recognition on PC → reply), CPU temperature (needs LibreHardwareMonitor).

## Assets
Character art and animations are not in the repository (see `.gitignore`); they exist only on the owner's PC. Without them the character does not appear.
