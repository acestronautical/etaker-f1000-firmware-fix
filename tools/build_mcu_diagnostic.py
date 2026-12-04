import argparse
import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess
import tempfile

from elftools.elf.elffile import ELFFile

from inspect_mcu_firmware import BASE, HEADER_SIZE, ROOT, SHA256, Firmware, crc32_mpeg2


HOOK = 0x080195e2
REPORT = 0x0801a348
STAGING = 0x08024000
PREBUILT_D4 = ROOT / "tools" / "diagnostic-d4.bin"
PREBUILT_D4_SHA256 = "fc57be0c7d64e34ebaa118885beed99aec7ec590e93fd1c54e7cdaa15d19d61c"
# The exact image installed and verified on hardware (F1000 Pro v2, from stock 1.5.3).
FIX_SHA256 = "00260a085393c15e929833f8d74de33a54ab8836c0b0881844d58aa76bca9f71"
FIX_VERSION = "1.5.6"
FIX_COUNTER = 0x157
RESUME_FIX = 0x080145ce
RESUME_ORIGINAL = bytes.fromhex(
    "91f8d400c007002811d0ffe744f2c440c2f2000090f8c41041f0010180f8c410"
    "43f22000c2f200000021016007e043f22000c2f20000016801310160ffe7")
# Keep the ALT "operating" mark clear until the offset self-check has a result, with or without ALT input.
RESUME_PATCH = bytes.fromhex(
    "91f8c40091f8d420d20718bf40f0010091f8b4309b0708bf20f0010081f8c400"
    "43f22001c2f200010868002a14bf0020401c086000bf00bf00bf00bf00bf")
D1_FIELDS = (
    ("tick_start", 0x200030a0, 4), ("run", 0x200031c0, 4),
    ("selector", 0x20004578, 1), ("dc_flags", 0x20004598, 1),
    ("pv_state", 0x20004698, 2), ("pv_flags", 0x2000469a, 2),
    ("pv_fault", 0x200046a0, 2), ("pv_gate", 0x200046a2, 2),
    ("pv_mode", 0x200046a4, 2), ("pv_retry", 0x200069ec, 2),
    ("alt_fault", 0x20002808, 2), ("dc_fault", 0x2000455c, 4),
    ("pv_voltage_bits", 0x20004680, 4), ("pv_request_raw", 0x20003170, 4),
    ("dc_request_raw", 0x20003194, 4), ("pv_mode_request_raw", 0x20003174, 4),
    ("dc_mode_request_raw", 0x20003198, 4), ("tick_end", 0x200030a0, 4),
)
FIELDS = D1_FIELDS[:-1] + (
    ("wake_flags", 0x20003148, 1), ("system_flags", 0x2000314c, 1),
    ("idle_count", 0x20003154, 4), ("low_power_state", 0x200069fa, 2),
    ("fast1_counter", 0x20004524, 4), ("fast1_state", 0x20004528, 4),
    ("fast3_counter", 0x20004554, 4), ("fast3_state", 0x20004558, 4),
    ("alt_flags", 0x20002806, 1), ("alt_gate", 0x2000280a, 2),
    ("wake_adc3_bits", 0x200044c4, 4), ("wake_adc5_reference_bits", 0x200044cc, 4),
    ("wake_adc6_bits", 0x200044d4, 4), ("wake_adc0_bits", 0x200044e0, 4),
    ("fault_input9_bits", 0x200044e4, 4), ("fault_input7_bits", 0x200044e8, 4),
    D1_FIELDS[-1],
)
SNAPSHOT_BYTES = 2 + sum(1 + 2 * width for _, _, width in FIELDS)


def thumb_bl(source, target):
    displacement = target - source - 4
    if displacement % 2 or not -(1 << 24) <= displacement < (1 << 24):
        raise ValueError("Unencodable Thumb BL")
    encoded = displacement & 0x1ffffff
    sign = (encoded >> 24) & 1
    first = 0xf000 | sign << 10 | (encoded >> 12) & 0x3ff
    second = 0xd000 | (1 ^ ((encoded >> 23) & 1) ^ sign) << 13
    second |= (1 ^ ((encoded >> 22) & 1) ^ sign) << 11 | (encoded >> 1) & 0x7ff
    return struct.pack("<HH", first, second)


def compile_payload(snapshot_format="D2"):
    if snapshot_format not in ("D2", "D3", "D4"):
        raise ValueError("Unsupported diagnostic build")
    with tempfile.TemporaryDirectory(prefix="etaker-diagnostic-") as directory:
        output = Path(directory) / "diagnostic.o"
        subprocess.run([
            "/usr/bin/clang", "--target=armv7em-none-eabi", "-mcpu=cortex-m4", "-mthumb",
            "-mfloat-abi=soft", "-ffreestanding", "-fno-builtin", "-fno-stack-protector",
            "-fno-unwind-tables", "-fno-asynchronous-unwind-tables", "-Os", "-Wall", "-Wextra", "-Werror",
            "-DDIAGNOSTIC_VERSION=" + snapshot_format[1],
            "-c", str(ROOT / "tools/mcu_diagnostic.c"), "-o", str(output),
        ], check=True, capture_output=True)
        elf = ELFFile(io.BytesIO(output.read_bytes()))
        if elf["e_machine"] != "EM_ARM" or not elf.little_endian:
            raise ValueError("Unexpected object architecture")
        text = elf.get_section_by_name(".text")
        for section in elf.iter_sections():
            if section["sh_type"] in ("SHT_REL", "SHT_RELA"):
                target = elf.get_section(section["sh_info"])
                if target.name != ".ARM.exidx" and section.num_relocations():
                    raise ValueError(f"Unresolved relocations in {target.name}")
            if section["sh_flags"] & 2 and section["sh_size"] and section.name not in (".text", ".ARM.exidx"):
                raise ValueError(f"Unplaced allocated section: {section.name}")
        symbols = elf.get_section_by_name(".symtab").get_symbol_by_name("diagnostic_report")
        if len(symbols or []) != 1 or symbols[0]["st_value"] != 1:
            raise ValueError("Diagnostic entry must be the first Thumb instruction")
        return text.data()


def build_version_only(counter=None):
    firmware = Firmware()
    body = bytearray(firmware.body)
    version_offset = 0x08022996 - BASE
    if body[version_offset:version_offset + 6] != b"1.5.3\0":
        raise ValueError("Original MCU version literal does not match")
    body[version_offset:version_offset + 6] = b"1.5.4\0"
    header = bytearray(firmware.raw[:HEADER_SIZE])
    if counter is not None:
        # Official ETaker packages carry active counter N at 0x14 and staged N+1 at 0x3c.
        if struct.unpack_from("<II", header, 0x14)[0] + 1 != struct.unpack_from("<I", header, 0x3c)[0]:
            raise ValueError("Unexpected original counter words")
        struct.pack_into("<I", header, 0x14, counter - 1)
        struct.pack_into("<I", header, 0x3c, counter)
    checksum = crc32_mpeg2(body)
    for offset in (0x10, 0x38):
        struct.pack_into("<I", header, offset, checksum)
    struct.pack_into("<I", header, 0, crc32_mpeg2(header[4:]))
    return bytes(header + body)


def build(snapshot_format="D2", version=b"1.5.4", counter=None, resume_fix=False, prebuilt=False):
    firmware = Firmware()
    if firmware.body[HOOK - BASE:HOOK - BASE + 4] != thumb_bl(HOOK, REPORT):
        raise ValueError("Original model-report call does not match")
    if prebuilt:
        payload = PREBUILT_D4.read_bytes()
        if snapshot_format != "D4" or hashlib.sha256(payload).hexdigest() != PREBUILT_D4_SHA256:
            raise ValueError("Prebuilt diagnostic payload missing or modified")
    else:
        payload = compile_payload(snapshot_format)
    entry = BASE + len(firmware.body)
    if entry % 4 or entry + len(payload) > STAGING:
        raise ValueError("Payload alignment or active/staging separation violated")
    body = bytearray(firmware.body)
    body[HOOK - BASE:HOOK - BASE + 4] = thumb_bl(HOOK, entry)
    if snapshot_format == "D4":
        version_offset = 0x08022996 - BASE
        if body[version_offset:version_offset + 6] != b"1.5.3\0":
            raise ValueError("Original MCU version literal does not match")
        body[version_offset:version_offset + 6] = version + b"\0"
    if resume_fix:
        offset = RESUME_FIX - BASE
        if body[offset:offset + len(RESUME_ORIGINAL)] != RESUME_ORIGINAL:
            raise ValueError("Original converter-enable decision does not match")
        body[offset:offset + len(RESUME_PATCH)] = RESUME_PATCH
    body.extend(payload)
    body.extend(b"\xff" * (-len(body) % 4))
    if BASE + len(body) > STAGING:
        raise ValueError("Padded body overlaps staging")
    header = bytearray(firmware.raw[:HEADER_SIZE])
    if counter is not None:
        struct.pack_into("<I", header, 0x14, counter - 1)
        struct.pack_into("<I", header, 0x3c, counter)
    checksum = crc32_mpeg2(body)
    for offset in (0x0c, 0x34):
        struct.pack_into("<I", header, offset, len(body))
    for offset in (0x10, 0x38):
        struct.pack_into("<I", header, offset, checksum)
    struct.pack_into("<I", header, 0, crc32_mpeg2(header[4:]))
    return bytes(header + body), entry, len(payload)


def build_fix():
    raw = build("D4", version=FIX_VERSION.encode(), counter=FIX_COUNTER, resume_fix=True, prebuilt=True)[0]
    if hashlib.sha256(raw).hexdigest() != FIX_SHA256:
        raise ValueError("Fix image does not match the hardware-verified build")
    return raw


def decode_snapshot(value):
    parts = value.split(":")
    fields = D1_FIELDS if parts[0] == "D1" else FIELDS if parts[0] in ("D2", "D3", "D4") else ()
    if not fields or len(parts) != len(fields) + 1:
        raise ValueError("Not a D1, D2, D3 or D4 diagnostic snapshot")
    for part, (_, _, width) in zip(parts[1:], fields):
        digits = 8 if parts[0] == "D1" else 2 * width
        if len(part) != digits or any(char not in "0123456789abcdef" for char in part):
            raise ValueError("Malformed diagnostic field")
    result = {field[0]: int(part, 16) for field, part in zip(fields, parts[1:])}
    result["format"] = parts[0]
    for name, _, _ in fields:
        if name.endswith("_bits"):
            result[name[:-5]] = struct.unpack("<f", struct.pack("<I", result[name]))[0]
    result["dc_fault_bits"] = [bit for bit in range(32) if result["dc_fault"] & (1 << bit)]
    if parts[0] in ("D2", "D3", "D4"):
        result["awake_requested"] = bool(result["wake_flags"] & 1)
        result["effective_run"] = bool(result["wake_flags"] & 2)
        result["startup_ready"] = bool(result["system_flags"] & 1)
        result["low_power_inhibit"] = bool(result["dc_flags"] & 2)
    result["snapshot_span_ms_nominal"] = (result["tick_end"] - result["tick_start"]) & 0xffffffff
    return result


def main():
    parser = argparse.ArgumentParser(description="Build a local diagnostic candidate; never connects or uploads.")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--decode")
    parser.add_argument("--build", choices=("fix", "D2", "D3", "D4", "V154", "V154C155", "D4C156", "F1C157"), default="fix")
    args = parser.parse_args()
    if args.decode is not None:
        print(json.dumps(decode_snapshot(args.decode), indent=2))
        return
    if args.build == "fix":
        raw = build_fix()
        details = {"version": FIX_VERSION, "counter": hex(FIX_COUNTER), "resume_fix": hex(RESUME_FIX),
                   "diagnostics": "D4 on DP130"}
    elif args.build == "F1C157":
        raw, entry, payload_size = build("D4", version=b"1.5.6", counter=0x157, resume_fix=True)
        details = {"entry": hex(entry), "payload_bytes": payload_size, "snapshot_format": "D4",
                   "version": "1.5.6", "counters": "0x14=0x156 0x3c=0x157", "resume_fix": hex(RESUME_FIX)}
    elif args.build == "D4C156":
        raw, entry, payload_size = build("D4", version=b"1.5.5", counter=0x156)
        details = {"entry": hex(entry), "payload_bytes": payload_size, "snapshot_format": "D4",
                   "version": "1.5.5", "counters": "0x14=0x155 0x3c=0x156"}
    elif args.build == "V154C155":
        raw = build_version_only(counter=0x155)
        details = {"change": "version literal 1.5.3 -> 1.5.4, counters 0x14=0x154 0x3c=0x155"}
    elif args.build == "V154":
        raw = build_version_only()
        details = {"change": "version literal 1.5.3 -> 1.5.4 only"}
    else:
        raw, entry, payload_size = build(args.build)
        details = {"entry": hex(entry), "payload_bytes": payload_size,
                   "hook": hex(HOOK), "diagnostic_dp": 130, "snapshot_format": args.build,
                   "snapshot_bytes": SNAPSHOT_BYTES}
    print(json.dumps({"original_sha256": SHA256, "candidate_sha256": hashlib.sha256(raw).hexdigest(),
                      "bytes": len(raw), **details}, indent=2))
    if args.output:
        with args.output.open("xb") as stream:
            stream.write(raw)
        args.output.chmod(0o600)
        print("Image written: " + str(args.output))


if __name__ == "__main__":
    main()