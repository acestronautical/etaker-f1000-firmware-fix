import argparse
import hashlib
from pathlib import Path
import re
import struct

from capstone import CS_ARCH_ARM, CS_MODE_MCLASS, CS_MODE_THUMB, Cs
from capstone.arm import ARM_OP_IMM, ARM_OP_MEM, ARM_REG_PC


ROOT = Path(__file__).resolve().parent.parent
IMAGE_NAME = "F1000-Pro-MCU-1.5.3.bin"
IMAGE = next((path for path in (ROOT / "firmware" / IMAGE_NAME, ROOT / "private" / IMAGE_NAME) if path.exists()),
             ROOT / "firmware" / IMAGE_NAME)
SHA256 = "678ee3c57a9a4f7ffe3fe29d1170f06aad4cb4a7876f58609b2984a5f90b6201"
HEADER_SIZE = 192
BASE = 0x08008000


def crc32_mpeg2(data):
    checksum = 0xffffffff
    for value in data:
        checksum ^= value << 24
        for bit_index in range(8):
            checksum = ((checksum << 1) ^ (0x04c11db7 if checksum & 0x80000000 else 0)) & 0xffffffff
    return checksum


class Firmware:
    def __init__(self):
        self.raw = IMAGE.read_bytes()
        if hashlib.sha256(self.raw).hexdigest() != SHA256:
            raise ValueError("Firmware hash mismatch")
        self.body = self.raw[HEADER_SIZE:]
        header_checksum, _, base, size = struct.unpack_from("<4I", self.raw)
        if (base, size) != (BASE, len(self.body)) or crc32_mpeg2(self.raw[4:HEADER_SIZE]) != header_checksum:
            raise ValueError("Unexpected image layout")
        self.decoder = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
        self.decoder.detail = True

    def word(self, address):
        offset = address - BASE
        if offset < 0 or offset + 4 > len(self.body):
            raise ValueError("Address outside firmware")
        return struct.unpack_from("<I", self.body, offset)[0]

    def decode(self, start, length, *, scan=False):
        start &= ~1
        offset = start - BASE
        if offset < 0 or length < 1 or offset + length > len(self.body):
            raise ValueError("Disassembly range outside firmware")
        self.decoder.skipdata = scan
        return self.decoder.disasm(self.body[offset:offset + length], start)

    def literal(self, instruction):
        if instruction.id and instruction.mnemonic in ("ldr", "ldr.w"):
            operands = instruction.operands
            if len(operands) == 2 and operands[1].type == ARM_OP_MEM and operands[1].mem.base == ARM_REG_PC:
                address = ((instruction.address + 4) & ~3) + operands[1].mem.disp
                if BASE <= address <= BASE + len(self.body) - 4:
                    return address, self.word(address)
        return None

    def paired_constant(self, previous, instruction):
        if (previous is not None and previous.id and instruction.id
                and previous.address + previous.size == instruction.address
                and previous.mnemonic in ("movw", "mov", "mov.w", "movs")
                and instruction.mnemonic == "movt"
                and len(previous.operands) == len(instruction.operands) == 2
                and previous.operands[0].reg == instruction.operands[0].reg
                and previous.operands[1].type == instruction.operands[1].type == ARM_OP_IMM):
            return (instruction.operands[1].imm << 16) | (previous.operands[1].imm & 0xffff)
        return None

    def format(self, instruction, constant=None):
        line = f"{instruction.address:08x}: {instruction.bytes.hex():10} {instruction.mnemonic:8} {instruction.op_str}"
        literal = self.literal(instruction)
        if literal:
            line += f" ; [{literal[0]:08x}] = {literal[1]:08x}"
        if constant is not None:
            line += f" ; paired constant = {constant:08x}"
        return line


def main():
    parser = argparse.ArgumentParser(description="Read-only, hash-pinned Cortex-M firmware inspection. Scans are heuristic, not a control-flow graph.")
    parser.add_argument("--start", type=lambda value: int(value, 0), nargs="*")
    parser.add_argument("--length", type=lambda value: int(value, 0), default=128)
    parser.add_argument("--references", type=lambda value: int(value, 0))
    parser.add_argument("--match", help="Regex over linear-scan instructions; code/data ambiguity remains")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--dp-table", action="store_true", help="Decode the verified 101..135 TBB dispatcher")
    args = parser.parse_args()
    firmware = Firmware()
    reset = firmware.word(BASE + 4) & ~1
    print(f"SHA256 {SHA256}; base={BASE:#x}; header={HEADER_SIZE}; body={len(firmware.body)}; reset={reset:#x}")
    print(f"Header checksum field={struct.unpack_from('<I', firmware.raw, 16)[0]:08x}; body CRC32/MPEG-2={crc32_mpeg2(firmware.body):08x}")
    if args.self_test:
        assert len(firmware.raw) == 109360
        assert firmware.word(BASE) == 0x20008140
        instructions = list(firmware.decode(reset, 32))
        assert instructions and sum(instruction.size for instruction in instructions) == 32
        pair = list(firmware.decode(0x08013954, 8))
        assert firmware.paired_constant(*pair) == 0x20003158
        assert firmware.body[0x0801359c - BASE:0x080135a0 - BASE] == bytes.fromhex("dfe801f0")
        assert crc32_mpeg2(b"123456789") == 0x0376e6e7
        assert crc32_mpeg2(firmware.body) == struct.unpack_from("<I", firmware.raw, 16)[0]
        assert crc32_mpeg2(firmware.raw[4:HEADER_SIZE]) == struct.unpack_from("<I", firmware.raw)[0]
        assert hashlib.sha256(IMAGE.read_bytes()).hexdigest() == SHA256
        print("PASS: pinned image, header/body boundary, reset decode and unchanged source")
        return
    if args.dp_table:
        table = 0x080135a0
        for index, value in enumerate(firmware.body[table - BASE:table - BASE + 35]):
            target = table + 2 * value
            print(f"DP {101 + index}: case {target:08x}")
            for instruction in firmware.decode(target, 16):
                print("  " + firmware.format(instruction))
        return
    if args.references is not None or args.match:
        target = args.references
        if target is not None:
            for offset in range(0, len(firmware.body) - 3, 4):
                if struct.unpack_from("<I", firmware.body, offset)[0] in (target, target | 1):
                    print(f"Pointer word at {BASE + offset:08x}")
        pattern = re.compile(args.match) if args.match else None
        previous = None
        for instruction in firmware.decode(reset, BASE + len(firmware.body) - reset, scan=True):
            constant = firmware.paired_constant(previous, instruction)
            previous = instruction
            if not instruction.id:
                continue
            literal = firmware.literal(instruction)
            immediate = any(operand.type == ARM_OP_IMM and operand.imm in (target, (target | 1) if target is not None else None)
                            for operand in instruction.operands) if target is not None else False
            if (constant is not None and target is not None and constant in (target, target | 1)) or (literal and literal[1] in (target, (target | 1) if target is not None else None)) or immediate or (pattern and pattern.search(instruction.mnemonic + " " + instruction.op_str)):
                print(firmware.format(instruction, constant))
        return
    for start in args.start or [reset]:
        previous = None
        for instruction in firmware.decode(start, args.length):
            print(firmware.format(instruction, firmware.paired_constant(previous, instruction)))
            previous = instruction


if __name__ == "__main__":
    main()