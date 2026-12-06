#!/usr/bin/env python3
"""Audit/apply narrowly scoped Umbrella MM backports to upstream stable trees."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config/backports/stable-mm-backports.json").read_text())
PATCHES = ROOT / "patches/stable/linux-6.6.y"


def kernel_version(tree: Path) -> tuple[int, int, int]:
    makefile = (tree / "Makefile").read_text(encoding="utf-8")
    values = {}
    for key in ("VERSION", "PATCHLEVEL", "SUBLEVEL"):
        match = re.search(rf"(?m)^{key}\s*=\s*(\d+)\s*$", makefile)
        if not match:
            raise ValueError(f"Cannot read {key} from {tree / 'Makefile'}")
        values[key] = int(match.group(1))
    return values["VERSION"], values["PATCHLEVEL"], values["SUBLEVEL"]


def feature_state(tree: Path) -> dict[str, bool]:
    vmscan = (tree / "mm/vmscan.c").read_text(encoding="utf-8")
    memcontrol = (tree / "mm/memcontrol.c").read_text(encoding="utf-8")
    compaction = (tree / "mm/compaction.c").read_text(encoding="utf-8")
    zsmalloc = (tree / "mm/zsmalloc.c").read_text(encoding="utf-8")
    return {
        "memcg_ratelimited_reclaim_flush": (
            "mem_cgroup_flush_stats_ratelimited(sc->target_mem_cgroup)" in vmscan
            and "mem_cgroup_flush_stats_ratelimited(" in memcontrol
        ),
        "memcg_ratelimited_helper_available": (
            "mem_cgroup_flush_stats_ratelimited(" in memcontrol
        ),
        "compaction_target_order_limit": (
            "buddy_order_unsafe(page) >= order" in compaction
            and "int order = cc->order > 0 ? cc->order : pageblock_order;" in compaction
        ),
        "zsmalloc_handle_size_lookup": (
            "lookup_size_class(struct zs_pool *pool, size_t size)" in zsmalloc
            and "get_size_class_index(size + ZS_HANDLE_SIZE)" in zsmalloc
        ),
    }


def run_git(tree: Path, *args: str) -> None:
    proc = subprocess.run(
        ["git", *args], cwd=tree, text=True, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, check=False
    )
    if proc.returncode:
        raise RuntimeError(f"git {' '.join(args)} failed:\n{proc.stdout}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel-tree", required=True, type=Path)
    parser.add_argument("--apply", action="store_true", help="apply missing 6.6.y patches after preflight")
    args = parser.parse_args()

    tree = args.kernel_tree.resolve()
    if not (tree / "Makefile").is_file() or not (tree / "mm").is_dir():
        raise ValueError(f"Not a Linux kernel source tree: {tree}")

    version = kernel_version(tree)
    major, minor, sublevel = version
    state = feature_state(tree)
    print(f"Kernel source: {major}.{minor}.{sublevel}")
    for key, present in state.items():
        print(f"  {key}: {'present' if present else 'missing'}")

    if (major, minor) == (6, 6):
        minimum = CONFIG["targets"]["6.6.y"]["minimum_sublevel"]
        if sublevel < minimum:
            raise ValueError(f"6.6.y backport series requires >= 6.6.{minimum}, got 6.6.{sublevel}")
        if not state["memcg_ratelimited_helper_available"]:
            raise ValueError("Target lacks mem_cgroup_flush_stats_ratelimited(); manual dependency backport required")
        if not state["zsmalloc_handle_size_lookup"]:
            raise ValueError("Target lacks upstream zsmalloc handle-size fix; refusing to silently omit it")

        patch_specs = [
            ("memcg_ratelimited_reclaim_flush", PATCHES / "0001-mm-vmscan-ratelimited-memcg-stats.patch"),
            ("compaction_target_order_limit", PATCHES / "0002-mm-compaction-target-order-limit.patch"),
        ]
        for feature, patch in patch_specs:
            if state[feature]:
                print(f"  {feature}: already present; skip")
                continue
            if not args.apply:
                print(f"  {feature}: patch required ({patch.relative_to(ROOT)})")
                continue
            run_git(tree, "apply", "--check", str(patch))
            run_git(tree, "apply", str(patch))
            print(f"  applied: {patch.name}")

        final = feature_state(tree)
        missing = [key for key in (
            "memcg_ratelimited_reclaim_flush",
            "compaction_target_order_limit",
            "zsmalloc_handle_size_lookup",
        ) if not final[key]]
        if missing:
            raise RuntimeError(f"Stable backport verification failed: {', '.join(missing)}")
        print("Umbrella stable 6.6.y MM backports: PASS")
        if not args.apply and any(not state[k] for k in (
            "memcg_ratelimited_reclaim_flush", "compaction_target_order_limit"
        )):
            print("Audit-only mode: rerun with --apply to modify this tree.")
        return 0

    if (major, minor) in ((6, 12), (6, 18)):
        line = f"{major}.{minor}.y"
        minimum = CONFIG["targets"][line]["minimum_sublevel"]
        if sublevel < minimum:
            raise ValueError(f"{line} native baseline requires >= {line[:-1]}{minimum}, got {major}.{minor}.{sublevel}")
        required = (
            "memcg_ratelimited_reclaim_flush",
            "compaction_target_order_limit",
            "zsmalloc_handle_size_lookup",
        )
        missing = [key for key in required if not state[key]]
        if missing:
            raise ValueError(
                "Expected upstream-native 6.12 implementation missing: "
                + ", ".join(missing) + "; inspect source history before backporting"
            )
        print(f"Linux {line}: all three MM changes are upstream-native; no patch required.")
        return 0

    raise ValueError(
        f"Unsupported target {major}.{minor}.{sublevel}; supported audit families are 6.6.y and 6.12.y"
    )


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"stable backport audit FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
