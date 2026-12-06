# Stable MM Backport Matrix

Updated: **6 December 2026**.

This is a patch-validation track, not a change to the Android GKI source pin or the kunzite KMI baseline. The device build remains pinned to Android common `android15-6.6` / KMI generation 8. Do not replace that source tree with a generic stable kernel merely to obtain a newer version number.

## Target matrix

| Target tree | memcg ratelimited reclaim flush | compaction target-order limit | zsmalloc handle-size lookup | Action |
|---|---|---|---|---|
| Linux 6.6.144 Android common (current project base) | Umbrella patch 0003 | Umbrella patch 0004 | Umbrella patch 0005 | Existing F3 stack |
| Linux 6.6.163 stable | Not present in stable source; helper exists | Not present in stable source | Already upstream | Apply stable patch 0001 + 0002 only |
| Linux 6.6.164 stable (newer current 6.6 LTS) | Not present in stable source; helper exists | Not present in stable source | Already upstream | Apply stable patch 0001 + 0002 only |
| Linux 6.12.121 stable | Already upstream | Already upstream | Already upstream | No backport required; verify native implementation |
| Linux 6.18.67 LTS | Already upstream | Already upstream | Already upstream | No backport required; newer LTS comparison target |

The 6.6.163/6.6.164, 6.12.121, and 6.18.67 source files were checked directly in `gregkh/linux` tags `v6.6.163`, `v6.6.164`, `v6.12.121`, and `v6.18.67`. The current stable release index lists 6.6.164, 6.12.121, and 6.18.67 as long-term releases on this date.

## 6.6.y backport series

- `0001-mm-vmscan-ratelimited-memcg-stats.patch` — upstream commit `90a6f2a8f4423ff4ae17396c7933983926d9e655`.
- `0002-mm-compaction-target-order-limit.patch` — upstream commit `1883e8ac96ddd73a87db7f2f8c06111148a3db6f`.

Both are `.c`-only changes. The target 6.6.y tree already provides `mem_cgroup_flush_stats_ratelimited()` and the zsmalloc handle-aware helper. The stable series intentionally does not duplicate the zsmalloc patch.

Apply to a clean local stable tree:

```sh
python3 tools/apply_stable_backports.py --kernel-tree /path/to/linux-6.6.164
python3 tools/apply_stable_backports.py --kernel-tree /path/to/linux-6.6.164 --apply
```

The first invocation is audit-only. The second checks the target release, verifies each patch is needed, runs `git apply --check` before applying, and verifies all three resulting code paths. It refuses to apply this 6.6-only series to other release families.

For 6.12.121 and 6.18.67 trees, the audit should report all three changes as upstream-native and no patch should be applied.

## Integration boundary

This stable patch series is not automatically injected into the Android 6.6.144 Kleaf build. It is a reproducible stable-tree backport set for review/testing. Porting the same semantics into the Qualcomm Android GKI source still requires the existing Android KMI, stock module ABI, ABL size, and device validation gates.

A successful source patch application is not a kernel build, boot test, or performance result.
