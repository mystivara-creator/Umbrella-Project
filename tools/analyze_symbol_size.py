#!/usr/bin/env python3
"""Estimate kernel size contributors from one or two System.map files (stdlib only).

Symbol size = distance to the next symbol address, so sizes are approximate and
include alignment padding. Subsystem attribution needs vmlinux debug info; this tool
reports section boundaries and per-symbol sizes only.

Usage: analyze_symbol_size.py MAP [--against OTHER_MAP] [--top N]
"""
import argparse
import sys
from pathlib import Path

BOUNDS = ("_text", "_etext", "__start_rodata", "__end_rodata", "_sdata", "_edata",
          "__bss_start", "__bss_stop", "__init_begin", "__init_end", "_end")


def load(path: Path):
    syms = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split()
        if len(parts) == 3:
            try:
                # Skip absolute/debug markers; they are not real code or data.
                if parts[1] in "AaNnUuWwVv" and parts[2] not in BOUNDS:
                    continue
                syms.append((int(parts[0], 16), parts[2]))
            except ValueError:
                pass
    syms.sort()
    return syms


def sizes(syms):
    out = {}
    for (a, n), (b, _) in zip(syms, syms[1:]):
        # Gaps over 512 KiB are section holes or linker markers, not one symbol.
        if 0 < b - a <= 512 * 1024:
            out[n] = out.get(n, 0) + (b - a)
    return out


def bounds(syms):
    d = {}
    for a, n in syms:
        if n in BOUNDS and n not in d:
            d[n] = a
    return d


def mib(x):
    return f"{x / 1048576:8.3f} MiB"


def report(label, syms, top):
    b = bounds(syms)
    print(f"== {label}: {len(syms)} symbols")
    for lo, hi, name in (("_text", "_etext", "text"), ("__start_rodata", "__end_rodata", "rodata"),
                         ("_sdata", "_edata", "data"), ("__bss_start", "__bss_stop", "bss"),
                         ("__init_begin", "__init_end", "init")):
        if lo in b and hi in b:
            print(f"  {name:7s}{mib(b[hi] - b[lo])}")
    if "_text" in b and "_end" in b:
        print(f"  span   {mib(b['_end'] - b['_text'])}")
    s = sizes(syms)
    print(f"  top {top} symbols:")
    for n, v in sorted(s.items(), key=lambda kv: -kv[1])[:top]:
        print(f"    {v / 1024:10.1f} KiB  {n}")
    return s


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("map", type=Path)
    p.add_argument("--against", type=Path)
    p.add_argument("--top", type=int, default=15)
    a = p.parse_args()
    sa = report(str(a.map), load(a.map), a.top)
    if a.against:
        sb = report(str(a.against), load(a.against), a.top)
        diff = {n: sb.get(n, 0) - sa.get(n, 0) for n in set(sa) | set(sb)}
        print(f"== diff ({a.against.name} - {a.map.name}), largest changes:")
        for n, v in sorted(diff.items(), key=lambda kv: -abs(kv[1]))[:a.top]:
            print(f"    {v / 1024:+10.1f} KiB  {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
