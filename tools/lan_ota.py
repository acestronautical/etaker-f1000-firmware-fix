"""Local-network (Tuya LAN 3.5) MCU firmware upload and status reads for the ETaker F1000 Pro."""
import hashlib
import hmac
import json
import time

import tinytuya
from tinytuya.core.exceptions import DecodeError
from tinytuya.core.message_helper import TuyaMessage, pack_message, parse_header, unpack_message


PRODUCT_ID = "nejtlvjr9895c28s"
MODEL = "F1000pro v2"
WIFI_VERSION = "2.1.0"
STOCK_VERSIONS = ("1.5.3",)
PROJECT_VERSIONS = ("1.5.4", "1.5.5")
START, DATA, FINISH = 0x1A, 0x1B, 0x1C
QUERY, REFRESH = 0x10, 0x12


class OtaError(Exception):
    pass


def validate_credentials(credentials):
    if credentials.get("product_id") != PRODUCT_ID:
        raise OtaError("This charger is not a supported ETaker F1000 Pro")
    if not isinstance(credentials.get("device_id"), str) or not credentials["device_id"]:
        raise OtaError("Missing device ID")
    for name in ("local_key", "sec_key"):
        value = credentials.get(name)
        if not isinstance(value, str) or len(value) != 16 or not value.isascii():
            raise OtaError("Missing or invalid device key")
    return credentials


def metadata(image, sec_key, version):
    if len(version) != 5 or version.count(".") != 2:
        raise OtaError("Unsupported MCU version string")
    digest = hashlib.sha256(image).hexdigest().upper().encode("ascii")
    return {"otaChannel": 9, "otaFileLen": len(image), "otaVersion": version,
            "fileHmac": hmac.new(sec_key.encode("ascii"), digest, hashlib.sha256).hexdigest().upper(),
            "isDiffOta": 0}


def json_payload(frame):
    payload = frame.payload
    if payload.startswith(b"3.5" + bytes(12)):
        payload = payload[15:]
    try:
        result = json.loads(payload)
    except (ValueError, UnicodeError):
        raise OtaError("Invalid JSON response") from None
    if not isinstance(result, dict):
        raise OtaError("Expected a JSON object response")
    return result


class Connection:
    def __init__(self, credentials, host):
        self.device = tinytuya.Device(
            credentials["device_id"], host, credentials["local_key"], version=3.5,
            connection_timeout=10, connection_retry_limit=1,
            connection_retry_delay=0, send_retry_limit=0)
        self.device.set_socketPersistent(True)
        self.socket = None
        self.key = None
        self.sequence = 1

    def connect(self):
        if self.device._get_socket(False) is not True:
            raise OtaError("Could not connect to the charger on the local network")
        self.socket = self.device.socket
        self.key = self.device.local_key
        self.sequence = self.device.seqno

    def close(self):
        self.device.close()

    def send(self, command, payload, sequence=None):
        selected = self.sequence if sequence is None else sequence
        if not 0 <= selected < 0xFFFFFFFF:
            raise OtaError("Invalid outbound sequence")
        frame = TuyaMessage(selected, command, None, payload, 0, True, 0x6699, True)
        self.socket.settimeout(10)
        self.socket.sendall(pack_message(frame, hmac_key=self.key))
        self.sequence = max(self.sequence, selected + 1)

    def receive(self, deadline):
        def exact(length):
            result = bytearray()
            while len(result) < length:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise OtaError("Charger response timed out")
                self.socket.settimeout(remaining)
                block = self.socket.recv(length - len(result))
                if not block:
                    raise OtaError("Charger closed the connection")
                result.extend(block)
            return bytes(result)

        header_bytes = exact(18)
        if header_bytes[:4] != b"\x00\x00\x66\x99":
            raise OtaError("Unexpected LAN frame format")
        try:
            header = parse_header(header_bytes)
        except DecodeError:
            raise OtaError("Invalid inbound frame header") from None
        if not 32 <= header.length <= 8192:
            raise OtaError("Invalid inbound frame length")
        packet = header_bytes + exact(header.total_length - 18)
        if packet[-4:] != b"\x00\x00\x99\x66":
            raise OtaError("Invalid LAN frame trailer")
        try:
            frame = unpack_message(packet, hmac_key=self.key, header=header, no_retcode=False)
        except (DecodeError, ValueError):
            raise OtaError("Invalid encrypted LAN frame") from None
        if not frame.crc_good:
            raise OtaError("LAN frame authentication failed")
        if frame.retcode != 0:
            raise OtaError(f"Charger returned an error for command 0x{frame.cmd:02x}")
        return frame


def read_status(connection, timeout=15, fresh_after=None):
    """Return datapoints once model and version are known.

    The module answers queries from its cache. With fresh_after (a set of DP130 values already
    seen), wait for a DP130 report not in that set, asking the charger to refresh once.
    """
    connection.send(QUERY, b"{}")
    deadline = time.monotonic() + timeout
    dps = {}
    refreshed = False
    for _ in range(512):
        frame = connection.receive(deadline)
        if frame.cmd not in (8, QUERY) or not frame.payload:
            continue
        report = json_payload(frame)
        if not isinstance(report.get("dps"), dict):
            continue
        dps.update(report["dps"])
        if not {"130", "132"}.issubset(dps):
            continue
        if fresh_after is None or dps["130"] not in fresh_after:
            return dps
        if not refreshed:
            refreshed = True
            connection.send(REFRESH, b'{"dpId":[130]}')
    raise OtaError("No fresh status report received")


def check_preflight(dps):
    """Allow stock 1.5.3, or this project's own diagnostic builds (D4 model string)."""
    model, version = dps.get("130"), dps.get("132")
    if dps.get("131") != WIFI_VERSION:
        raise OtaError("Charger Wi-Fi module version is not one this tool supports")
    if model == MODEL and version in STOCK_VERSIONS:
        return
    if isinstance(model, str) and model.startswith("D4:") and version in PROJECT_VERSIONS:
        return
    raise OtaError(f"Charger reports firmware {version}; this tool only upgrades stock 1.5.3")


def request_number(value):
    if type(value) is int:
        return value
    if isinstance(value, str) and value.isascii() and value.isdecimal() and len(value) <= 10:
        return int(value)
    raise OtaError("Invalid chunk request number")


def transfer(connection, image, sec_key, version, emit=print):
    """Send one OTA start and every chunk the charger asks for. Never retries."""
    sent = 0
    started = time.monotonic()
    connection.send(START, json.dumps(metadata(image, sec_key, version), separators=(",", ":")).encode())
    response_deadline = time.monotonic() + 30
    last_progress = 0
    for _ in range(10000):
        frame = connection.receive(min(response_deadline, started + 600))
        if frame.cmd == FINISH:
            if sent != len(image):
                raise OtaError("Charger ended the upload before all bytes were sent")
            return
        if frame.cmd not in (START, DATA):
            if frame.cmd in (8, 9, QUERY):
                continue
            raise OtaError("Unexpected command during upload")
        if not frame.payload:
            continue
        request = json_payload(frame)
        if not request:
            continue
        if "file_offset" not in request or "data_block_len" not in request:
            raise OtaError("Upload response did not request an image block")
        offset = request_number(request["file_offset"])
        length = request_number(request["data_block_len"])
        if offset != sent or not 1 <= length <= 65536 or offset + length > len(image):
            raise OtaError("Invalid, repeated, or out-of-order chunk request; stopping")
        connection.send(DATA, image[offset:offset + length], sequence=frame.seqno + 1)
        sent += length
        response_deadline = time.monotonic() + 30
        if sent - last_progress >= 16384 or sent == len(image):
            emit(f"  sent {sent * 100 // len(image)}% ({sent}/{len(image)} bytes)", flush=True)
            last_progress = sent
    raise OtaError("Too many responses; stopping without retry")
