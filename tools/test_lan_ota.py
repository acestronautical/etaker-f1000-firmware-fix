import hashlib
import hmac
import json
import time
import unittest
from unittest.mock import Mock, patch

import lan_ota as ota
from tinytuya.core.crypto_helper import AESCipher


CREDENTIALS = {"device_id": "testdevice0000000000", "uuid": "testuuid", "product_id": ota.PRODUCT_ID,
               "local_key": "L" * 16, "sec_key": "S" * 16}


class LanOtaTests(unittest.TestCase):
    def frame(self, command, payload=b"", sequence=7):
        return ota.TuyaMessage(sequence, command, 0, payload, 0, True, 0x6699, True)

    def request(self, offset, length):
        return self.frame(ota.DATA, json.dumps({"file_offset": str(offset), "data_block_len": str(length)}).encode())

    def test_metadata(self):
        image = b"test image"
        result = ota.metadata(image, "S" * 16, "1.5.6")
        self.assertEqual((result["otaChannel"], result["otaFileLen"], result["otaVersion"]), (9, len(image), "1.5.6"))
        expected = hmac.digest(b"S" * 16, hashlib.sha256(image).hexdigest().upper().encode(), "sha256").hex().upper()
        self.assertEqual(result["fileHmac"], expected)

    def test_credentials_require_supported_product_and_keys(self):
        self.assertIs(ota.validate_credentials(dict(CREDENTIALS)).__class__, dict)
        for field, value in (("product_id", "other"), ("local_key", "short"), ("sec_key", None), ("device_id", "")):
            with self.subTest(field=field), self.assertRaises(ota.OtaError):
                ota.validate_credentials({**CREDENTIALS, field: value})

    def test_transfer_is_device_driven(self):
        connection = Mock()
        connection.receive.side_effect = [self.request(0, 3), self.frame(8), self.request(3, 2), self.frame(ota.FINISH)]
        ota.transfer(connection, b"abcde", "S" * 16, "1.5.6", emit=Mock())
        sent = connection.send.call_args_list
        self.assertEqual([call.args[0] for call in sent], [ota.START, ota.DATA, ota.DATA])
        self.assertEqual((sent[1].args[1], sent[2].args[1]), (b"abc", b"de"))
        self.assertEqual(sent[1].kwargs, {"sequence": 8})

    def test_bad_requests_stop_before_data(self):
        for offset, length in ((1, 2), (0, 0), (-1, 1), (0, 6), (0, 65537), (True, 1), (0, 1.5)):
            with self.subTest(offset=offset, length=length):
                connection = Mock()
                connection.receive.return_value = self.frame(ota.DATA, json.dumps({"file_offset": offset, "data_block_len": length}).encode())
                with self.assertRaises(ota.OtaError):
                    ota.transfer(connection, b"abcde", "S" * 16, "1.5.6", emit=Mock())
                self.assertEqual(connection.send.call_count, 1)

    def test_premature_finish_duplicate_and_timeout_never_retry(self):
        for replies in ([self.frame(ota.FINISH)], [self.request(0, 2), self.request(0, 2)], ota.OtaError("timeout")):
            connection = Mock()
            connection.receive.side_effect = replies
            with self.assertRaises(ota.OtaError):
                ota.transfer(connection, b"abcde", "S" * 16, "1.5.6", emit=Mock())
            self.assertEqual([call.args[0] for call in connection.send.call_args_list].count(ota.START), 1)

    def test_raw_frame_roundtrip_and_corruption(self):
        key = b"K" * 16
        writer = object.__new__(ota.Connection)
        writer.socket, writer.key, writer.sequence = Mock(), key, 3
        writer.send(ota.DATA, b"\0\xffRAW")
        decoded = ota.unpack_message(writer.socket.sendall.call_args.args[0], hmac_key=key, no_retcode=True)
        self.assertEqual(decoded.payload, b"\0\xffRAW")
        response = ota.pack_message(self.frame(ota.DATA, b'{"a":1}'), hmac_key=key)
        for damage in (None, "tag", "trailer", "truncated", "length", "retcode"):
            with self.subTest(damage=damage):
                data = bytearray(response if damage != "retcode" else
                                 ota.pack_message(self.frame(ota.START)._replace(retcode=1), hmac_key=key))
                if damage == "tag": data[-5] ^= 1
                if damage == "trailer": data[-1] ^= 1
                if damage == "truncated": data = data[:-2]
                if damage == "length": data[14:18] = (9000).to_bytes(4, "big")
                reader = object.__new__(ota.Connection)
                reader.key, reader.socket = key, Mock()
                def receive(length):
                    block = bytes(data[:min(length, 3)])
                    del data[:len(block)]
                    return block
                reader.socket.recv.side_effect = receive
                if damage is None:
                    self.assertEqual(reader.receive(time.monotonic() + 2).payload, b'{"a":1}')
                else:
                    with self.assertRaises(ota.OtaError):
                        reader.receive(time.monotonic() + 2)

    def test_preflight_only_stock_or_project_builds(self):
        for dps, allowed in (
                ({"130": "F1000pro v2", "131": "2.1.0", "132": "1.5.3"}, True),
                ({"130": "D4:00", "131": "2.1.0", "132": "1.5.5"}, True),
                ({"130": "F1000pro v2", "131": "2.1.0", "132": "1.5.4"}, False),
                ({"130": "F1000pro v2", "131": "2.1.1", "132": "1.5.3"}, False),
                ({"130": "Other", "131": "2.1.0", "132": "1.5.3"}, False)):
            with self.subTest(dps=dps):
                if allowed:
                    ota.check_preflight(dps)
                else:
                    with self.assertRaises(ota.OtaError):
                        ota.check_preflight(dps)

    def test_read_status_merges_partial_reports_and_waits_for_fresh(self):
        connection = Mock()
        connection.receive.side_effect = [
            self.frame(8, b'{"dps":{"130":"F1000pro v2"}}'),
            self.frame(0x10, b'{"dps":{"131":"2.1.0","132":"1.5.3"}}')]
        self.assertEqual(ota.read_status(connection)["132"], "1.5.3")
        connection = Mock()
        connection.receive.side_effect = [
            self.frame(0x10, b'{"dps":{"130":"D4:old","132":"1.5.6"}}'),
            self.frame(ota.REFRESH),
            self.frame(8, b'{"dps":{"130":"D4:new"}}')]
        self.assertEqual(ota.read_status(connection, fresh_after={"D4:old"})["130"], "D4:new")
        self.assertEqual([call.args[0] for call in connection.send.call_args_list], [ota.QUERY, ota.REFRESH])

    def test_full_authenticated_wire_session(self):
        image = b"abcde"
        test = self

        class DeviceSocket:
            def __init__(self):
                self.key = b"L" * 16
                self.remote_nonce = b"R" * 16
                self.local_nonce = None
                self.pending = bytearray()
                self.received = bytearray()
                self.commands = []
                self.closed = False

            def setsockopt(self, *args):
                pass

            def settimeout(self, value):
                pass

            def connect(self, address):
                test.assertEqual(address, ("192.0.2.10", 6668))

            def close(self):
                self.closed = True

            def recv(self, length):
                result = bytes(self.pending[:min(length, 7)])
                del self.pending[:len(result)]
                return result

            def sendall(self, packet):
                frame = ota.unpack_message(packet, hmac_key=self.key, no_retcode=True)
                test.assertTrue(frame.crc_good)
                self.commands.append(frame.cmd)
                if frame.cmd == 3:
                    self.local_nonce = frame.payload
                    response = test.frame(4, self.remote_nonce + hmac.digest(self.key, self.local_nonce, "sha256"))
                elif frame.cmd == 5:
                    test.assertEqual(frame.payload, hmac.digest(self.key, self.remote_nonce, "sha256"))
                    mixed = bytes(left ^ right for left, right in zip(self.local_nonce, self.remote_nonce))
                    self.key = AESCipher(self.key).encrypt(mixed, use_base64=False, pad=False, iv=self.local_nonce[:12])[12:28]
                    return
                elif frame.cmd == ota.QUERY:
                    response = test.frame(ota.QUERY, b'{"dps":{"130":"F1000pro v2","131":"2.1.0","132":"1.5.3"}}')
                elif frame.cmd == ota.START:
                    test.assertEqual(json.loads(frame.payload), ota.metadata(image, CREDENTIALS["sec_key"], "1.5.6"))
                    response = test.request(0, 3)._replace(cmd=ota.START)
                elif frame.cmd == ota.DATA:
                    self.received.extend(frame.payload)
                    response = test.request(3, 2) if len(self.received) == 3 else test.frame(ota.FINISH)
                else:
                    test.fail("Unexpected transmitted command")
                self.pending.extend(ota.pack_message(response, hmac_key=self.key))

        server = DeviceSocket()
        with patch("socket.socket", return_value=server):
            connection = ota.Connection(CREDENTIALS, "192.0.2.10")
            try:
                connection.connect()
                ota.check_preflight(ota.read_status(connection))
                ota.transfer(connection, image, CREDENTIALS["sec_key"], "1.5.6", emit=Mock())
            finally:
                connection.close()
        self.assertEqual(bytes(server.received), image)
        self.assertEqual(server.commands, [3, 5, ota.QUERY, ota.START, ota.DATA, ota.DATA])
        self.assertTrue(server.closed)


if __name__ == "__main__":
    unittest.main()
