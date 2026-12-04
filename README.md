# ETaker F1000 Pro firmware fix

A software fix for the **ETaker F1000 Pro** DC-DC / solar charger bug where it **stops charging and never
resumes after the vehicle is switched off and back on** (or after it sleeps), until you press the power
button, toggle it off/on in the app, or cut its power.

No need to open the charger. The fix is installed over Wi-Fi from a computer, using the same update
mechanism ETaker's official updates use.

> [!WARNING]
> **Don't attempt this unless you have some software experience.** Everything here is very lightly
> tested (one unit). It's published mainly to document the problem and as building blocks for others.
> Pushing reverse-engineered, modified firmware to a commercial power-control device can, at a minimum,
> **brick it**, and at worst **cause it to catch fire**. Seriously, don't do this if you aren't a computer
> person. It also voids your warranty. You accept all risk.

> **Status:** tested on one F1000 Pro v2 (controller firmware 1.5.3, Wi-Fi module 2.1.0). Charging now
> resumes on its own after an engine off/on cycle, and on solar after sleeping overnight.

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
- **The bootloader silently rejects images whose build counter isn't higher than the installed one.**
  This was the most annoying part of the whole project. The 192-byte image header carries two counter
  words. In ETaker's packages, word `0x14` is the previous build's counter and word `0x3c` is this build's
  counter, one higher (F1000 1.5.3: `0x153`/`0x154`; F2000 1.2.2: `0x22`/`0x23`). The controller only
  stores the `0x3c` value. The bootloader (which can't be read without opening the unit) apparently installs
  the staged image only if that counter is higher than the installed one, as a "newer version" check.
  Images with perfect checksums but the same counter are rejected with no error: the charger just blinks,
  with charging stopped, until it's power-cycled. Comparing against the official F2000 image (see below)
  is what revealed the pattern. This fix uses `0x156`/`0x157`; any later image must go higher again.

### Original firmware images

ETaker's firmware isn't stored in this repo (see [License](#license)), but both images used in the
research are publicly downloadable. Check the SHA-256 after downloading.

| Image | Source | Size | SHA-256 |
|---|---|---|---|
| F1000 Pro MCU 1.5.3 (official) | [Tuya CDN](https://usimagesd1448c85ulz2o4.cdn5th.com/smart/firmware/upgrade/bay1701420970627bgbF/1777547122089335ebcc8.bin) (`fix_charger.py` downloads this automatically) | 109360 | `678ee3c57a9a4f7ffe3fe29d1170f06aad4cb4a7876f58609b2984a5f90b6201` |
| F2000 MCU 1.2.2 (official) | [FlashDumps archive](https://github.com/openshwprojects/FlashDumps/blob/main/IoT/zOTAz/Tuya/channel-9/173641781608259754526.bin) | 64144 | `742738fc60259e661384d0f91a757cd2c077cefd6145028d6f9a986156f0cadc` |

`tools/diagnostic-d4.bin` is **not** a firmware image. It's only this project's own 1908-byte diagnostic
routine, compiled from `tools/mcu_diagnostic.c`.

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
