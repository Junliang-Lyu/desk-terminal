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
- Dailies screen: seven tasks in a ring around the character; tap one to add or remove it, hold the bottom to start; the knob moves the selection. A spring-eased arc on the rim follows it; presses give feedback with small effects; banners appear when a run starts, finishes, or sanity is full. The owner prefers the original lively, tech-style colours; a toned-down version and a shine sweep were tried and rejected.
- Three screens: home (clock, sanity ring and full time, Closure), PC, dailies. No separate sanity screen (the owner rejected it as redundant).
- Speech: events are announced at once; small talk at least 30 minutes apart, and 2 hours for the same kind.
- Privacy: only a category such as "gaming" or "coding" is kept. Window titles are never recorded or sent.
- AI is off by default and turns on only if `deepseek_key.txt` exists.

## Voice (decided 2026-12-29)
- Use the open-source Xiaozhi stack: firmware `78/xiaozhi-esp32`, server `xinnan-tech/xiaozhi-esp32-server`, **with the server running on the owner's PC** and DeepSeek as the LLM (the key goes only in the server config). No cloud server.
- Audio plays through the PC speakers, which needs a small server change (unverified); stop listening while it talks.
- The official firmware does not support this knob board, so it must be ported (Waveshare's 1.85" series has the same display driver and resolution). The web simulator is a design reference; the device UI must be redrawn in C++.
- The AI only gets whitelisted tools (expressions, sanity and PC status; starting MAA needs a tap to confirm). No shell or file access.

## Division of work (as relayed by the owner)
- GPT: skeletal animation sampling, frame fitting, JPEG export, resource pack tool, playback check on the PC.
- Claude: resource pack reading on the ESP32, JPEG decoding, double buffering, action scheduling, firmware integration.
- Shared interface `DTPK v1`; **the spec is not written yet, GPT should add it to the repository first**. Phase one covers Closure only.
- Reference figures: character frames 256×208 at top-left (52,96), background #0f1030 baked in; animations stored on the device, the PC sends only the action name; reserve 6MB, decode frame rate still to be tested. Re-check the partition size under Xiaozhi.

## Engineering ideas worth borrowing (2026-12-29)
Source: the release build of a third-party .NET desktop overlay tool. We only read types, methods and intermediate code (IL). It was not run, full source was not recovered, and nothing was benchmarked. Only general ideas are recorded here, none of its code or assets.
Labels: **Confirmed** = seen directly in the IL; **Inferred** = guessed from call relationships, not checked line by line; **Suggestion** = a design proposal for this project, not implemented.

### 1. One animation scheduler
- Confirmed: UI transition animations share one timer, which stops when no animation (or control warm-up) is pending.
- Confirmed: retargeting restarts from the current value with an ease-out curve; hidden controls, or a system with UI animations turned off, jump straight to the end value.
- Inferred: overlay frame animations use their own timers, outside this scheduler.
- Suggestion: one scheduler in the round-screen firmware, keeping only the latest target per property and stopping redraws when idle.

### 2. Input beats transitions
- Confirmed: page transitions composite snapshots of the old and new pages; a key press, wheel or mouse click during the transition cancels it at once.
- Confirmed: if the control is too large or the snapshot fails, the transition is skipped. (It is not based on frame rate falling behind.)
- Suggestion: fast knob turns must not queue animations; jump to the latest position. A transition is disposable and never blocks input.

### 3. Pre-rendered frame animation
- Confirmed: frames are packed in one file; compressed data is loaded up front, and each frame is decompressed on its own into preallocated, reused buffers.
- Confirmed: frame data is stored as pixel runs so only non-empty parts are processed; layers are composited and presented once.
- Confirmed: per-frame size limits are checked on load; an unreadable pack is logged and that animation disabled, while the program keeps running.
- Suggestion (for DTPK v1): a frame index; independently decodable frames; a maximum frame size in the header so buffers can be allocated once; validation, falling back to a still image on a bad pack.

### 4. State debouncing
- Confirmed: a result must appear at least 3 times in a row and last a while (about 0.1-0.35 s depending on the state) before the state switches; a long sampling gap resets the count.
- Suggestion: debounce jittery sources (sanity full, MAA status, foreground app category) before they drive expressions. `pc.py` already debounces the app category by 30 s.

## Status and what is unverified
- The simulator and speech rules were tested only in the cloud with fake data.
- `pc.py` reads CPU, RAM, GPU, temperature and battery on the real PC; **foreground app categories are not yet confirmed**.
- The stand has not been printed. The knob ring's start height (10mm from the back), body diameter and USB direction are estimates.
- Known issue: the stand pocket is cut for 66mm, but the body that sits in it is estimated at 63mm, so it would wobble and turn with the knob. Tighten it after measuring and add thin foam tape.

## To do
1. Run `knob_start.bat` on the PC and check the PC status screen.
2. When the board arrives: measure it, confirm port positions, fix the stand, export print files (consider a non-slip pad).
3. Write firmware (e.g. LVGL): follow the simulator layout; turn Closure into pre-rendered frame animation; handle the non-quadrature knob signal.
4. Endfield screen, voice (mic → speech recognition on PC → reply), CPU temperature (needs LibreHardwareMonitor).

## Assets
Character art and animations are not in the repository (see `.gitignore`); they exist only on the owner's PC. Without them the character does not appear.
