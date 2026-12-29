# desk-terminal

[中文](README.md) | English

A personal desk game terminal / desk pet: shows Arknights sanity and daily missions, triggers MAA to run dailies,
displays basic PC status, and has the character Closure react to it all.
The target hardware is a 1.8" round knob display. Firmware is not written yet; a web page simulates the screen.
Still experimental. The UI is in Chinese.

If you are picking up development, read [HANDOFF.en.md](HANDOFF.en.md) first.

## Running (Windows)
1. Install Python 3.10+.
2. Double-click `knob_start.bat` (round screen simulator plus the original pages) or `start.bat` (original pages only). Run one, not both.
3. Open the address printed in the window. The part after `#` is the access key. A phone must be on the same Wi-Fi, with "Private networks" allowed in the firewall.

Simulator controls: mouse wheel or ← → = turn the knob, click = tap, press and hold = back.

## Optional setup
- Skland: run `skland_login.bat` and scan the QR code. Credentials stay on your machine. Uses an unofficial API, read-only.
- MAA: enter the two endpoints printed at startup under MAA's "Remote Control" settings.
- AI lines: add a `deepseek_key.txt` file.

## Notes
Character art and animations are not included. Unofficial fan project, not affiliated with Hypergryph.
