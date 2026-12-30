#!/usr/bin/env python3
"""Unit tests for Android Boot Image v4 GKI repacker."""
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from repack_gki_boot_v4 import PAGE_SIZE, repack_boot_v4


def make_stock_boot_v4(kernel_size: int = 8192, ramdisk_size: int = 0, sig_size: int = 16384) -> bytes:
    hdr = bytearray(PAGE_SIZE)
    struct.pack_into("<8sIIII", hdr, 0, b"ANDROID!", kernel_size, ramdisk_size, 0x22000168, 1584)
    struct.pack_into("<I", hdr, 40, 4)
    cmdline = b"console=ttyMSM0,115200n8"
    hdr[44 : 44 + len(cmdline)] = cmdline
    struct.pack_into("<I", hdr, 1580, sig_size)
    return bytes(hdr) + (b"\xAA" * kernel_size) + b"AVBf"


def make_arm64_image(size: int = 5000, hdr_image_size: int | None = None) -> bytes:
    buf = bytearray(size)
    buf[0:2] = b"MZ"
    struct.pack_into("<QQQ", buf, 8, 0, size if hdr_image_size is None else hdr_image_size, 0xA)
    buf[0x38:0x3C] = b"ARMd"
    return bytes(buf)


class RepackGkiBootV4Tests(unittest.TestCase):
    def test_repack_preserves_header_and_clears_signature(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            stock = base / "boot_b.img"
            image = base / "Image"
            out = base / "umbrella-test-boot.img"
            stock.write_bytes(make_stock_boot_v4())
            image.write_bytes(make_arm64_image(5000))

            info = repack_boot_v4(stock, image, out)
            self.assertEqual(info["new_kernel_size"], 5000)
            self.assertEqual(info["output_size"], PAGE_SIZE + 8192)

            out_bytes = out.read_bytes()
            magic, ksize, rsize, osv, hdr_size = struct.unpack_from("<8sIIII", out_bytes, 0)
            sig_size = struct.unpack_from("<I", out_bytes, 1580)[0]
            self.assertEqual(magic, b"ANDROID!")
            self.assertEqual(ksize, 5000)
            self.assertEqual(rsize, 0)
            self.assertEqual(osv, 0x22000168)
            self.assertEqual(hdr_size, 1584)
            self.assertEqual(sig_size, 0)
            self.assertTrue(out_bytes[44:].startswith(b"console=ttyMSM0,115200n8\x00"))
            self.assertEqual(out_bytes[PAGE_SIZE + 0x38 : PAGE_SIZE + 0x3C], b"ARMd")

    def test_rejects_non_arm64_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            stock = base / "boot_b.img"
            bad_img = base / "Image.lz4"
            out = base / "out.img"
            stock.write_bytes(make_stock_boot_v4())
            bad_img.write_bytes(b"\x02\x21\x4c\x18" + b"\x00" * 100)
            with self.assertRaises(ValueError):
                repack_boot_v4(stock, bad_img, out)

    def test_rejects_oversized_abl_hdr_image_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            stock = base / "boot_b.img"
            oversized = base / "Image"
            out = base / "out.img"
            stock.write_bytes(make_stock_boot_v4())
            oversized.write_bytes(make_arm64_image(5000, hdr_image_size=37 * 1024 * 1024))
            with self.assertRaisesRegex(ValueError, "Qualcomm ABL limit"):
                repack_boot_v4(stock, oversized, out)
            self.assertFalse(out.exists())

    def test_rejects_boot_partition_overflow(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            stock = base / "boot_b.img"
            image = base / "Image"
            out = base / "out.img"
            stock.write_bytes(make_stock_boot_v4())
            image.write_bytes(make_arm64_image(2 * 1024 * 1024))
            with self.assertRaisesRegex(ValueError, "boot partition limit"):
                repack_boot_v4(stock, image, out, max_boot_mib=1.0)
            self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
