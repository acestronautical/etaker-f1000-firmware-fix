# ETaker F1000 Pro firmware fix

A software fix for the **ETaker F1000 Pro** DC-DC / solar charger bug where it **stops charging and never
resumes after the vehicle is switched off and back on** (or after it sleeps), until you press the power
button, toggle it off/on in the app, or cut its power.

No need to open the charger. The fix is installed over Wi-Fi from a computer, using the same update
mechanism ETaker's official updates use.

> **Status:** tested on one F1000 Pro v2 (controller firmware 1.5.3, Wi-Fi module 2.1.0). Charging now
> resumes on its own after an engine off/on cycle, and on solar after sleeping overnight.
> Use at your own risk; see [Risks](#risks).

## What you need

- An ETaker **F1000 Pro** added to the **Smart Life** app (the tool logs in with that account to get the
  charger's local keys; your password is not saved).
- A computer (Mac, Windows or Linux) on the **same Wi-Fi network** as the charger.
- **Python 3.10 or newer**: [python.org/downloads](https://www.python.org/downloads/). On Windows, tick
  "Add Python to PATH" during install.
- The charger powered and nearby (engine running or solar), for about 5 minutes.

## Install the fix

1. Download this project: green **Code** button → **Download ZIP**, then unzip it.
2. Open a terminal in the unzipped folder:
   - **Mac:** open Terminal, type `cd ` (with a space), drag the folder into the window, press Enter.
   - **Windows:** open the folder in File Explorer, click the address bar, type `cmd`, press Enter.
3. Run these commands one at a time:

   **Mac / Linux**
   ```
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   .venv/bin/python fix_charger.py
   ```

   **Windows**
   ```
   py -m venv .venv
   .venv\Scripts\pip install -r requirements.txt
   .venv\Scripts\python fix_charger.py
   ```

4. Follow the prompts. The tool will:
   1. download ETaker's official 1.5.3 firmware and check it's the exact expected file,
   2. log in to Smart Life and find your F1000 Pro,
   3. find the charger on your Wi-Fi,
   4. check it's running a supported firmware version and ask you to confirm,
   5. upload the fixed firmware (about a minute).

5. **What you'll see on the charger:** charging stops and the lights blink during the upload. Then the
   charger goes **dark** for a minute or two while it installs, and comes back with only the Wi-Fi light
   on. **Don't touch it while it's dark.**
6. The tool confirms the new version (**1.5.6**). Press the charger's power button (~3 seconds) to start
   charging.

**Check it worked:** switch the vehicle off until the charger's lights go out, then start it again.
Charging should resume by itself. After an overnight sleep it should also start charging from solar
by itself in the morning, with no app toggle or button press.

### Afterwards

- **Turn off automatic firmware updates** for the charger in the Smart Life app. An official ETaker update
  would replace this fix. That's fine if ETaker fixes the bug themselves.
- To check the charger's version and diagnostics at any time:
  `.venv/bin/python fix_charger.py status` (Windows: `.venv\Scripts\python fix_charger.py status`).
  If charging ever fails to resume, run this **before** pressing any buttons and attach the saved file to
  a GitHub issue.

## Troubleshooting

| Problem | What to do |
|---|---|
| "Could not connect to the charger" | Make sure the computer is on the same Wi-Fi as the charger. Close the Smart Life app on your phone and try again. |
| It can't find the charger automatically | Look up the charger's IP address in your router's device list and type it when asked. |
| The upload stopped partway, lights blinking, not charging | Nothing was installed. Power the charger off completely (e.g. engine off until all lights are out), power it back on, press the power button, then run the tool again. |
| It says the firmware version isn't supported | This tool only upgrades the original 1.5.3 firmware. Open an issue with the version it reports. |
| Login fails | The charger must be in the **Smart Life** app (not a developer account). Use the country calling code of the account (1 = USA). |

## Risks

- This installs **modified firmware**. It's built from ETaker's own 1.5.3 firmware with one small change
  (below) plus a read-only diagnostic report, and it's byte-for-byte the image tested on real hardware.
  It still voids any warranty, and there's no guarantee for your unit.
- **Don't cut power while the charger is dark after an upload.** That's when it's installing.
- The tool refuses to run on anything other than an F1000 Pro reporting firmware 1.5.3 (or this project's
  own earlier builds), and checks the official file's SHA-256 before patching.

## How it works

### The bug

Before the alternator converter starts, the controller runs a short **sensor self-check**: it averages the
current sensors' zero readings over 256 samples and checks each offset is small. The converter (and the
solar start-up gate) won't start without a passing result.

When the vehicle switches off, the firmware clears the self-check result. When the vehicle comes back, it
immediately marks the alternator converter as "operating". But the self-check only runs while the converter
is *not* marked operating. So the result stays empty, the converter never starts, and the unit sits there
"on" but not charging. Only a reboot, a fault, or a long idle timeout clears it. On a cold boot the
self-check finishes first, which is probably why the bug was missed.

### The fix

One 62-byte block of the controller firmware (`0x080145ce`) is replaced, same size, nothing else moved. It
keeps the original logic but **holds the "operating" mark off until the self-check has a result**, so the
original self-check re-runs after every wake-up. All original safety checks (offset limits, faults,
output-enable conditions) are unchanged. See `RESUME_PATCH` in
[tools/build_mcu_diagnostic.py](tools/build_mcu_diagnostic.py) and the emulation test
`test_resume_fix_requires_offset_selftest_before_operating`.

The image also carries a diagnostic report (datapoint 130, prefix `D4:`) with the internal state used to
find the bug. That's what `fix_charger.py status` reads.

### Updating the controller over Wi-Fi

- The charger's Tuya Wi-Fi module accepts MCU firmware over the local network (Tuya LAN protocol 3.5,
  OTA channel 9). It is authenticated with the device's `local_key`, and the file is signed with an HMAC using its `sec_key`.
- **The bootloader only installs an image whose build counter (header word `0x3c`) is higher than the
  installed one.** Images with valid checksums but the same counter are silently rejected. The charger
  just blinks with charging stopped until it's power-cycled. Official 1.5.3 carries `0x154`; this fix uses
  `0x157`. Any future image must be higher again.

### Files

| Path | Purpose |
|---|---|
| `fix_charger.py` | The guided tool |
| `tools/build_mcu_diagnostic.py` | Builds the fixed image from the official file; `--build fix` prints its hash |
| `tools/lan_ota.py` | Local-network firmware upload and status reads |
| `tools/mcu_diagnostic.c`, `tools/diagnostic-d4.bin` | Diagnostic report source and its prebuilt, hash-pinned binary |
| `tools/inspect_mcu_firmware.py` | Disassembly helpers for the controller firmware |
| `tools/test_*.py` | Emulation and protocol tests (`pip install -r requirements-dev.txt`, then `cd tools && python -m unittest`) |
| `docs/RESEARCH.md` | The full (redacted) investigation log |
| `docs/F1000-Pro-model.json` | The charger's Tuya datapoint schema |

## Other ETaker models

Other ETaker chargers seem to use the same update format (the F2000's official package has the same layout),
but their controller firmware is different, so this fix **won't** work on them as-is. The tool refuses to
run on anything but the F1000 Pro. If you have a different model with the same symptom, open an issue.

## License

MIT for the code in this repository. ETaker's firmware is not included or redistributed. The tool
downloads the official file from ETaker's update server and patches it on your computer.
