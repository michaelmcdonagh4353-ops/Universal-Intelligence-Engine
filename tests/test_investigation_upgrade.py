import json
import pathlib
import struct
import sys
import tempfile
import unittest
import zlib
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/universal-intelligence-engine/scripts"))
import desktop
import investigate


class Integration(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path = pathlib.Path(d.name) / "sample"

    def test_png(self):
        payload = b"IHDR" + struct.pack(">IIBBBBB", 8, 9, 8, 2, 0, 0, 0)
        data = bytes.fromhex("89504e470d0a1a0a0000000d") + payload + struct.pack(">I", zlib.crc32(payload))
        self.path.write_bytes(data)
        result = json.loads(desktop.render(self.path))["analyses"]["rea_header"]
        self.assertEqual(result["result"], {"ok": True, "value": {"width": 8, "height": 9}})
        self.path.write_bytes(data[:-1])
        self.assertFalse(investigate.investigate(self.path, use_rea=True)["analyses"]["rea_header"]["result"]["ok"])
        self.assertNotIn("rea_header", investigate.investigate(self.path)["analyses"])
        with patch("investigate.shutil.which", return_value=None):
            self.assertFalse(investigate.investigate(self.path, use_rea=True)["analyses"]["rea_header"]["available"])

    def test_elf(self):
        data = bytearray(64)
        data[:8] = bytes.fromhex("7f454c4602010103")
        struct.pack_into("<HHI", data, 16, 2, 62, 1)
        struct.pack_into("<H", data, 52, 64)
        self.path.write_bytes(data)
        report = investigate.investigate(self.path, use_rea=True)
        self.assertEqual(report["analyses"]["rea_header"]["result"]["value"]["osAbi"], 3)

    def test_wasm(self):
        header = bytes.fromhex("0061736d01000000")
        self.path.write_bytes(header + bytes.fromhex("0c01000a01000b0100"))
        result = investigate.investigate(self.path)["analyses"]["wasm_sections"]
        self.assertEqual(result["section_order_warnings"], 0)
        self.path.write_bytes(header + bytes.fromhex("0a7f"))
        self.assertFalse(investigate.investigate(self.path)["analyses"]["wasm_sections"]["available"])


if __name__ == "__main__":
    unittest.main()
