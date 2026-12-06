#!/usr/bin/env python3
"""Regression tests for the stable MM backport inventory and source detector."""
import json
import tempfile
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import apply_stable_backports as backports


class StableBackportTests(unittest.TestCase):
    def write_tree(self, root: Path, version=(6, 6, 164), *, memcg=False, compaction=False, zsmalloc=True):
        root.mkdir(parents=True, exist_ok=True)
        (root / "mm").mkdir(exist_ok=True)
        (root / "Makefile").write_text(
            f"VERSION = {version[0]}\nPATCHLEVEL = {version[1]}\nSUBLEVEL = {version[2]}\n",
            encoding="utf-8",
        )
        (root / "mm/vmscan.c").write_text(
            "void prepare_scan_count(void) {\n"
            + ("mem_cgroup_flush_stats_ratelimited(sc->target_mem_cgroup);\n" if memcg else "mem_cgroup_flush_stats(sc->target_mem_cgroup);\n")
            + "}\n",
            encoding="utf-8",
        )
        (root / "mm/memcontrol.c").write_text(
            "void mem_cgroup_flush_stats_ratelimited(struct mem_cgroup *memcg) {}\n",
            encoding="utf-8",
        )
        (root / "mm/compaction.c").write_text(
            ("int order = cc->order > 0 ? cc->order : pageblock_order;\n"
             "if (buddy_order_unsafe(page) >= order) {}\n") if compaction else
            "if (buddy_order_unsafe(page) >= pageblock_order) {}\n",
            encoding="utf-8",
        )
        (root / "mm/zsmalloc.c").write_text(
            ("static struct size_class *lookup_size_class(struct zs_pool *pool, size_t size) {\n"
             "return pool->size_class[get_size_class_index(size + ZS_HANDLE_SIZE)];\n}\n")
            if zsmalloc else "int old_lookup(void) { return 0; }\n",
            encoding="utf-8",
        )

    def test_target_inventory_is_pinned_to_supported_stable_lines(self):
        data = json.loads((ROOT / "config/backports/stable-mm-backports.json").read_text())
        self.assertEqual(data["targets"]["6.6.y"]["minimum_sublevel"], 163)
        self.assertEqual(data["targets"]["6.12.y"]["minimum_sublevel"], 121)
        self.assertEqual(len(data["targets"]["6.6.y"]["patches"]), 2)
        self.assertEqual(data["targets"]["6.6.y"]["upstream_native"], ["zsmalloc_handle_size_lookup"])
        self.assertEqual(len(data["targets"]["6.12.y"]["patches"]), 0)
        self.assertEqual(data["targets"]["6.18.y"]["minimum_sublevel"], 67)
        self.assertEqual(len(data["targets"]["6.18.y"]["patches"]), 0)

    def test_detects_missing_6_6_features_without_mutating_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp) / "linux"
            self.write_tree(tree)
            self.assertEqual(backports.kernel_version(tree), (6, 6, 164))
            state = backports.feature_state(tree)
            self.assertFalse(state["memcg_ratelimited_reclaim_flush"])
            self.assertFalse(state["compaction_target_order_limit"])
            self.assertTrue(state["zsmalloc_handle_size_lookup"])

    def test_detects_upstream_native_6_12_features(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp) / "linux"
            self.write_tree(tree, (6, 12, 121), memcg=True, compaction=True, zsmalloc=True)
            state = backports.feature_state(tree)
            self.assertTrue(state["memcg_ratelimited_reclaim_flush"])
            self.assertTrue(state["compaction_target_order_limit"])
            self.assertTrue(state["zsmalloc_handle_size_lookup"])

    def test_detects_upstream_native_6_18_features(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp) / "linux"
            self.write_tree(tree, (6, 18, 67), memcg=True, compaction=True, zsmalloc=True)
            state = backports.feature_state(tree)
            self.assertTrue(state["memcg_ratelimited_reclaim_flush"])
            self.assertTrue(state["compaction_target_order_limit"])
            self.assertTrue(state["zsmalloc_handle_size_lookup"])

    def test_rejects_6_6_target_before_minimum(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp) / "linux"
            self.write_tree(tree, (6, 6, 162))
            self.assertLess(backports.kernel_version(tree)[2], 163)

    def test_stable_patch_files_have_expected_upstream_provenance(self):
        p1 = (ROOT / "patches/stable/linux-6.6.y/0001-mm-vmscan-ratelimited-memcg-stats.patch").read_text()
        p2 = (ROOT / "patches/stable/linux-6.6.y/0002-mm-compaction-target-order-limit.patch").read_text()
        self.assertIn("90a6f2a8f4423ff4ae17396c7933983926d9e655", p1)
        self.assertIn("1883e8ac96ddd73a87db7f2f8c06111148a3db6f", p2)
        self.assertIn("mem_cgroup_flush_stats_ratelimited", p1)
        self.assertIn("buddy_order_unsafe(page) >= order", p2)


if __name__ == "__main__":
    unittest.main()
