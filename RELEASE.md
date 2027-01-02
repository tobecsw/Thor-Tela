# Thor-Tela v0.1.0

## 2027-01-02 - Tela 0.6.4 R4 source stack

[Reproducible external source](tela/stacks/v0.6.4-r4) · [Measured baseline](https://github.com/tobecsw/Thor-Tela/blob/main/BENCHMARK.md#tela-064-r4). Upstream-native H3 improvements, restored INT8 execution, exact A/V validation, dual residency and native still acceptance. Latest locally qualified source; the earlier signed 0.6.3 R6 prebuilt remains the public install/rollback option.

## 2026-12-31 ? Signed 0.6.3 R6

[Release](https://github.com/tobecsw/Thor-Tela/releases/tag/v0.6.3-r6) ? [Download](https://github.com/tobecsw/Thor-Tela/releases/download/v0.6.3-r6/Thor-Tela-v0.6.3-linux-aarch64-sm110a.tar.gz) ? [Setup](https://github.com/tobecsw/Thor-Foundation/blob/main/GETTING-STARTED.md) ? [Performance](https://github.com/tobecsw/Thor-Tela/blob/main/BENCHMARK.md). SHA256: `c404e19c54a514fa9bf15f107b1a78434c494006db3f442889fe21fceb070181`. The verified R4 pair remains the rollback path.


**极简维护 · 能力解锁 · 性能调优**
**Minimal Maintenance · Capability Unlocking · Performance Tuning**

## 中文

首个私人源码发布版本。基于已归档 NAS 基线，仅纳入符合上游复用及极简维护方向的已验收增量。独立构建及上游刷新；保留 NAS 基线的算力补丁、适配算子和上游来源；全量编译与同口径生成回归通过。

| 验收项 | 结果 |
|---|---|
| 三仓库干净克隆测试 | 24/24 通过 |
| Tela 全量编译与链接 | 通过，780.66 秒 |
| 768×448、56帧、带音频生成 | 原引擎 46.11 秒；新引擎 46.08 秒；输出 SHA256 一致 |
| 峰值显存 | 均为 23302 MiB |
| Studio 原生更新 | 0.4.11 → 0.4.12；主动及失败自动回退通过 |

现役系统不切换；版本标签用于复现，不限制未来更新。仅在现有 Thor-U 实机验收；未覆盖全部工作流、其他物理设备、能耗或完整恢复演练。FP4 注意力等后续能力不作为首版条件。不分发权重、厂商二进制或私人配置。保留上游许可与署名；自主代码公开许可待定。

## English

First private source release, based on the archived NAS baseline with validated changes that simplify maintenance and maximize upstream reuse. Independent build and upstream refresh; preserve compute patches, adapter kernels and upstream provenance from the NAS baseline; full compilation and paired render regression passed.

| Validation | Result |
|---|---|
| Clean-clone tests across three repositories | 24/24 passed |
| Full Tela build and linkage | Passed, 780.66 s |
| 768×448, 56-frame render with audio | Original 46.11 s; candidate 46.08 s; identical output SHA256 |
| Peak GPU allocation | 23302 MiB for both |
| Native Studio update | 0.4.11 → 0.4.12; explicit and automatic failure rollback passed |

No production switch. Release tags support reproducibility without locking future updates. Validated on the existing Thor-U only; not all workflows, other physical boards, energy consumption or full recovery drills were tested. Future capabilities such as FP4 attention are not release prerequisites. No model weights, vendor binaries or private configurations are distributed. Retain upstream licenses and attribution; the public license for independent code remains undecided.

## R4 / 2026-12-30

- Upstream Tela v0.6.2 b714e2419016; 18-file external SM110a adaptation, pinned full source tree and exact signed package. Official Studio remains v0.5.9; Foundation remains v0.1.0.
- Actual full build and portable ABI5; real synthetic 56-frame 768×448 INT8/audio with decoded audio and video exactly equal to prior R3; all 50 DiT layers resident, zero streamed blocks, graph on, peak22.902GiB, minimum ordinary RAM2507MiB, maximum60.5°C. Native44.02s, final completion sample46.48s; this single test demonstrates compatibility, not improved speed or larger arbitrary workloads. Dedicated-ledger diagnostic text was not observed; exact compiled macro and launcher hash gate retained.
- Production native manual signed update 0.6.1→0.6.2, exact prior R3 rollback pointer, original configuration retained. Fresh isolated signed installation without GPU and old R3 launcher rejection passed. No autonomous model switching or auto-upgrade. Seppia vendored BSL license retained.

## R5 external adapter / 2026-12-30

Source-only control-layer revision paired with [Studio 0.5.9 R5](https://github.com/tobecsw/Thor-Studio/releases/tag/v0.5.9-r5). Reuse the exact existing [signed Tela 0.6.2 R4 engine](https://github.com/tobecsw/Thor-Tela/releases/tag/v0.6.2-r4); R5 is not a new engine tag or a new fatbin. No new large assets. The release tag is **adapter-v0.6.2-r5**; the native signed engine channel remains v0.6.2-r4.

For the exact qualified R4 binary and large video (at least 124 frames and image area 928×544), derive native host budget from *current* MemAvailable less the ordinary-RAM minimum and an extra 512 MiB, bounded by the non-hugepage physical memory. Optional THOR_LARGE_VIDEO_HOST_CAP_MIB (default 0, dynamic) narrows it. THOR_SPILL_MIN_GIB defaults to 8, rejects values below 6, and is checked on admission and throughout the job. Lower reserve is an explicit operator choice, not a universal optimization. Existing double locks, ordinary-RAM guard, swap protection, output checks and previous R3 signed fallback retained. Distinguish actual guard reasons; do not relax them.

Prior local combined synthetic 928×544, 124f, Step600 8-step A/V finished 104.4s (native 103.41s), 50/50 task-resident, zero streamed DiT, peak reported GPU 23.15GiB. Thermal qualification **failed**: partial monitor sampled 75.718°C and issued an incorrect cancellation endpoint; completion occurred but full-run extrema were not measured. This is not a controlled speed comparison or public portable R5 GPU revalidation. No real user's content or weights distributed. See R5-VALIDATION.json.

## 2026-12-31 · All-size native host budget policy (source-only reference)

`runtime/host_budget_policy.py` and `runtime/test_host_budget_policy.py` publish a portable opt-in policy derived from a locally qualified Tela 0.6.3 SM110a deployment. No existing public R3/R4 launcher or signed engine package is changed, and the policy does not grant a new engine qualification. The caller must separately verify signed engine identity, native argument legality, original big-page topology, managed volume/owner/mode and both guards. The policy accepts positive 32-aligned dimensions and a positive native frame count (including 1, 5, non-grid remake lengths and a 224-pixel official preset edge); it computes native RAM cap from actual ordinary memory headroom, with 2500 MiB hard floor, 512 MiB margin and 2917 MiB example ceiling, minimum cap 512 MiB. Use an explicit protected staging directory on a verified data volume, owner-only 0700, data reserve ≥8 GiB and output default ≥8 GiB (explicit local 6 GiB choice); check both throughout render, preserve original locks/temperature/swap and quality. No automatic model switching, cache relocation, private paths, signatures or binaries supplied. 1,235 reproduced geometry/frame predicates plus 11 separate safety policy checks passed. The locally signed engine and complete production wrapper are distinct; three actual isolated local renders using equivalent final predicate passed: 832×480/124f/8 steps with A/V 91.4s, 480×832/56f with A/V 47.69s, 1024×1024/1f PNG 25.89s. Original cache identity preserved and pages returned; temperatures max 74.593/62.093/51.687°C; this does not prove every possible size/reference/long-duration job fits hardware. Lack of capacity must fail safely rather than decrease quality or protection. No public binary release implied.


## Guarded native Serve source adapter

See [native Serve residency interface](runtime/serve-residency-policy.md) and the [matching Thor Studio external source](https://github.com/tobecsw/Thor-Studio/tree/4fb84bd7dc185010b88d537c962d89009da5b5a6/studio/native-residency). The later [signed Tela 0.6.3 R6 release](https://github.com/tobecsw/Thor-Tela/releases/tag/v0.6.3-r6) provides the exact prebuilt native engine and paired source.
