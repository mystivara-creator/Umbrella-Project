# ThinLTO Decision Record

Updated: **6 December 2026**.

## Decision

Keep `lto_mode=none` as the default for the kunzite GKI boot-only artifact. Keep ThinLTO available as an explicit experimental CI input, but do not promote it to the default until the final uncompressed ARM64 Image passes the 36 MiB Qualcomm ABL `hdr_image_size` gate with all stock GKI drivers and the exact same ABI checks.

## Evidence from this repository

- A previous ThinLTO build measured `hdr_image_size = 36.81 MiB` and failed the 36 MiB ABL gate. The revert commit is `a3676bfd6f5dc465590f50ceeee6dd964ca0d2f9` and records CI run `47522136570`.
- The workflow was subsequently changed back to `lto_mode=none` by default. This is the correct fail-safe default.
- An experiment branch (`f3-iter5-thinlto-kallsyms`, commit `c71da8dc1944254c3589b81a8fdc794b04a7a430`) tried `CONFIG_KALLSYMS_ALL=n` to omit non-function data symbols while retaining function backtraces. CI run `47527519017` (`lto=thin`, `ksu_next`) passed the build gates (`hdr_image_size = 35.75 MiB < 36 MiB`, `13,828/13,828` stock GKI ABI matched), but it has not been hardware-booted, A/B benchmarked, or evaluated for crash-triage regressions, so `lto_mode=none` remains the default.
- The earlier Machine Outliner / ICF experiments are not accepted as a proven fix. They were reverted after the measured oversize build; do not silently restore them.

## What ThinLTO can and cannot do

ThinLTO enables cross-translation-unit optimization at link time and may improve selected code paths, but it is not a runtime governor or a guaranteed performance boost. Depending on code layout and linker decisions it can increase or decrease final Image size. It also increases link-time work and build resource use.

`CONFIG_KALLSYMS_ALL=n` may reduce symbol-table data included in the kernel image. It does not trim GKI drivers or alter exported KMI symbols by itself, but it reduces the set of non-text symbols available through kallsyms, which can make some diagnostics less convenient. It must be evaluated as a separate build variable, not assumed harmless for all debugging workflows.

## Required experiment matrix

Build the same pinned source, config, root variant, and patch stack:

| Run | LTO | KALLSYMS_ALL | Purpose |
|---|---|---|---|
| A | none | baseline default | control |
| B | thin | baseline default | isolate ThinLTO effect |
| C | thin | n | test symbol-table size reduction |
| D | none | n | isolate KALLSYMS_ALL effect |

For every run record:
- `hdr_image_size` in MiB and raw `Image` SHA-256;
- `.config`, `System.map`, `Module.symvers`, ABI audit result, and exact toolchain SHA;
- build duration and peak runner memory;
- function-level symbol/backtrace availability needed for crash triage.

A run is rejected if `hdr_image_size >= 36 MiB`, any stock GKI driver is trimmed, stock module ABI changes, or required crash diagnostics regress. If ThinLTO fits, it still needs repeated device benchmarks for app launch, gaming frame pacing, memory pressure, power, and thermal equilibrium before promotion.

## Release policy

ThinLTO is an optional optimization experiment, not a requirement for a powerful kernel. A smaller non-LTO kernel with complete drivers and predictable behavior is preferable to an oversized ThinLTO image that cannot pass the bootloader's image-size gate.
