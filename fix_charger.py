"""Guided fix for the ETaker F1000 Pro "won't resume charging after the van restarts" bug.

Run:  python3 fix_charger.py          (install the fix)
      python3 fix_charger.py status   (show the charger's firmware version and diagnostics)

Your computer must be on the same Wi-Fi network as the charger.
"""
import asyncio
import getpass
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))

import aiohttp  # noqa: E402
import tinytuya  # noqa: E402
from tuya_mobile import TuyaMobileApp, TuyaPasswordClient  # noqa: E402

from build_mcu_diagnostic import FIX_VERSION, build_fix, decode_snapshot  # noqa: E402
from inspect_mcu_firmware import IMAGE_NAME, SHA256 as STOCK_SHA256  # noqa: E402
import lan_ota  # noqa: E402
from lan_ota import OtaError  # noqa: E402


# ETaker's own official 1.5.3 MCU package on Tuya's firmware CDN.
STOCK_URL = ("https://usimagesd1448c85ulz2o4.cdn5th.com/smart/firmware/upgrade/"
             "bay1701420970627bgbF/1777547122089335ebcc8.bin")
STOCK_SIZE = 109360
FIRMWARE_DIR = ROOT / "firmware"
CHARGER_FILE = ROOT / "private" / "charger.json"


def say(text=""):
    print(text, flush=True)


def ask(prompt):
    print(prompt, end="", flush=True)
    return input().strip()


def write_private(path, data):
    path.parent.mkdir(mode=0o700, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w") as output:
        json.dump(data, output, indent=2)
    temporary.replace(path)


def stock_firmware():
    path = FIRMWARE_DIR / IMAGE_NAME
    if not path.exists():
        say("Downloading ETaker's official 1.5.3 firmware from Tuya ...")
        FIRMWARE_DIR.mkdir(exist_ok=True)
        with urllib.request.urlopen(STOCK_URL, timeout=60) as response:
            data = response.read(STOCK_SIZE + 1)
        if len(data) != STOCK_SIZE or hashlib.sha256(data).hexdigest() != STOCK_SHA256:
            raise OtaError("Downloaded firmware does not match the expected official file")
        path.write_bytes(data)
    elif hashlib.sha256(path.read_bytes()).hexdigest() != STOCK_SHA256:
        raise OtaError(f"{path} is not the expected official 1.5.3 file; delete it and rerun")
    say("Official firmware OK.")


async def find_chargers(email, country_code, password):
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as session:
        client = TuyaPasswordClient.for_application(
            TuyaMobileApp.SMART_LIFE, session, username=email, max_login_attempts=1, request_timeout=20)
        await client.login_with_password(password, country_code)
        found = []
        for device in await client.get_local_keys([]):
            try:
                credentials = await client.get_device_credentials(str(device["device_id"]))
            except Exception:
                continue
            if credentials.product_id == lan_ota.PRODUCT_ID:
                found.append({"name": device.get("name") or "ETaker charger",
                              "device_id": credentials.device_id, "uuid": credentials.uuid,
                              "product_id": credentials.product_id,
                              "local_key": credentials.local_key, "sec_key": credentials.sec_key})
        return found


def load_or_fetch_charger():
    if CHARGER_FILE.exists():
        charger = json.loads(CHARGER_FILE.read_text())
        say(f"Using saved charger details ({CHARGER_FILE.relative_to(ROOT)}).")
        return lan_ota.validate_credentials(charger)
    say("Log in with your Smart Life app account to fetch the charger's local keys.")
    say("Your password is used once and never saved.")
    email = ask("Smart Life email: ")
    country_code = ask("Country calling code of your account (e.g. 1 for USA, 44 for UK): ").lstrip("+")
    password = getpass.getpass("Smart Life password (hidden): ")
    chargers = asyncio.run(find_chargers(email, country_code, password))
    password = ""
    if not chargers:
        raise OtaError("No ETaker F1000 Pro found in this Smart Life account")
    charger = chargers[0]
    if len(chargers) > 1:
        for index, item in enumerate(chargers, 1):
            say(f"  {index}. {item['name']}")
        charger = chargers[int(ask("Which charger? ")) - 1]
    write_private(CHARGER_FILE, charger)
    say(f"Found '{charger['name']}'. Details saved to {CHARGER_FILE.relative_to(ROOT)} (keep this private).")
    return lan_ota.validate_credentials(charger)


def find_ip(charger):
    if charger.get("ip"):
        return charger["ip"]
    say("Searching your Wi-Fi network for the charger (about 20 seconds) ...")
    ip = tinytuya.find_device(charger["device_id"]).get("ip")
    if not ip:
        say("Couldn't find it automatically. Check your router's device list for the charger's IP address.")
        ip = ask("Charger IP address: ")
    charger["ip"] = ip
    write_private(CHARGER_FILE, charger)
    return ip


def connect(charger):
    connection = lan_ota.Connection(charger, charger["ip"])
    connection.connect()
    return connection


def read(charger, fresh_after=None, attempts=20):
    """Read status, reconnecting as needed; the charger drops idle local connections quickly."""
    for attempt in range(attempts):
        connection = None
        try:
            connection = connect(charger)
            return lan_ota.read_status(connection, timeout=30, fresh_after=fresh_after)
        except (OtaError, OSError):
            if attempt == attempts - 1:
                raise
            time.sleep(5)
        finally:
            if connection is not None:
                connection.close()


def show_status(charger):
    dps = read(charger)
    say(f"Firmware version: {dps.get('132')}  (fixed version is {FIX_VERSION})")
    model = dps.get("130")
    if isinstance(model, str) and model.startswith("D4:"):
        say("Diagnostics present; asking the charger for a fresh reading ...")
        dps = read(charger, fresh_after={model})
        snapshot = decode_snapshot(dps["130"])
        path = ROOT / "private" / f"status-{time.strftime('%Y%m%d-%H%M%S')}.json"
        write_private(path, {"dps": dps, "snapshot": snapshot})
        say(f"  running={bool(snapshot['run'])}  self-check={snapshot['selector']:#04x} (0x55 = passed)"
            f"  alternator-gate={snapshot['alt_gate']}  PV fault={snapshot['pv_fault']}")
        say(f"Full reading saved to {path.relative_to(ROOT)} (attach it if you report a problem).")


def install(charger):
    image = build_fix()
    say(f"Fix image built and verified ({len(image)} bytes, version {FIX_VERSION}).")
    dps = read(charger)
    version = dps.get("132")
    if version == FIX_VERSION:
        say("This charger already has the fix. Nothing to do.")
        return
    lan_ota.check_preflight(dps)
    say(f"Charger found: F1000 Pro, firmware {version}.")
    say()
    say("Before continuing:")
    say("  - Keep the charger powered (engine running or solar) and stay nearby.")
    say("  - Charging stops during the upload. That's normal.")
    say("  - Afterwards the charger goes dark for a minute or two, then the Wi-Fi light comes back.")
    if ask("Type 'yes' to install the fix: ").lower() != "yes":
        say("Cancelled. Nothing was sent.")
        return
    connection = connect(charger)
    try:
        say("Uploading (about 1 minute) ...")
        lan_ota.transfer(connection, image, charger["sec_key"], FIX_VERSION, emit=print)
    finally:
        connection.close()
    say("Upload complete. Don't touch the charger; waiting for it to restart ...")
    time.sleep(60)
    deadline = time.monotonic() + 600
    while time.monotonic() < deadline:
        try:
            if read(charger, attempts=1).get("132") == FIX_VERSION:
                say()
                say(f"SUCCESS: the charger now runs firmware {FIX_VERSION} with the fix.")
                say("If the Wi-Fi light is the only one on, press the power button (~3 s) to start charging.")
                return
        except (OtaError, OSError):
            pass
        time.sleep(15)
    say("The charger hasn't reported the new version yet. If only the Wi-Fi light is on,")
    say("press the power button, then run:  python3 fix_charger.py status")


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "install"
    if mode not in ("install", "status"):
        say(__doc__)
        return 2
    try:
        stock_firmware()
        charger = load_or_fetch_charger()
        find_ip(charger)
        if mode == "status":
            show_status(charger)
        else:
            install(charger)
        return 0
    except KeyboardInterrupt:
        say("\nStopped.")
        return 130
    except Exception as error:
        say(f"\nStopped: {error}")
        say("If an upload was in progress and the lights are blinking with no charging,")
        say("turn the charger's power off completely (e.g. engine off until all lights are out),")
        say("turn it back on, and it will run its previous firmware. Then you can retry.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
