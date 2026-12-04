import hashlib
import json
import shutil
import struct
import unittest

from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE, UC_MODE_MCLASS, UC_MODE_THUMB, UC_PROT_EXEC, UC_PROT_READ, Uc
from unicorn.arm_const import UC_ARM_REG_C1_C0_2, UC_ARM_REG_FPEXC, UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R7, UC_ARM_REG_R8, UC_ARM_REG_R9, UC_ARM_REG_R10, UC_ARM_REG_R11, UC_ARM_REG_SP

from build_mcu_diagnostic import (D1_FIELDS, FIELDS, FIX_SHA256, HOOK, PREBUILT_D4, REPORT, SNAPSHOT_BYTES, build,
                                  build_fix, build_version_only, compile_payload, decode_snapshot)
from inspect_mcu_firmware import BASE, ROOT, Firmware, crc32_mpeg2


class FirmwareTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.firmware = Firmware()
        cls.candidate, cls.entry, cls.payload_size = build()

    def machine(self, body=None):
        machine = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        body = self.firmware.body if body is None else body
        size = (len(body) + 0xfff) & ~0xfff
        machine.mem_map(BASE, size)
        machine.mem_write(BASE, body)
        machine.mem_protect(BASE, size, UC_PROT_READ | UC_PROT_EXEC)
        machine.mem_map(0x20000000, 0x10000)
        machine.reg_write(UC_ARM_REG_SP, 0x2000f000)
        return machine

    def write_word(self, machine, address, value):
        machine.mem_write(address, struct.pack("<I", value))

    def read_word(self, machine, address):
        return struct.unpack("<I", machine.mem_read(address, 4))[0]

    def execute(self, machine, start, end):
        machine.emu_start(start | 1, end, count=300)
        self.assertEqual(machine.reg_read(UC_ARM_REG_PC), end)

    def test_gd32e50x_style_clock_configuration(self):
        machine = self.machine()
        machine.mem_map(0x40021000, 0x2000)
        machine.mem_map(0x40007000, 0x1000)
        self.write_word(machine, 0x40021000, 0x02000002)
        self.write_word(machine, 0x40021004, 8)
        self.write_word(machine, 0x40022000, 0xa5000007)
        self.write_word(machine, 0x40007004, 0x30000)
        writes = []

        def capture_write(emulator, access, address, size, value, user_data):
            if 0x40000000 <= address < 0x50000000:
                writes.append((address, value))

        machine.hook_add(UC_HOOK_MEM_WRITE, capture_write)
        self.execute(machine, 0x0801e8f4, 0x0801ea56)
        expected = {
            0x40021000: 0x03000003,
            0x40021004: 0x4030040a,
            0x4002101c: 0x10000000,
            0x40022000: 0xa5000004,
            0x40007000: 0x30000,
        }
        for address, value in expected.items():
            self.assertEqual(self.read_word(machine, address), value, hex(address))
        self.assertEqual({address for address, _ in writes}, set(expected))
        self.assertEqual([value for address, value in writes if address == 0x40007000], [0x10000, 0x30000])
        self.assertEqual(machine.reg_read(UC_ARM_REG_SP), 0x2000f000)

    def test_dispatch_matches_all_cloud_access_modes(self):
        model = json.loads((ROOT / "F1000-Pro-model.json").read_text())
        properties = model["services"][0]["properties"]
        self.assertEqual(len(properties), 35)
        table = 0x080135a0
        callbacks = {}
        for prop in properties:
            index = prop["abilityId"] - 101
            target = table + 2 * self.firmware.body[table - BASE + index]
            self.assertEqual(target != 0x08013714, prop["accessMode"] == "rw")
            if target != 0x08013714:
                calls = [instruction for instruction in self.firmware.decode(target, 16) if instruction.mnemonic == "bl"]
                self.assertEqual(len(calls), 1)
                callbacks[prop["abilityId"]] = calls[0].operands[0].imm
        self.assertEqual(len(callbacks), 21)
        self.assertEqual(callbacks[127], 0x08013924)

    def test_image_checksum_matches_standard_and_header(self):
        self.assertEqual(crc32_mpeg2(b"123456789"), 0x0376e6e7)
        self.assertEqual(crc32_mpeg2(self.firmware.body), struct.unpack_from("<I", self.firmware.raw, 16)[0])
        self.assertEqual(crc32_mpeg2(self.firmware.raw[4:192]), struct.unpack_from("<I", self.firmware.raw)[0])

    def test_update_receiver_checksum_gate_and_staging(self):
        variants = ("stock", "corrupt", "recomputed", "diagnostic", "diagnostic-256", "D4", "V154")
        for variant in variants:
            with self.subTest(image_variant=variant):
                source = self.candidate if variant.startswith("diagnostic") else self.firmware.raw
                if variant == "D4":
                    source = build("D4")[0]
                if variant == "V154":
                    source = build_version_only()
                payload = bytearray(source)
                if variant in {"corrupt", "recomputed"}:
                    payload[192 + 0x200] ^= 1
                if variant == "recomputed":
                    checksum = crc32_mpeg2(payload[192:])
                    struct.pack_into("<I", payload, 0x10, checksum)
                    struct.pack_into("<I", payload, 0x38, checksum)
                    struct.pack_into("<I", payload, 0, crc32_mpeg2(payload[4:192]))
                machine = self.machine()
                machine.mem_map(0x08004000, 0x2000)
                machine.mem_write(0x08004000, self.firmware.raw[:192])
                machine.mem_map(0x08024000, 0x20000)
                self.write_word(machine, 0x20000018, 0x08004000)
                writes = []
                metadata = []

                def hardware_boundary(emulator, address, size, user_data):
                    first = emulator.reg_read(UC_ARM_REG_R0)
                    second = emulator.reg_read(UC_ARM_REG_R1)
                    third = emulator.reg_read(UC_ARM_REG_R2)
                    if address == 0x0802164c:
                        self.assertGreaterEqual(first, 0x08024000)
                        self.assertLessEqual(first + third, 0x08044000)
                        self.assertLessEqual(third, 8192)
                        emulator.mem_write(first, bytes(emulator.mem_read(second, third)))
                        writes.append((first, third))
                        result = 0
                    elif address == 0x080118f4:
                        result = crc32_mpeg2(bytes(emulator.mem_read(first, second)))
                    else:
                        self.assertEqual(address, 0x08008fcc)
                        metadata.append(bytes(emulator.mem_read(first, 192)))
                        result = 0
                    emulator.reg_write(UC_ARM_REG_R0, result)
                    emulator.reg_write(UC_ARM_REG_PC, emulator.reg_read(UC_ARM_REG_LR))

                for address in (0x0802164c, 0x080118f4, 0x08008fcc):
                    machine.hook_add(UC_HOOK_CODE, hardware_boundary, begin=address, end=address)
                chunk_size = 256 if variant in ("diagnostic-256", "D4", "V154") else 1024
                for offset in range(0, len(payload), chunk_size):
                    chunk = bytes(payload[offset:offset + chunk_size])
                    machine.mem_write(0x20009000, chunk)
                    machine.reg_write(UC_ARM_REG_R0, 0x20009000)
                    machine.reg_write(UC_ARM_REG_R1, offset)
                    machine.reg_write(UC_ARM_REG_R2, len(chunk))
                    machine.reg_write(UC_ARM_REG_R3, int(offset == 0))
                    machine.reg_write(UC_ARM_REG_SP, 0x2000f000)
                    machine.reg_write(UC_ARM_REG_LR, 0x08008001)
                    machine.emu_start(0x0801d2a1, 0x08008000, count=100000)
                    self.assertEqual(machine.reg_read(UC_ARM_REG_PC), 0x08008000)
                self.assertEqual(bytes(machine.mem_read(0x08024000, len(payload) - 192)), bytes(payload[192:]))
                self.assertEqual(sum(length for _, length in writes), len(payload) - 192)
                self.assertEqual(len(metadata), 0 if variant == "corrupt" else 1)
                if metadata:
                    self.assertEqual(metadata[0][0x30:0x58], bytes(payload[0x30:0x58]))
                    self.assertEqual(struct.unpack_from("<I", metadata[0])[0], crc32_mpeg2(metadata[0][4:]))

    def test_resume_fix_requires_offset_selftest_before_operating(self):
        raw = build("D4", version=b"1.5.6", counter=0x157, resume_fix=True)[0]
        patched = raw[192:]
        cases = (  # ALT input flag (d4), selector, prior c4, idle count -> stock c4, fixed c4, count
            (0, 0x00, 0x01, 5, 0x01, 0x00, 6),
            (0, 0x55, 0x01, 5, 0x01, 0x01, 6),
            (0, 0x55, 0x00, 5, 0x00, 0x00, 6),
            (1, 0x00, 0x00, 5, 0x01, 0x00, 0),
            (1, 0x00, 0x01, 5, 0x01, 0x00, 0),
            (1, 0x55, 0x00, 5, 0x01, 0x01, 0),
            (1, 0x56, 0x20, 5, 0x21, 0x21, 0),
        )
        for d4, selector, c4, count, stock_c4, fixed_c4, new_count in cases:
            for body, expected in ((self.firmware.body, stock_c4), (patched, fixed_c4)):
                with self.subTest(d4=d4, selector=selector, c4=c4, fixed=body is patched):
                    machine = self.machine(body)
                    machine.mem_write(0x200044c4 + 0xd4, bytes([d4]))
                    machine.mem_write(0x200044c4 + 0xb4, bytes([selector]))
                    machine.mem_write(0x200044c4 + 0xc4, bytes([c4]))
                    self.write_word(machine, 0x20003020, count)
                    machine.reg_write(UC_ARM_REG_R1, 0x200044c4)
                    self.execute(machine, 0x080145ce, 0x0801460c)
                    self.assertEqual(machine.mem_read(0x200044c4 + 0xc4, 1)[0], expected)
                    self.assertEqual(machine.mem_read(0x200044c4 + 0xb4, 1)[0], selector)
                    self.assertEqual(self.read_word(machine, 0x20003020), new_count)
        changed = [i for i, (a, b) in enumerate(zip(build("D4", version=b"1.5.6", counter=0x157)[0], raw)) if a != b]
        self.assertTrue(all(0x80145ce - BASE + 192 <= i < 0x801460c - BASE + 192 or i < 192 for i in changed))

    def test_fix_build_matches_hardware_verified_image(self):
        self.assertEqual(hashlib.sha256(build_fix()).hexdigest(), FIX_SHA256)
        if shutil.which("/usr/bin/clang"):
            self.assertEqual(compile_payload("D4"), PREBUILT_D4.read_bytes())

    def test_ota_final_packet_failure_acknowledges_and_keeps_run_inhibited(self):
        candidate = build("D4")[0]
        for variant in ("valid", "staged_crc_failure", "metadata_crc_failure"):
            with self.subTest(variant=variant):
                machine = self.machine()
                machine.mem_map(0x08004000, 0x2000)
                machine.mem_map(0x08024000, 0x20000)
                metadata = bytearray(self.firmware.raw[:192])
                metadata[0x30:0x58] = candidate[0x30:0x58]
                struct.pack_into("<I", metadata, 0, crc32_mpeg2(metadata[4:]))
                staged = bytearray(candidate[192:])
                if variant == "staged_crc_failure":
                    staged[0x200] ^= 1
                if variant == "metadata_crc_failure":
                    metadata[0] ^= 1
                machine.mem_write(0x08004000, bytes(metadata))
                machine.mem_write(0x08024000, bytes(staged))
                self.write_word(machine, 0x20000018, 0x08004000)
                self.write_word(machine, 0x200028b8, len(candidate))
                machine.mem_write(0x200028be, b"\x0a")
                machine.mem_write(0x2000314c, b"\x81")
                self.write_word(machine, 0x200031c0, 1)
                machine.mem_write(0x20006ea0, b"\x55\xaa\x00\x0b\x00\x04" + struct.pack(">I", len(candidate)))
                machine.mem_write(0x2000f026, b"\x00\x00")
                acknowledgments = []
                resets = []

                def hardware_boundary(emulator, address, size, user_data):
                    if address == 0x08009068:
                        resets.append(address)
                        emulator.emu_stop()
                        return
                    first = emulator.reg_read(UC_ARM_REG_R0)
                    second = emulator.reg_read(UC_ARM_REG_R1)
                    if address == 0x080118f4:
                        result = crc32_mpeg2(bytes(emulator.mem_read(first, second)))
                    else:
                        self.assertEqual(address, 0x08021590)
                        acknowledgments.append((first, second, emulator.reg_read(UC_ARM_REG_R2)))
                        result = 0
                    emulator.reg_write(UC_ARM_REG_R0, result)
                    emulator.reg_write(UC_ARM_REG_PC, emulator.reg_read(UC_ARM_REG_LR))

                for address in (0x080118f4, 0x08009068, 0x08021590):
                    machine.hook_add(UC_HOOK_CODE, hardware_boundary, begin=address, end=address)
                machine.emu_start(0x08011671, 0x08011844, count=2000)
                self.assertEqual(machine.mem_read(0x2000314c, 1)[0], 0x89)
                if variant == "valid":
                    self.assertEqual(resets, [0x08009068])
                    self.assertEqual(acknowledgments, [])
                    self.assertEqual(machine.reg_read(UC_ARM_REG_PC), 0x08009068)
                else:
                    self.assertEqual(resets, [])
                    self.assertEqual(acknowledgments, [(0x0b, 3, 0)])
                    self.assertEqual(machine.reg_read(UC_ARM_REG_PC), 0x08011844)
                    self.assertEqual(machine.mem_read(0x200028be, 1)[0], 0)
                    self.assertEqual(machine.mem_read(0x2000692d, 1)[0], 0)
                    for flags, expected_run in ((0x81, 1), (0x89, 0)):
                        machine.mem_write(0x2000314c, bytes([flags]))
                        self.write_word(machine, 0x200031c0, 1)
                        self.execute(machine, 0x0801924c, 0x08019284)
                        self.assertEqual(self.read_word(machine, 0x200031c0), expected_run)

    def test_pv_fault_state_exits_only_after_clear(self):
        for fault in (0, 2):
            with self.subTest(fault=fault):
                machine = self.machine()
                machine.mem_write(0x20004698, struct.pack("<H", 3))
                machine.mem_write(0x200046a0, struct.pack("<H", fault))
                self.execute(machine, 0x0801c37a, 0x0801c398)
                actual = struct.unpack("<H", machine.mem_read(0x20004698, 2))[0]
                self.assertEqual(actual, 3 if fault else 0)

    def test_systick_divides_core_clock_by_1000(self):
        self.assertEqual(self.firmware.word(BASE + 15 * 4), 0x08008c89)
        for clock in (8000000, 48000000, 72000000, 120000000, 4294967295):
            with self.subTest(clock=clock):
                machine = self.machine()
                self.write_word(machine, 0x20000010, clock)
                self.execute(machine, 0x0801ec80, 0x0801ec9c)
                self.assertEqual(machine.reg_read(UC_ARM_REG_R0), clock // 1000)

    def test_pv_idle_start_gate(self):
        cases = ((1, 2, 20.0, 0, 1), (0, 2, 20.0, 0, 0), (2, 2, 20.0, 0, 0),
                 (1, 1, 20.0, 0, 0), (1, 2, 15.5, 0, 0), (1, 2, 15.6, 0, 1),
                 (1, 2, 10.0, 1, 1))
        for selector, gate, voltage, mode, expected in cases:
            with self.subTest(selector=selector, gate=gate, voltage=voltage, mode=mode):
                machine = self.machine()
                machine.reg_write(UC_ARM_REG_C1_C0_2, 0x00f00000)
                machine.reg_write(UC_ARM_REG_FPEXC, 0x40000000)
                machine.mem_write(0x20004578, bytes([selector]))
                machine.mem_write(0x200046a2, struct.pack("<H", gate))
                machine.mem_write(0x200046a4, struct.pack("<H", mode))
                machine.mem_write(0x20004680, struct.pack("<f", voltage))
                self.execute(machine, 0x0801c3e8, 0x0801c466)
                actual = struct.unpack("<H", machine.mem_read(0x20004698, 2))[0]
                self.assertEqual(actual, expected)

    def test_dc_detector_recovers_but_outer_fault_stays_latched(self):
        for bit in range(6):
            with self.subTest(bit=bit):
                machine = self.machine()
                machine.reg_write(UC_ARM_REG_C1_C0_2, 0x00f00000)
                machine.reg_write(UC_ARM_REG_FPEXC, 0x40000000)
                self.write_word(machine, 0x2000458c, 1 << 27)
                self.write_word(machine, 0x2000455c, 0x80000000)
                for index, offset in enumerate((0x38, 0x50, 0x68, 0x80)):
                    threshold = 10.0 if index == bit else 100.0
                    machine.mem_write(0x200044c4 + offset, struct.pack("<ffIIII", threshold, threshold - 1, 2, 2, 0, 0))
                measurement = 0x200044e4 if bit < 2 else 0x200044e8
                if bit >= 4:
                    measurement = 0x200044f4 if bit == 4 else 0x200044f8
                value = 11.0 if bit < 4 else (86.0 if bit == 4 else -26.0)
                machine.mem_write(measurement, struct.pack("<f", value))
                for sample in range(3):
                    self.execute(machine, 0x080143de, 0x0801450e)
                    tripped = sample == 2 or bit >= 4
                    self.assertEqual(self.read_word(machine, 0x2000455c), 0x80000000 | ((1 << bit) if tripped else 0))
                machine.mem_write(measurement, struct.pack("<f", 0.0))
                for sample in range(3):
                    self.execute(machine, 0x080143de, 0x0801450e)
                    self.assertEqual(self.read_word(machine, 0x2000455c), 0x80000000 | (1 << bit))
                if bit < 4:
                    detector = 0x200044c4 + (0x38, 0x50, 0x68, 0x80)[bit]
                    self.assertEqual(self.read_word(machine, detector + 0x14), 0)
                    self.assertEqual(self.read_word(machine, detector + 0x10), 0)

    def test_real_dc_fast_trip_and_release_boundaries(self):
        expected_records = ((10.0, 6.0, 15000, 40000, 0, 0), (20.0, 6.0, 20, 100000, 0, 0),
                            (15.0, 5.0, 10000, 40000, 0, 0), (20.0, 6.0, 20, 100000, 0, 0))
        for bit, measurement, detector in ((1, 0x200044e4, 0x20004514), (3, 0x200044e8, 0x20004544)):
            with self.subTest(bit=bit):
                machine = self.machine()
                machine.reg_write(UC_ARM_REG_C1_C0_2, 0x00f00000)
                machine.reg_write(UC_ARM_REG_FPEXC, 0x40000000)
                self.write_word(machine, 0x2000f004, 0x200044c4)
                self.execute(machine, 0x0801575e, 0x080157b8)
                self.execute(machine, 0x080147da, 0x080148fa)
                for offset, record in zip((0x38, 0x50, 0x68, 0x80), expected_records):
                    self.assertEqual(struct.unpack("<ffIIII", machine.mem_read(0x200044c4 + offset, 24)), record)
                self.write_word(machine, 0x2000458c, 1 << 27)
                machine.mem_write(measurement, struct.pack("<f", 20.1))
                for sample in range(21):
                    self.execute(machine, 0x080143de, 0x0801450e)
                    self.assertEqual(self.read_word(machine, 0x2000455c), (1 << bit) if sample == 20 else 0)
                machine.mem_write(measurement, struct.pack("<f", 0.0))
                self.write_word(machine, detector + 0x10, 99999)
                self.execute(machine, 0x080143de, 0x0801450e)
                self.assertEqual(self.read_word(machine, detector + 0x14), 1)
                self.assertEqual(self.read_word(machine, detector + 0x10), 100000)
                self.execute(machine, 0x080143de, 0x0801450e)
                self.assertEqual(self.read_word(machine, detector + 0x14), 0)
                self.assertEqual(self.read_word(machine, detector + 0x10), 0)
                self.assertEqual(self.read_word(machine, 0x2000455c), 1 << bit)

    def test_sleep_freezes_detector_recovery_and_wake_can_relatch(self):
        machine = self.machine()
        machine.reg_write(UC_ARM_REG_C1_C0_2, 0x00f00000)
        machine.reg_write(UC_ARM_REG_FPEXC, 0x40000000)
        for index, offset in enumerate((0x38, 0x50, 0x68, 0x80)):
            machine.mem_write(0x200044c4 + offset, struct.pack("<ffIIII", 10.0, 5.0, 2, 2, 0, int(index == 1)))
        records = bytes(machine.mem_read(0x200044fc, 0x60))
        self.execute(machine, 0x080143de, 0x08014556)
        self.assertEqual(bytes(machine.mem_read(0x200044fc, 0x60)), records)
        self.assertEqual(self.read_word(machine, 0x2000455c), 0)
        self.write_word(machine, 0x2000458c, 1 << 27)
        for sample in range(3):
            self.execute(machine, 0x080143de, 0x0801450e)
            self.assertEqual(self.read_word(machine, 0x2000455c), 2)
        self.assertEqual(self.read_word(machine, 0x20004528), 0)

    def test_activity_requests_wake_without_resetting_dc_latch(self):
        cases = ((0, 0, 0, None), (1, 0, 0, None), (0, 2, 0, None),
                 (0, 0, 2, None), (0, 0x10, 0, None),
                 (0, 0, 0, 0), (0, 0, 0, 0x10), (0, 0, 0, 0x1c))
        for button, alt_flags, pv_flags, voltage_offset in cases:
            for qualified in (False, True):
                with self.subTest(button=button, alt_flags=alt_flags, pv_flags=pv_flags,
                                  voltage_offset=voltage_offset, qualified=qualified):
                    machine = self.machine()
                    machine.reg_write(UC_ARM_REG_C1_C0_2, 0x00f00000)
                    machine.reg_write(UC_ARM_REG_FPEXC, 0x40000000)
                    machine.reg_write(UC_ARM_REG_R0, button)
                    machine.mem_write(0x20002806, bytes([alt_flags]))
                    machine.mem_write(0x2000469a, bytes([pv_flags]))
                    machine.mem_write(0x20003148, b"\x02")
                    machine.mem_write(0x2000314c, bytes([int(qualified)]))
                    self.write_word(machine, 0x20003154, 60000)
                    self.write_word(machine, 0x200031c0, 1)
                    self.write_word(machine, 0x2000455c, 4)
                    machine.mem_write(0x200044cc, struct.pack("<f", 10.0))
                    if voltage_offset is not None:
                        machine.mem_write(0x200044c4 + voltage_offset, struct.pack("<f", 10.1))
                    self.execute(machine, 0x0801f79e, 0x0801f856)
                    active = bool(button or alt_flags or pv_flags or voltage_offset is not None)
                    self.assertEqual(bytes(machine.mem_read(0x20003148, 1)), bytes([3 if active and qualified else 2]))
                    self.assertEqual(self.read_word(machine, 0x20003154), 0 if active else 60000)
                    self.assertEqual(self.read_word(machine, 0x200031c0), 1)
                    self.assertEqual(self.read_word(machine, 0x2000455c), 4)

    def test_low_power_flag_forces_pv_start_gate_inactive(self):
        for sleeping in (False, True):
            with self.subTest(sleeping=sleeping):
                machine = self.machine()
                machine.mem_write(0x20004598, bytes([3 if sleeping else 1]))
                machine.mem_write(0x200046a2, struct.pack("<H", 2))
                self.write_word(machine, 0x2000455c, 4)
                self.execute(machine, 0x0801563c, 0x08015730 if sleeping else 0x08015652)
                self.assertEqual(struct.unpack("<H", machine.mem_read(0x200046a2, 2))[0], 1 if sleeping else 2)
                self.assertEqual(self.read_word(machine, 0x2000455c), 4)

    def test_inactivity_threshold_clears_awake_request_only(self):
        for alternate in (False, True):
            threshold = 300001 if alternate else 60001
            for elapsed in (threshold - 1, threshold):
                with self.subTest(alternate=alternate, elapsed=elapsed):
                    machine = self.machine()
                    machine.mem_write(0x20002806, bytes([0x10 if alternate else 0]))
                    machine.mem_write(0x20003148, b"\xa3")
                    self.write_word(machine, 0x20003154, elapsed)
                    self.write_word(machine, 0x200031c0, 1)
                    self.write_word(machine, 0x2000455c, 4)
                    self.execute(machine, 0x0801f856, 0x0801f8c4)
                    expired = elapsed == threshold
                    self.assertEqual(bytes(machine.mem_read(0x20003148, 1)), bytes([0xa2 if expired else 0xa3]))
                    self.assertEqual(self.read_word(machine, 0x20003154), 0 if expired else elapsed)
                    self.assertEqual(self.read_word(machine, 0x200031c0), 1)
                    self.assertEqual(self.read_word(machine, 0x2000455c), 4)

    def test_low_power_cycle_preserves_run_and_dc_latch(self):
        for fault in (0, 4):
            with self.subTest(fault=fault):
                machine = self.machine()
                machine.mem_map(0x40021000, 0x1000)
                self.write_word(machine, 0x40021000, 0x03000003)
                self.write_word(machine, 0x40021004, 0x4030040a)
                self.write_word(machine, 0x200031c0, 1)
                self.write_word(machine, 0x2000455c, fault)
                machine.mem_write(0x20003148, b"\x02")
                machine.mem_write(0x2000314c, b"\x15")
                machine.mem_write(0x20004598, b"\x80")
                calls = []

                def clock_boundary(emulator, address, size, user_data):
                    calls.append((address, emulator.reg_read(UC_ARM_REG_R0)))
                    emulator.reg_write(UC_ARM_REG_PC, emulator.reg_read(UC_ARM_REG_LR))

                for address in (0x08008ba0, 0x0801d0a0, 0x0801d0d0, 0x08008ca0, 0x0801ec7c):
                    machine.hook_add(UC_HOOK_CODE, clock_boundary, begin=address, end=address)
                for expected, dc_flags in ((1, 0x80), (2, 0x80), (2, 0x82), (3, 0x82), (0, 0x82), (0, 0x80)):
                    if expected == 3:
                        machine.mem_write(0x20003148, b"\x03")
                    self.execute(machine, 0x0801f8c4, 0x0801fa00)
                    self.assertEqual(struct.unpack("<H", machine.mem_read(0x200069fa, 2))[0], expected)
                    self.assertEqual(self.read_word(machine, 0x200031c0), 1)
                    self.assertEqual(self.read_word(machine, 0x2000455c), fault)
                    self.assertEqual(bytes(machine.mem_read(0x20004598, 1)), bytes([dc_flags]))
                self.assertEqual(bytes(machine.mem_read(0x20004598, 1)), b"\x80")
                self.assertEqual(bytes(machine.mem_read(0x2000314c, 1)), b"\x15")
                self.assertEqual(bytes(machine.mem_read(0x20003148, 1)), b"\x03")
                self.assertEqual(self.read_word(machine, 0x40021000), 0x03000003)
                self.assertEqual(self.read_word(machine, 0x40021004), 0x4030040a)
                self.assertEqual([address for address, _ in calls], [
                    0x08008ba0, 0x0801d0a0, 0x08008ca0, 0x0801ec7c,
                    0x08008ba0, 0x0801d0d0, 0x08008ca0, 0x0801ec7c,
                ])
                self.assertEqual([argument for address, argument in calls if address in (0x0801d0a0, 0x0801d0d0)], [0x712, 0x712])

    def test_internal_event_run_toggle_does_not_request_fault_reset(self):
        for mode in (0, 1):
            for requested in (0, 1):
                with self.subTest(mode=mode, requested=requested):
                    machine = self.machine()
                    machine.mem_write(0x20003144, struct.pack("<H", mode))
                    machine.mem_write(0x20003148, b"\x00")
                    self.write_word(machine, 0x200031c0, requested)
                    self.write_word(machine, 0x2000455c, 4)
                    self.execute(machine, 0x0801fc5e, 0x0801fc96)
                    self.assertEqual(self.read_word(machine, 0x200031c0), requested if mode else 1 - requested)
                    self.assertEqual(bytes(machine.mem_read(0x20003148, 1)), bytes([4 if mode else 0]))
                    self.assertEqual(self.read_word(machine, 0x2000455c), 4)

    def test_effective_run_gate_requires_clear_dc_latch(self):
        for fault in (0, 4):
            for requested in (0, 1):
                with self.subTest(fault=fault, requested=requested):
                    machine = self.machine()
                    self.write_word(machine, 0x200031c0, requested)
                    self.write_word(machine, 0x2000455c, fault)
                    machine.mem_write(0x20003148, b"\xfd")
                    self.execute(machine, 0x0801fd28, 0x0801fd6c)
                    self.assertEqual(bytes(machine.mem_read(0x20003148, 1)), bytes([0xff if requested and not fault else 0xfd]))
                    self.assertEqual(self.read_word(machine, 0x200031c0), requested)

    def test_run_callback_marks_change_for_both_values(self):
        for requested in (0, 1):
            with self.subTest(requested=requested):
                machine = self.machine()
                machine.mem_write(0x2000f004, bytes([requested]))
                machine.mem_write(0x20003148, b"\xa5")
                self.execute(machine, 0x08013940, 0x0801395e)
                self.assertEqual(self.read_word(machine, 0x200031c0), requested)
                self.assertEqual(bytes(machine.mem_read(0x20003148, 1)), b"\xad")

    def test_run_change_requests_dc_reset_only_when_latched(self):
        for fault in (0, 4):
            for changed in (False, True):
                with self.subTest(fault=fault, changed=changed):
                    machine = self.machine()
                    self.write_word(machine, 0x2000455c, fault)
                    machine.mem_write(0x20003148, bytes([0xa1 | (8 if changed else 0)]))
                    machine.mem_write(0x20004598, b"\x85")
                    self.execute(machine, 0x0801fcca, 0x0801fd28)
                    self.assertEqual(machine.mem_read(0x20003148, 1)[0], 0xa1)
                    self.assertEqual(machine.mem_read(0x20004598, 1)[0], 0x85 | (0x20 if fault and changed else 0))
                    self.assertEqual(self.read_word(machine, 0x2000455c), fault)

    def test_control_reset_clears_latch_and_preserves_other_flags(self):
        for requested in (False, True):
            with self.subTest(requested=requested):
                machine = self.machine()
                self.write_word(machine, 0x2000f038, 0x200044c4)
                self.write_word(machine, 0x2000455c, 0x3f)
                machine.mem_write(0x20004598, bytes([0x85 | (0x20 if requested else 0)]))
                self.execute(machine, 0x08014330, 0x0801435c)
                self.assertEqual(self.read_word(machine, 0x2000455c), 0 if requested else 0x3f)
                self.assertEqual(machine.mem_read(0x20004598, 1)[0], 0x85)

    def test_pv_retry_threshold_and_state_guard(self):
        for state, counter, expected_counter, cleared in ((3, 4999, 5000, False), (3, 5000, 5001, True), (2, 5000, 0, False)):
            with self.subTest(state=state, counter=counter):
                machine = self.machine()
                machine.mem_write(0x20004698, struct.pack("<H", state))
                machine.mem_write(0x200069ec, struct.pack("<H", counter))
                machine.mem_write(0x200046a0, b"\x02\x00")
                self.execute(machine, 0x0801f602, 0x0801f652)
                self.assertEqual(struct.unpack("<H", machine.mem_read(0x200069ec, 2))[0], expected_counter)
                self.assertEqual(machine.mem_read(0x200046a0, 2)[0], 0 if cleared else 2)

    def test_pv_fault_forces_retry_state(self):
        for state in (0, 1, 2, 3):
            for fault in (0, 2):
                with self.subTest(state=state, fault=fault):
                    machine = self.machine()
                    machine.mem_write(0x20004698, struct.pack("<H", state))
                    machine.mem_write(0x200046a0, struct.pack("<H", fault))
                    self.execute(machine, 0x08015ae0, 0x08015afe)
                    actual = struct.unpack("<H", machine.mem_read(0x20004698, 2))[0]
                    self.assertEqual(actual, 3 if fault else state)

    def test_diagnostic_changes_only_report_call_and_appended_code(self):
        original = self.firmware.raw
        candidate = self.candidate
        header_changes = set(range(4)) | set(range(12, 20)) | set(range(52, 60))
        for offset in range(192):
            if offset not in header_changes:
                self.assertEqual(candidate[offset], original[offset], offset)
        hook = 192 + HOOK - BASE
        self.assertEqual(candidate[192:hook], original[192:hook])
        self.assertEqual(candidate[hook + 4:len(original)], original[hook + 4:])
        instruction = next(self.firmware.decoder.disasm(candidate[hook:hook + 4], HOOK))
        self.assertEqual((instruction.mnemonic, instruction.operands[0].imm), ("bl", self.entry))
        self.assertEqual(self.entry, BASE + len(self.firmware.body))
        self.assertLessEqual(BASE + len(candidate) - 192, 0x08024000)
        self.assertEqual(len(candidate) % 4, 0)
        self.assertEqual(crc32_mpeg2(candidate[4:192]), struct.unpack_from("<I", candidate)[0])
        for offset in (0x0c, 0x34):
            self.assertEqual(struct.unpack_from("<I", candidate, offset)[0], len(candidate) - 192)
        for offset in (0x10, 0x38):
            self.assertEqual(struct.unpack_from("<I", candidate, offset)[0], crc32_mpeg2(candidate[192:]))

    def test_diagnostic_original_reporter_serializes_complete_frame(self):
        for disabled in (False, True):
            with self.subTest(disabled=disabled):
                machine = self.machine(self.candidate[192:])
                machine.mem_write(0x2000692d, bytes([int(disabled)]))
                frames = []
                frame_size = SNAPSHOT_BYTES + 11

                def check_write(emulator, access, address, size, value, user_data):
                    in_frame = 0x20007108 <= address and address + size <= 0x20007108 + frame_size
                    on_stack = 0x2000ee00 <= address and address + size <= 0x2000f01c
                    self.assertTrue(in_frame or on_stack, hex(address))

                def capture_send(emulator, address, size, user_data):
                    pointer = emulator.reg_read(UC_ARM_REG_R0)
                    length = emulator.reg_read(UC_ARM_REG_R1)
                    self.assertEqual(pointer, 0x20007108)
                    self.assertEqual(length, frame_size)
                    frames.append(bytes(emulator.mem_read(pointer, length)))
                    emulator.reg_write(UC_ARM_REG_PC, emulator.reg_read(UC_ARM_REG_LR))

                machine.hook_add(UC_HOOK_MEM_WRITE, check_write)
                machine.hook_add(UC_HOOK_CODE, capture_send, begin=0x08021560, end=0x08021560)
                machine.emu_start(0x080195d7, 0x080195ea, count=40000)
                self.assertEqual(machine.reg_read(UC_ARM_REG_PC), 0x080195ea)
                self.assertEqual(machine.reg_read(UC_ARM_REG_SP), 0x2000f000)
                self.assertEqual(machine.mem_read(0x2000f01b, 1)[0], int(not disabled))
                self.assertEqual(len(frames), int(not disabled))
                if frames:
                    frame = frames[0]
                    self.assertEqual(frame[:10], b"\x55\xaa\x03\x07\x00\xf6\x82\x03\x00\xf2")
                    self.assertEqual(frame[-1], sum(frame[:-1]) & 0xff)
                    decoded = decode_snapshot(frame[10:-1].decode("ascii"))
                    self.assertEqual({name: decoded[name] for name, _, _ in FIELDS}, dict.fromkeys((name for name, _, _ in FIELDS), 0))

    def test_d4_frame_owns_storage_and_preserves_state(self):
        candidate = build("D4")[0]
        version_offset = 192 + 0x08022996 - BASE
        self.assertEqual(candidate[version_offset:version_offset + 6], b"1.5.4\0")
        for disabled in (0, 1, 2):
            for send_result in (0, 1):
                with self.subTest(disabled=disabled, send_result=send_result):
                    machine = self.machine(candidate[192:])
                    machine.mem_write(0x2000692d, bytes([disabled]))
                    machine.mem_write(0x20007108, b"\xa5" * 512)
                    before = bytes(machine.mem_read(0x20000000, 0xe000))
                    frames = []

                    def check_write(emulator, access, address, size, value, user_data):
                        self.assertGreaterEqual(address, 0x2000ed00)
                        self.assertLessEqual(address + size, 0x2000f01c)

                    def capture_send(emulator, address, size, user_data):
                        pointer = emulator.reg_read(UC_ARM_REG_R0)
                        length = emulator.reg_read(UC_ARM_REG_R1)
                        self.assertGreaterEqual(pointer, 0x2000ed00)
                        self.assertLessEqual(pointer + length, 0x2000f000)
                        self.assertEqual(length, 253)
                        self.assertEqual(emulator.reg_read(UC_ARM_REG_SP) % 8, 0)
                        frames.append(bytes(emulator.mem_read(pointer, length)))
                        emulator.reg_write(UC_ARM_REG_R0, send_result)
                        emulator.reg_write(UC_ARM_REG_PC, emulator.reg_read(UC_ARM_REG_LR))

                    machine.hook_add(UC_HOOK_MEM_WRITE, check_write)
                    machine.hook_add(UC_HOOK_CODE, capture_send, begin=0x08018610, end=0x08018610)
                    machine.emu_start(0x080195d7, 0x080195ea, count=40000)
                    self.assertEqual(machine.reg_read(UC_ARM_REG_PC), 0x080195ea)
                    self.assertEqual(machine.reg_read(UC_ARM_REG_SP), 0x2000f000)
                    self.assertEqual(bytes(machine.mem_read(0x20000000, 0xe000)), before)
                    self.assertEqual(machine.mem_read(0x2000f01b, 1)[0], 0 if disabled == 1 else send_result)
                    self.assertEqual(len(frames), int(disabled != 1))
                    if frames:
                        self.assertEqual(frames[0][:10], b"\x55\xaa\x03\x07\x00\xf6\x82\x03\x00\xf2")
                        self.assertEqual(frames[0][-1], sum(frames[0][:-1]) & 255)
                        self.assertEqual(decode_snapshot(frames[0][10:-1].decode())["format"], "D4")

    def test_d4_real_uart_copy_and_stack_bounds(self):
        candidate = build("D4")[0]
        machine = self.machine(candidate[192:])
        initial_sp = self.firmware.word(BASE)
        self.assertEqual(initial_sp, 0x20008140)
        entry_sp = initial_sp - (24 + 112 + 40)
        machine.reg_write(UC_ARM_REG_SP, entry_sp)
        for index, (_, address, width) in enumerate(FIELDS):
            value = ((index + 1) * 0x1020305) & ((1 << (8 * width)) - 1)
            machine.mem_write(address, value.to_bytes(width, "little"))
        machine.mem_write(0x20007108, b"\xa5" * 56)
        preserved = (UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R7,
                     UC_ARM_REG_R8, UC_ARM_REG_R9, UC_ARM_REG_R10, UC_ARM_REG_R11)
        for register in preserved:
            machine.reg_write(register, 0xabcdef00 + register)
        frames = []
        minimum_sp = initial_sp

        def trace(emulator, address, size, user_data):
            nonlocal minimum_sp
            minimum_sp = min(minimum_sp, emulator.reg_read(UC_ARM_REG_SP))
            if address == 0x08021018:
                emulator.reg_write(UC_ARM_REG_R0, 1)
            elif address == 0x08011970:
                pass
            elif address == 0x08011cc8:
                self.assertEqual(emulator.reg_read(UC_ARM_REG_R2), 253)
            elif address == 0x080119ac:
                frames.append(bytes(emulator.mem_read(0x20006c12, 253)))
                emulator.mem_write(0x20006e12, b"\0")
            else:
                return
            emulator.reg_write(UC_ARM_REG_PC, emulator.reg_read(UC_ARM_REG_LR))

        def check_write(emulator, access, address, size, value, user_data):
            on_stack = 0x20007140 <= address and address + size <= initial_sp
            dma_buffer = 0x20006c12 <= address and address + size <= 0x20006c12 + 253
            self.assertTrue(on_stack or dma_buffer or (address == 0x20006e12 and size == 1), hex(address))

        machine.hook_add(UC_HOOK_CODE, trace)
        machine.hook_add(UC_HOOK_MEM_WRITE, check_write)
        for tick in (10000, 20000):
            self.write_word(machine, 0x200030a0, tick)
            before = bytes(machine.mem_read(0x20000000, 0x7140))
            expected = {name: int.from_bytes(machine.mem_read(address, width), "little") for name, address, width in FIELDS}
            machine.emu_start(0x080195d7, 0x080195ea, count=50000)
            self.assertEqual(machine.reg_read(UC_ARM_REG_PC), 0x080195ea)
            self.assertEqual(machine.reg_read(UC_ARM_REG_SP), entry_sp)
            self.assertEqual(machine.mem_read(entry_sp + 0x1b, 1), b"\x01")
            after = bytearray(machine.mem_read(0x20000000, 0x7140))
            after[0x6c12:0x6c12 + 253] = before[0x6c12:0x6c12 + 253]
            self.assertEqual(bytes(after), before)
            self.assertEqual(frames[-1][-1], sum(frames[-1][:-1]) & 255)
            decoded = decode_snapshot(frames[-1][10:-1].decode())
            self.assertEqual(decoded["format"], "D4")
            self.assertEqual({name: decoded[name] for name, _, _ in FIELDS}, expected)
            for register in preserved:
                self.assertEqual(machine.reg_read(register), 0xabcdef00 + register)
        self.assertEqual(len(frames), 2)
        self.assertLessEqual(initial_sp - minimum_sp, 768)

    def test_diagnostic_decoder_versions_and_size_limit(self):
        model = json.loads((ROOT / "F1000-Pro-model.json").read_text())
        model_property = next(prop for service in model["services"] for prop in service["properties"] if prop["abilityId"] == 130)
        self.assertEqual(SNAPSHOT_BYTES, 242)
        self.assertLessEqual(SNAPSHOT_BYTES, model_property["typeSpec"]["maxlen"])
        values = {"tick_start": 0xffffffff, "tick_end": 5, "run": 1, "wake_flags": 1,
                  "system_flags": 1, "dc_flags": 2, "dc_fault": 10, "low_power_state": 2,
                  "fast1_state": 1, "fast1_counter": 100000, "fast3_state": 1,
                  "pv_voltage_bits": 0x41a00000, "fault_input9_bits": 0xc1200000}
        snapshot = "D2" + "".join(f":{values.get(name, 0):0{2 * width}x}" for name, _, width in FIELDS)
        self.assertEqual(len(snapshot), SNAPSHOT_BYTES)
        decoded = decode_snapshot(snapshot)
        self.assertEqual(decoded["format"], "D2")
        self.assertEqual(decoded["dc_fault_bits"], [1, 3])
        self.assertEqual(decoded["snapshot_span_ms_nominal"], 6)
        self.assertEqual(decoded["pv_voltage"], 20.0)
        self.assertEqual(decoded["fault_input9"], -10.0)
        self.assertTrue(decoded["awake_requested"])
        self.assertTrue(decoded["startup_ready"])
        self.assertTrue(decoded["low_power_inhibit"])
        self.assertFalse(decoded["effective_run"])
        legacy = "D1" + "".join(f":{values.get(name, 0):08x}" for name, _, _ in D1_FIELDS)
        self.assertEqual(len(legacy), 164)
        legacy_decoded = decode_snapshot(legacy)
        self.assertEqual(legacy_decoded["format"], "D1")
        self.assertEqual(legacy_decoded["pv_voltage"], 20.0)
        self.assertNotIn("awake_requested", legacy_decoded)
        wrong_width = snapshot.split(":")
        wrong_width[3] = "00000000"
        for malformed in ("", snapshot.replace("D2", "D5", 1), snapshot + ":00", snapshot[:-1],
                          ":".join(wrong_width), snapshot.replace("ffffffff", "FFFFFFFF", 1),
                          snapshot.replace("ffffffff", "gfffffff", 1), legacy.replace("D1", "D2", 1)):
            with self.subTest(malformed=malformed):
                with self.assertRaises(ValueError):
                    decode_snapshot(malformed)

    def test_diagnostic_snapshot_preserves_state_and_registers(self):
        for pattern in (0, 0xffffffff, 0x12345678, 0x80000000, None):
            for report_result in (0, 1):
                with self.subTest(pattern=pattern, report_result=report_result):
                    machine = self.machine(self.candidate[192:])
                    expected = {}
                    for index, (name, address, width) in enumerate(FIELDS):
                        value = (pattern if pattern is not None else (index + 1) * 0x1020305) & ((1 << (8 * width)) - 1)
                        machine.mem_write(address, value.to_bytes(width, "little"))
                    expected = {name: int.from_bytes(machine.mem_read(address, width), "little") for name, address, width in FIELDS}
                    preserved = (UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R7,
                                 UC_ARM_REG_R8, UC_ARM_REG_R9, UC_ARM_REG_R10, UC_ARM_REG_R11)
                    for register in preserved:
                        machine.reg_write(register, 0xabcdef00 + register)
                    before = bytes(machine.mem_read(0x20000000, 0xe000))
                    writes = []
                    reports = []

                    def check_write(emulator, access, address, size, value, user_data):
                        self.assertGreaterEqual(address, 0x2000ee00)
                        self.assertLessEqual(address + size, 0x2000f01c)
                        writes.append(address)

                    def capture(emulator, address, size, user_data):
                        self.assertEqual(emulator.reg_read(UC_ARM_REG_R0), 130)
                        self.assertEqual(emulator.reg_read(UC_ARM_REG_SP) % 8, 0)
                        length = emulator.reg_read(UC_ARM_REG_R2)
                        self.assertEqual(length, SNAPSHOT_BYTES)
                        pointer = emulator.reg_read(UC_ARM_REG_R1)
                        text = bytes(emulator.mem_read(pointer, length)).decode("ascii")
                        reports.append(decode_snapshot(text))
                        emulator.reg_write(UC_ARM_REG_R0, report_result)
                        emulator.reg_write(UC_ARM_REG_PC, emulator.reg_read(UC_ARM_REG_LR))

                    machine.hook_add(UC_HOOK_MEM_WRITE, check_write)
                    machine.hook_add(UC_HOOK_CODE, capture, begin=0x0801a348, end=0x0801a348)
                    machine.emu_start(0x080195d7, 0x080195ea, count=20000)
                    self.assertEqual(machine.reg_read(UC_ARM_REG_PC), 0x080195ea)
                    self.assertEqual(len(reports), 1)
                    self.assertEqual({name: reports[0][name] for name, _, _ in FIELDS}, expected)
                    self.assertEqual(bytes(machine.mem_read(0x20000000, 0xe000)), before)
                    self.assertEqual(machine.reg_read(UC_ARM_REG_SP), 0x2000f000)
                    self.assertEqual(machine.mem_read(0x2000f01b, 1)[0], report_result)
                    self.assertTrue(writes)
                    for register in preserved:
                        self.assertEqual(machine.reg_read(register), 0xabcdef00 + register)

    def test_full_report_periodic_trigger(self):
        for counter in (2999, 3000, 3001, 6000):
            for requested in (False, True):
                with self.subTest(counter=counter, requested=requested):
                    machine = self.machine()
                    machine.reg_write(UC_ARM_REG_R0, 0x20003158)
                    self.write_word(machine, 0x200030ac, counter)
                    machine.mem_write(0x200031e6, bytes([0x84 | (2 if requested else 0)]))
                    machine.mem_write(0x200030a6, struct.pack("<HH", 17, 0))
                    self.execute(machine, 0x080193a8, 0x0801940c)
                    triggered = requested or counter % 3000 == 0
                    self.assertEqual(struct.unpack("<HH", machine.mem_read(0x200030a6, 4)), (0, 1) if triggered else (17, 0))
                    self.assertEqual(machine.mem_read(0x200031e6, 1)[0], 0x84)

    def test_diagnostic_full_report_refresh(self):
        reports = []

        def capture(emulator, address, size, user_data):
            self.assertEqual(emulator.reg_read(UC_ARM_REG_R0), 130)
            pointer = emulator.reg_read(UC_ARM_REG_R1)
            length = emulator.reg_read(UC_ARM_REG_R2)
            self.assertEqual(length, SNAPSHOT_BYTES)
            reports.append(decode_snapshot(bytes(emulator.mem_read(pointer, length)).decode("ascii")))
            emulator.reg_write(UC_ARM_REG_R0, 1)
            emulator.reg_write(UC_ARM_REG_PC, emulator.reg_read(UC_ARM_REG_LR))

        for snapshot_format, candidate in (("D2", self.candidate), ("D3", build("D3")[0])):
            with self.subTest(snapshot_format=snapshot_format):
                reports.clear()
                machine = self.machine(candidate[192:])
                machine.hook_add(UC_HOOK_CODE, capture, begin=REPORT, end=REPORT)
                for tick in (10000, 20000):
                    self.write_word(machine, 0x200030a0, tick)
                    self.write_word(machine, 0x2000f01c, 0x20003158)
                    machine.mem_write(0x200030a6, struct.pack("<HH", 29, 1))
                    machine.mem_write(0x200030b2, struct.pack("<H", 10))
                    machine.emu_start(0x0801940d, 0x080198fa, count=20000)
                    self.assertEqual(machine.reg_read(UC_ARM_REG_PC), 0x080198fa)
                    self.assertEqual(reports[-1]["format"], snapshot_format)
                    self.assertEqual(reports[-1]["tick_start"], tick)
                    self.assertEqual(reports[-1]["tick_end"], tick)
                self.assertEqual(len(reports), 2)

    def test_model_report_hook_boundary(self):
        machine = self.machine()
        reports = []

        def capture_report(emulator, address, size, user_data):
            pointer = emulator.reg_read(UC_ARM_REG_R1)
            length = emulator.reg_read(UC_ARM_REG_R2)
            reports.append((emulator.reg_read(UC_ARM_REG_R0), bytes(emulator.mem_read(pointer, length))))
            emulator.reg_write(UC_ARM_REG_R0, 1)
            emulator.reg_write(UC_ARM_REG_PC, emulator.reg_read(UC_ARM_REG_LR))

        machine.hook_add(UC_HOOK_CODE, capture_report, begin=0x0801a348, end=0x0801a348)
        self.execute(machine, 0x080195d6, 0x080195ea)
        self.assertEqual(reports, [(130, b"F1000pro v2")])
        self.assertEqual(machine.reg_read(UC_ARM_REG_SP), 0x2000f000)
        self.assertEqual(machine.mem_read(0x2000f01b, 1), b"\x01")

    def test_fault_report_has_no_clear_value_and_preserves_priority(self):
        for alt, pv, dc, expected in ((0, 0, 0, []), (0, 2, 0, ["202"]), (1, 2, 4, ["101"]),
                                      (0, 0, 1, ["301"]), (0, 0, 2, []), (0, 0, 4, ["302"]),
                                      (0, 0, 8, []), (0, 0, 10, []), (0, 0, 16, ["801"]),
                                      (0, 0, 32, ["802"]), (0, 2, 2, ["202"])):
            with self.subTest(alt=alt, pv=pv, dc=dc):
                machine = self.machine()
                machine.mem_write(0x20002808, struct.pack("<H", alt))
                machine.mem_write(0x200046a0, struct.pack("<H", pv))
                self.write_word(machine, 0x2000455c, dc)
                reports = []

                def capture_report(emulator, address, size, user_data):
                    self.assertEqual(emulator.reg_read(UC_ARM_REG_R0), 133)
                    pointer = emulator.reg_read(UC_ARM_REG_R1)
                    length = emulator.reg_read(UC_ARM_REG_R2)
                    reports.append(bytes(emulator.mem_read(pointer, length)).decode("ascii"))
                    emulator.reg_write(UC_ARM_REG_R0, 1)
                    emulator.reg_write(UC_ARM_REG_PC, emulator.reg_read(UC_ARM_REG_LR))

                machine.hook_add(UC_HOOK_CODE, capture_report, begin=0x0801a348, end=0x0801a348)
                self.execute(machine, 0x08019618, 0x080198a0)
                self.assertEqual(reports, expected)
                self.write_word(machine, 0x200031c0, 1)
                self.execute(machine, 0x0801fd28, 0x0801fd6c)
                self.assertEqual(machine.mem_read(0x20003148, 1)[0] & 2, 0 if dc else 2)


if __name__ == "__main__":
    unittest.main()