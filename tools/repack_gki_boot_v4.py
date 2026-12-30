#!/usr/bin/env python3
"""Repack an Android Boot Image v4 (GKI, ramdisk_size=0) with a replacement ARM64 kernel Image.

Preserves os_version, header_size, and cmdline from the stock boot.img, replaces the kernel
payload with the verified ARM64 Image, clears stale boot signature/AVB footer for unlocked
bootloaders, and pads to 4096-byte page alignment.
"""
import argparse
import hashlib
import struct
import sys
from pathlib import Path

PAGE_SIZE = 4096
BOOT_MAGIC = b"ANDROID!"
ARM64_IMAGE_MAGIC_OFFSET = 0x38
ARM64_IMAGE_MAGIC = b"ARMd"


def align_up(value: int, alignment: int = PAGE_SIZE) -> int:
    return (value + alignment - 1) // alignment * alignment


def repack_boot_v4(
    stock_boot: Path,
    kernel_image: Path,
    output_boot: Path,
    max_abl_mib: float = 36.0,
    max_boot_mib: float = 0.0,
) -> dict:
    stock_size = stock_boot.stat().st_size
    stock_hdr = bytearray(stock_boot.read_bytes()[:PAGE_SIZE])
    if len(stock_hdr) < PAGE_SIZE:
        raise ValueError("Stock boot image is smaller than 4096 bytes")

    magic, old_ksize, rsize, osv, hdr_size = struct.unpack_from("<8sIIII", stock_hdr, 0)
    hdr_ver = struct.unpack_from("<I", stock_hdr, 40)[0]
    if magic != BOOT_MAGIC:
        raise ValueError(f"Invalid boot image magic: {magic!r}")
    if hdr_ver != 4:
        raise ValueError(f"Expected Android Boot Image v4, got v{hdr_ver}")
    if rsize != 0:
        raise ValueError(f"Expected GKI boot.img with ramdisk_size=0, got {rsize}")
    if hdr_size != 1584:
        raise ValueError(f"Unexpected v4 header_size: {hdr_size} (expected 1584)")

    kernel_bytes = kernel_image.read_bytes()
    if len(kernel_bytes) < 64 or kernel_bytes[ARM64_IMAGE_MAGIC_OFFSET : ARM64_IMAGE_MAGIC_OFFSET + 4] != ARM64_IMAGE_MAGIC:
        raise ValueError("Replacement kernel is not an uncompressed ARM64 Image (missing 'ARMd' magic at 0x38)")

    _, hdr_image_size, _ = struct.unpack_from("<QQQ", kernel_bytes, 8)
    max_abl_bytes = int(max_abl_mib * 1024 * 1024)
    if max_abl_mib > 0 and hdr_image_size >= max_abl_bytes:
        raise ValueError(
            f"ARM64 Image hdr_image_size={hdr_image_size / 1048576:.2f} MiB exceeds "
            f"Qualcomm ABL limit (< {max_abl_mib:.1f} MiB); refusing to produce unbootable boot.img"
        )

    # Update kernel_size (offset 8) and clear signature_size (offset 1580)
    struct.pack_into("<I", stock_hdr, 8, len(kernel_bytes))
    struct.pack_into("<I", stock_hdr, 1580, 0)

    padded_kernel = kernel_bytes + (b"\x00" * (align_up(len(kernel_bytes)) - len(kernel_bytes)))
    out_bytes = bytes(stock_hdr) + padded_kernel

    if max_boot_mib > 0 and len(out_bytes) > int(max_boot_mib * 1024 * 1024):
        raise ValueError(
            f"Repacked boot.img ({len(out_bytes) / 1048576:.2f} MiB) exceeds "
            f"boot partition limit ({max_boot_mib:.1f} MiB)"
        )
    if stock_size >= 16 * 1024 * 1024 and len(out_bytes) > stock_size:
        raise ValueError(
            f"Repacked boot.img ({len(out_bytes)} bytes) exceeds "
            f"stock boot partition dump size ({stock_size} bytes)"
        )

    output_boot.write_bytes(out_bytes)

    return {
        "header_version": hdr_ver,
        "os_version": osv,
        "old_kernel_size": old_ksize,
        "new_kernel_size": len(kernel_bytes),
        "hdr_image_size": hdr_image_size,
        "output_size": len(out_bytes),
        "output_sha256": hashlib.sha256(out_bytes).hexdigest(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock-boot", required=True, help="Path to stock boot.img (v4)")
    parser.add_argument("--kernel-image", required=True, help="Path to replacement uncompressed ARM64 Image")
    parser.add_argument("--output", required=True, help="Output path for repacked boot.img")
    parser.add_argument(
        "--max-abl-mib",
        type=float,
        default=36.0,
        help="Reject ARM64 Images with header image_size >= this MiB limit (default: 36.0; 0 disables)",
    )
    parser.add_argument(
        "--max-boot-mib",
        type=float,
        default=0.0,
        help="Optional maximum repacked boot.img size in MiB (default: 0 disables explicit cap; >=16 MiB stock dumps are always bounded)",
    )
    args = parser.parse_args()

    try:
        info = repack_boot_v4(
            Path(args.stock_boot),
            Path(args.kernel_image),
            Path(args.output),
            max_abl_mib=args.max_abl_mib,
            max_boot_mib=args.max_boot_mib,
        )
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(
        f"Repacked GKI boot v{info['header_version']}: "
        f"kernel {info['old_kernel_size']} -> {info['new_kernel_size']} bytes "
        f"(hdr_image_size={info['hdr_image_size'] / 1048576:.2f} MiB), "
        f"output {info['output_size']} bytes (sha256={info['output_sha256'][:16]}...)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
