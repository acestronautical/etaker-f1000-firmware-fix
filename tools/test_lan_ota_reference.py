import argparse
import hashlib
import hmac
import struct
import unittest
from pathlib import Path

from unicorn import Uc, UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_THUMB
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R7, UC_ARM_REG_SP


REFERENCE_HASH = "51077a982c4a0daebbd6c13f9fec0f764e27f952d1989a3b1a9e759ce2e97435"
REFERENCE_PATH = None


class LanOtaReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if REFERENCE_PATH is None:
            raise unittest.SkipTest("Explicit public reference application required")
        cls.image = REFERENCE_PATH.read_bytes()
        if hashlib.sha256(cls.image).hexdigest() != REFERENCE_HASH:
            raise ValueError("Reference application hash mismatch")

    def parse_request(self, channel, missing=None, route_mcu=False, serial_result=0):
        emulator = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        emulator.mem_map(0x10000, 0x100000)
        emulator.mem_write(0x10000, self.image)
        emulator.mem_map(0x400000, 0x40000)
        emulator.reg_write(UC_ARM_REG_SP, 0x43F000)
        emulator.reg_write(UC_ARM_REG_LR, 0x100001)
        emulator.reg_write(UC_ARM_REG_R0, 0x410000)
        fields = {
            "otaChannel": channel,
            "otaVersion": "1.5.3",
            "fileHmac": "A" * 64,
            "isDiffOta": 0,
            "otaFileLen": 111200,
        }
        if missing is not None:
            del fields[missing]
        nodes = {}
        for index, (name, value) in enumerate(fields.items()):
            address = 0x411000 + index * 0x100
            nodes[name] = address
            if isinstance(value, str):
                emulator.mem_write(address + 0x40, value.encode() + b"\0")
                emulator.mem_write(address + 0x10, struct.pack("<I", address + 0x40))
            else:
                emulator.mem_write(address + 0x14, struct.pack("<I", value))
        requests = []
        serial_requests = []
        downloads = []
        if route_mcu:
            callback = self.image[0x65694:0x65698]
            self.assertEqual(struct.unpack("<I", callback)[0], 0x75555)
            emulator.mem_write(0x405A38, callback)

        def read_string(address):
            return bytes(emulator.mem_read(address, 128)).split(b"\0", 1)[0]

        def intercept(instance, address, size, user_data):
            first = instance.reg_read(UC_ARM_REG_R0)
            second = instance.reg_read(UC_ARM_REG_R1)
            third = instance.reg_read(UC_ARM_REG_R2)
            if address == 0x82B9C:
                instance.reg_write(UC_ARM_REG_R0, nodes.get(read_string(second).decode(), 0))
            elif address == 0xDA320:
                instance.mem_write(first, bytes([second & 255]) * third)
            elif address == 0xDA3B8:
                value = read_string(second)[:third].ljust(third, b"\0")
                instance.mem_write(first, value)
            elif address in (0x7DA44, 0x7DAAC, 0x7DA92, 0xB38EC, 0x9BF94, 0x7390C, 0x738DC):
                pass
            elif address == 0x73900:
                instance.reg_write(UC_ARM_REG_R0, 0)
            elif address == 0x75FDC:
                length = instance.reg_read(UC_ARM_REG_R3)
                serial_requests.append((first, second, bytes(instance.mem_read(third, length))))
                instance.reg_write(UC_ARM_REG_R0, serial_result & 0xFFFFFFFF)
            elif address == 0x92004:
                downloads.append((bytes(instance.mem_read(first, 0x17C)), second, third))
                instance.reg_write(UC_ARM_REG_R0, 0)
            elif address == 0x93288 and not route_mcu:
                requests.append(bytes(instance.mem_read(first, 0x17C)))
                instance.reg_write(UC_ARM_REG_R0, 0)
            else:
                return
            instance.reg_write(UC_ARM_REG_PC, instance.reg_read(UC_ARM_REG_LR))

        emulator.hook_add(UC_HOOK_CODE, intercept)
        emulator.emu_start(0x93FED, 0x100000, count=10000)
        self.assertEqual(emulator.reg_read(UC_ARM_REG_PC), 0x100000)
        self.assertEqual(emulator.reg_read(UC_ARM_REG_SP), 0x43F000)
        if route_mcu:
            return serial_requests, downloads
        return emulator.reg_read(UC_ARM_REG_R0), requests

    def test_mcu_handler_serial_start_and_callbacks(self):
        serial_requests, downloads = self.parse_request(9, route_mcu=True)
        self.assertEqual(serial_requests, [(2, 10, struct.pack(">I", 111200))])
        self.assertEqual(len(downloads), 1)
        self.assertEqual(downloads[0][0][0:2], b"\x09\x02")
        self.assertEqual(downloads[0][1:], (0x74929, 0x7476D))

    def test_last_mcu_packet_and_lan_finish_result(self):
        for hmac_matches in (True, False):
            with self.subTest(hmac_matches=hmac_matches):
                emulator = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
                emulator.mem_map(0x10000, 0x100000)
                emulator.mem_write(0x10000, self.image)
                emulator.mem_map(0x400000, 0x40000)
                emulator.reg_write(UC_ARM_REG_SP, 0x43F000)
                emulator.reg_write(UC_ARM_REG_LR, 0x100001)
                total = 111268
                block = bytes(range(164))
                emulator.mem_write(0x40470C, struct.pack("<BB2xII", 1, 2, total - len(block), total))
                emulator.mem_write(0x411000, block)
                emulator.reg_write(UC_ARM_REG_R0, 0x411000)
                emulator.reg_write(UC_ARM_REG_R1, len(block))
                serial = []
                events = []

                def boundary(instance, address, size, user_data):
                    first = instance.reg_read(UC_ARM_REG_R0)
                    second = instance.reg_read(UC_ARM_REG_R1)
                    third = instance.reg_read(UC_ARM_REG_R2)
                    result = 0
                    if address == 0xB28A0:
                        self.assertLessEqual(first, 512)
                        result = 0x420000
                    elif address == 0xDA218:
                        instance.mem_write(first, bytes(instance.mem_read(second, third)))
                    elif address == 0xDA320:
                        instance.mem_write(first, bytes([second & 255]) * third)
                    elif address == 0xDA310:
                        result = int(bytes(instance.mem_read(first, third)) != bytes(instance.mem_read(second, third)))
                    elif address == 0x75FDC:
                        length = instance.reg_read(UC_ARM_REG_R3)
                        stack = instance.reg_read(UC_ARM_REG_SP)
                        serial.append((first, second, bytes(instance.mem_read(third, length)),
                                       struct.unpack("<III", instance.mem_read(stack, 12))))
                        events.append("serial")
                    elif address == 0x738EC:
                        events.append(("delay_ms", first))
                    elif address == 0x7D628:
                        events.append(bytes(instance.mem_read(first, 64)).split(b"\0", 1)[0].decode())
                    elif address == 0x7E4C0:
                        self.assertEqual(second, 0x9331D)
                        events.append("deferred_cleanup")
                    elif address not in (0xB2888, 0x7DAAC, 0x7DA44, 0xB2818, 0xB3BE0, 0xB3964):
                        return
                    instance.reg_write(UC_ARM_REG_R0, result)
                    instance.reg_write(UC_ARM_REG_PC, instance.reg_read(UC_ARM_REG_LR))

                emulator.hook_add(UC_HOOK_CODE, boundary)
                emulator.emu_start(0x747F1, 0x100000, count=5000)
                self.assertEqual(emulator.reg_read(UC_ARM_REG_PC), 0x100000)
                self.assertEqual(emulator.reg_read(UC_ARM_REG_R0), 0)
                self.assertEqual(serial, [
                    (3, 0x0B, struct.pack(">I", total - len(block)) + block, (5000, 0, 3)),
                    (2, 0x0B, struct.pack(">I", total), (0, 0, 0)),
                ])
                self.assertEqual(events, ["serial", "serial", ("delay_ms", 3000), "gfw.evt.mcu.ota.end"])
                self.assertEqual(struct.unpack("<I", emulator.mem_read(0x40471C, 4))[0], 1)

                emulator.mem_write(0x405A30, struct.pack("<I", 0x413000))
                emulator.mem_write(0x4131D0, struct.pack("<I", 0x414000))
                emulator.mem_write(0x415000, b"A" * 32)
                emulator.mem_write(0x43F01C, (b"A" if hmac_matches else b"B") * 32)
                emulator.reg_write(UC_ARM_REG_R5, 0x405A28)
                emulator.reg_write(UC_ARM_REG_R6, 0)
                emulator.reg_write(UC_ARM_REG_R7, 0x415000)
                emulator.emu_start(0x9429B, 0x942EA, count=1000)
                self.assertEqual(emulator.reg_read(UC_ARM_REG_PC), 0x942EA)
                result = emulator.reg_read(UC_ARM_REG_R6)
                self.assertEqual(result, 0xFFFFE6FE if hmac_matches else 0xFFFFFFFE)
                self.assertEqual(events[4:], ["ota.finished", "deferred_cleanup"] if hmac_matches else ["ota.failed"])

                emulator.reg_write(UC_ARM_REG_R0, result)
                emulator.reg_write(UC_ARM_REG_R4, 0x416000)
                emulator.emu_start(0xB4D8D, 0xB454C, count=100)
                self.assertEqual(emulator.reg_read(UC_ARM_REG_PC), 0xB454C)
                self.assertEqual(emulator.reg_read(UC_ARM_REG_R1), 0x1C if hmac_matches else 0x1B)
                self.assertEqual(emulator.reg_read(UC_ARM_REG_R2), 0 if hmac_matches else 1)
                self.assertEqual(struct.unpack("<I", emulator.mem_read(0x43F000, 4))[0], 0 if hmac_matches else 20)
                if hmac_matches:
                    self.assertEqual(emulator.reg_read(UC_ARM_REG_R3), 0)

    def test_serial_start_failure_prevents_download(self):
        serial_requests, downloads = self.parse_request(9, route_mcu=True, serial_result=-1)
        self.assertEqual(len(serial_requests), 1)
        self.assertEqual(downloads, [])

    def test_actual_hmac_routine(self):
        emulator = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        emulator.mem_map(0x10000, 0x100000)
        emulator.mem_write(0x10000, self.image)
        emulator.mem_map(0x400000, 0x40000)
        key = b"S" * 16
        message = hashlib.sha256(b"offline reference check").hexdigest().upper().encode()
        emulator.mem_write(0x410000, key)
        emulator.mem_write(0x411000, message)
        emulator.mem_write(0x43F000, struct.pack("<I", 0x412000))
        emulator.reg_write(UC_ARM_REG_SP, 0x43F000)
        emulator.reg_write(UC_ARM_REG_LR, 0x100001)
        for register, value in ((UC_ARM_REG_R0, 0x410000), (UC_ARM_REG_R1, len(key)),
                                (UC_ARM_REG_R2, 0x411000), (UC_ARM_REG_R3, len(message))):
            emulator.reg_write(register, value)
        allocations = []

        def allocate(instance, address, size, user_data):
            if address == 0x446A8:
                requested = instance.reg_read(UC_ARM_REG_R0)
                self.assertLessEqual(requested, 0x100)
                pointer = 0x420000 + len(allocations) * 0x100
                allocations.append(pointer)
                instance.reg_write(UC_ARM_REG_R0, pointer)
            elif address == 0x446B0:
                self.assertIn(instance.reg_read(UC_ARM_REG_R0), allocations)
            elif address == 0xAA840:
                pointer = instance.reg_read(UC_ARM_REG_R0)
                length = instance.reg_read(UC_ARM_REG_R1)
                instance.mem_write(pointer, bytes(length))
            else:
                return
            instance.reg_write(UC_ARM_REG_PC, instance.reg_read(UC_ARM_REG_LR))

        emulator.hook_add(UC_HOOK_CODE, allocate)
        emulator.emu_start(0xB6FF1, 0x100000, count=1000000)
        self.assertEqual(emulator.reg_read(UC_ARM_REG_PC), 0x100000)
        self.assertEqual(emulator.reg_read(UC_ARM_REG_R0), 0)
        self.assertEqual(bytes(emulator.mem_read(0x412000, 32)), hmac.digest(key, message, "sha256"))

    def test_file_hmac_uses_activation_sec_key(self):
        emulator = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        emulator.mem_map(0x10000, 0x100000)
        emulator.mem_write(0x10000, self.image)
        emulator.mem_map(0x400000, 0x40000)
        emulator.reg_write(UC_ARM_REG_SP, 0x43F000)
        from unicorn.arm_const import UC_ARM_REG_R4

        emulator.reg_write(UC_ARM_REG_R4, 0x405C18)
        emulator.mem_write(0x43F00C, struct.pack("<II", 0x410000, 0x410100))
        emulator.mem_write(0x410010, struct.pack("<I", 0x411000))
        emulator.mem_write(0x410110, struct.pack("<I", 0x411100))
        emulator.mem_write(0x411000, b"S" * 16 + b"\0")
        emulator.mem_write(0x411100, b"L" * 16 + b"\0")
        emulator.emu_start(0x9D2CD, 0x9D2E4, count=10000)
        self.assertEqual(emulator.reg_read(UC_ARM_REG_PC), 0x9D2E4)
        self.assertEqual(bytes(emulator.mem_read(0x406088, 16)), b"S" * 16)

        digest = hashlib.sha256(b"offline reference check").digest()

        def finalize(instance, address, size, user_data):
            if address == 0xB6E06:
                instance.mem_write(instance.reg_read(UC_ARM_REG_R1), digest)
            elif address != 0xB6DEE:
                return
            instance.reg_write(UC_ARM_REG_R0, 0)
            instance.reg_write(UC_ARM_REG_PC, instance.reg_read(UC_ARM_REG_LR))

        emulator.hook_add(UC_HOOK_CODE, finalize)
        emulator.emu_start(0x941EF, 0xB6FF0, count=10000)
        self.assertEqual(emulator.reg_read(UC_ARM_REG_PC), 0xB6FF0)
        self.assertEqual(emulator.reg_read(UC_ARM_REG_R0), 0x406088)
        self.assertEqual(emulator.reg_read(UC_ARM_REG_R1), 16)
        self.assertEqual(emulator.reg_read(UC_ARM_REG_R3), 64)
        pointer = emulator.reg_read(UC_ARM_REG_R2)
        self.assertEqual(bytes(emulator.mem_read(pointer, 64)), digest.hex().upper().encode())

    def test_module_and_mcu_channels_forwarded(self):
        for channel in (0, 9):
            with self.subTest(channel=channel):
                result, requests = self.parse_request(channel)
                self.assertEqual(result, 0)
                self.assertEqual(len(requests), 1)
                request = requests[0]
                self.assertEqual(request[0], channel)
                self.assertEqual(request[1], 2)
                self.assertEqual(struct.unpack_from("<I", request, 0x110)[0], 111200)
                self.assertEqual(request[0x114:0x154], b"A" * 64)
                self.assertEqual(request[0x102:0x108], b"1.5.3\0")

    def test_required_fields_rejected_before_dispatch(self):
        for name in ("otaChannel", "otaVersion", "fileHmac", "isDiffOta", "otaFileLen"):
            with self.subTest(missing=name):
                result, requests = self.parse_request(9, missing=name)
                self.assertEqual(result, 0xFFFFFFFE)
                self.assertEqual(requests, [])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Offline execution checks for a pinned public Tuya module reference")
    parser.add_argument("reference", type=Path)
    arguments = parser.parse_args()
    REFERENCE_PATH = arguments.reference
    unittest.main(argv=[__file__], verbosity=2)