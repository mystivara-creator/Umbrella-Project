#!/usr/bin/env python3
"""Extract the public X.509 kernel module signing certificate(s) embedded in a stock boot.img or Image.

Pure Python stdlib (works directly in Termux without root on a backed-up stock boot_b.img).
Extracts ONLY public X.509 certificates (never private keys).
"""
import argparse
import base64
import hashlib
import shutil
import struct
import subprocess
import sys
from pathlib import Path


def der_to_pem(der: bytes) -> str:
    b64 = base64.encodebytes(der).decode("ascii").replace("\n", "")
    lines = [b64[i : i + 64] for i in range(0, len(b64), 64)]
    return "-----BEGIN CERTIFICATE-----\n" + "\n".join(lines) + "\n-----END CERTIFICATE-----\n"


def _read_asn1_tlv(data: bytes, offset: int) -> tuple[int, int, int]:
    """Return (tag, value_start, next_offset) for a DER TLV starting at offset."""
    if offset + 2 > len(data):
        raise ValueError("Truncated DER header")
    tag = data[offset]
    first_len = data[offset + 1]
    if first_len < 0x80:
        val_start = offset + 2
        length = first_len
    else:
        nbytes = first_len & 0x7F
        if nbytes == 0 or nbytes > 4 or offset + 2 + nbytes > len(data):
            raise ValueError("Invalid DER length")
        val_start = offset + 2 + nbytes
        length = int.from_bytes(data[offset + 2 : val_start], "big")
    end = val_start + length
    if end > len(data):
        raise ValueError("DER element overflows buffer")
    return tag, val_start, end


def _looks_like_x509_der(der: bytes) -> bool:
    """Strict structural DER validation of Certificate ::= SEQUENCE { tbsCertificate, sigAlg, sigVal }."""
    try:
        tag, pos, end = _read_asn1_tlv(der, 0)
        if tag != 0x30 or end != len(der):
            return False
        t1, _, p1 = _read_asn1_tlv(der, pos)  # tbsCertificate (SEQUENCE)
        t2, _, p2 = _read_asn1_tlv(der, p1)   # signatureAlgorithm (SEQUENCE)
        t3, _, p3 = _read_asn1_tlv(der, p2)   # signatureValue (BIT STRING)
        return t1 == 0x30 and t2 == 0x30 and t3 == 0x03 and p3 == end
    except ValueError:
        return False


def extract_stock_boot_kernel_blob(raw: bytes) -> tuple[bytes, dict | None]:
    if raw[:8] != b"ANDROID!":
        return raw, None
    if len(raw) < 4096:
        raise ValueError("Boot image is smaller than 4096 bytes")
    ksize, rsize, osv, hdr_size = struct.unpack_from("<IIII", raw, 8)
    hdr_ver = struct.unpack_from("<I", raw, 40)[0]
    if hdr_ver != 4 or hdr_size != 1584 or rsize != 0 or not ksize or 4096 + ksize > len(raw):
        raise ValueError("Expected complete Android Boot Image v4 with empty ramdisk")
    kernel = raw[4096 : 4096 + ksize]
    if len(kernel) < 64 or kernel[0x38:0x3C] != b"ARMd":
        raise ValueError("Expected uncompressed ARM64 Image inside boot.img")
    return kernel, {"header_version": hdr_ver, "kernel_size": ksize, "os_version": osv}


def extract_embedded_certs(blob: bytes) -> list[dict]:
    found = []
    seen = set()
    openssl = shutil.which("openssl")
    offset = 0
    while True:
        offset = blob.find(b"\x30\x82", offset)
        if offset == -1:
            break
        start = offset
        offset += 2
        if start + 5 > len(blob):
            continue
        size = 4 + int.from_bytes(blob[start + 2 : start + 4], "big")
        if not (256 <= size <= 8192) or start + size > len(blob) or blob[start + 4] != 0x30:
            continue
        der = blob[start : start + size]
        if not _looks_like_x509_der(der):
            continue
        pubkey_sha = None
        subject = None
        if openssl:
            chk = subprocess.run(
                [openssl, "x509", "-inform", "DER", "-noout", "-subject", "-dates", "-pubkey"],
                input=der,
                capture_output=True,
                timeout=5,
                check=False,
            )
            if chk.returncode != 0:
                continue
            out_txt = chk.stdout.decode("utf-8", errors="replace")
            subject = " | ".join(
                l.strip() for l in out_txt.splitlines() if l.startswith(("subject=", "notBefore=", "notAfter="))
            )
            pub_idx = out_txt.find("-----BEGIN PUBLIC KEY-----")
            if pub_idx != -1:
                pkey = subprocess.run(
                    [openssl, "pkey", "-pubin", "-outform", "DER"],
                    input=out_txt[pub_idx:].encode("ascii"),
                    capture_output=True,
                    timeout=5,
                    check=False,
                )
                if pkey.returncode == 0:
                    pubkey_sha = hashlib.sha256(pkey.stdout).hexdigest()
        cert_sha = hashlib.sha256(der).hexdigest()
        if cert_sha not in seen:
            seen.add(cert_sha)
            found.append({
                "offset": start,
                "length": size,
                "certificate_sha256": cert_sha,
                "public_key_sha256": pubkey_sha,
                "subject": subject,
                "der": der,
                "pem": der_to_pem(der),
            })
        offset = start + size
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Path to stock boot_b.img or ARM64 Image")
    parser.add_argument("--output-pem", required=True, help="Output path for extracted public X.509 PEM")
    args = parser.parse_args()

    src = Path(args.input)
    raw = src.read_bytes()
    kernel_blob, info = extract_stock_boot_kernel_blob(raw)
    if info:
        print(
            f"Boot image v{info['header_version']}: kernel_size={info['kernel_size']} B, "
            f"boot_sha256={hashlib.sha256(raw).hexdigest()}"
        )

    certs = extract_embedded_certs(kernel_blob)
    if not certs:
        print("ERROR: No embedded X.509 signing certificates found", file=sys.stderr)
        return 1

    chosen = certs[0]
    for c in certs:
        if b"Build time autogenerated kernel key" in c["der"]:
            chosen = c
            break

    out = Path(args.output_pem)
    out.write_text(chosen["pem"], encoding="utf-8")
    print(f"Found {len(certs)} embedded X.509 certificate(s); wrote chosen public cert -> {out}")
    print(f"  certificate_sha256 = {chosen['certificate_sha256']}")
    if chosen["public_key_sha256"]:
        print(f"  public_key_sha256  = {chosen['public_key_sha256']}")
    if chosen["subject"]:
        print(f"  metadata           = {chosen['subject']}")
    print(f"  der_length         = {chosen['length']} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
