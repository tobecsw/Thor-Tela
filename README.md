# Thor-Tela

**[下载正式发行 / Download Tela 0.6.3 R6](https://github.com/tobecsw/Thor-Tela/releases/tag/v0.6.3-r6)** ? [ARM64 SM110a package](https://github.com/tobecsw/Thor-Tela/releases/download/v0.6.3-r6/Thor-Tela-v0.6.3-linux-aarch64-sm110a.tar.gz) ? [安装指南 / Setup](https://github.com/tobecsw/Thor-Foundation/blob/main/GETTING-STARTED.md) ? [源码构建 / Source build](https://github.com/tobecsw/Thor-Tela/blob/main/ELASTIC-RESIDENCY.md).


**2027-01-02 最新源码 / Latest source: Tela 0.6.4 R4 · SM110a.** Upstream-native improvements, dual 50-layer residency and restored large INT8 throughput. Official AWQ fresh-prompt warm **53.124 s**; repeated warm **52.385 s**. [Pinned source stack](https://github.com/tobecsw/Thor-Tela/tree/main/tela/stacks/v0.6.4-r4) · [Benchmark](https://github.com/tobecsw/Thor-Tela/blob/main/BENCHMARK.md#tela-064-r4).

**Published installable releases:** [Tela 0.6.3 R6](https://github.com/tobecsw/Thor-Tela/releases/tag/v0.6.3-r6) ? [R4 rollback](https://github.com/tobecsw/Thor-Tela/releases/tag/v0.6.2-r4) ? [paired Studio source](https://github.com/tobecsw/Thor-Studio/tree/70a803d4658724a6fcd812c9565befde98189a31).


**运行库新实测 / Optional cuDNN 9.29 runtime (2026-12-31):** 在同一正式签名0.6.3引擎和45GiB池/40GiB逻辑预算下，768×448 / 124f / 8步 / 立体声新提示词热成片 **53.600 s**，本机正式loader已验；保留9.20兼容安装与回退。 / Qualified on the tested board, with the original 9.20 reference and rollback retained. [性能与兼容选择 / Measurements and runtime option](https://github.com/tobecsw/Thor-Tela/blob/main/BENCHMARK.md#optional-cudnn-929-runtime--可选-cudnn-929-运行库).

**官方 AWQ 新里程碑 / Official NVFP4 AWQ verified (2026-12-31):** 原生55.270秒热成片（768×448/124f/8步/立体声），主DiT与文本各50层常驻。/ 55.270 s warm video, full dual 50-layer residency. [性能基线 / Benchmark](https://github.com/tobecsw/Thor-Tela/blob/main/BENCHMARK.md#official-nvfp4-awq--%E5%AE%98%E6%96%B9-awq-%E5%AE%9E%E6%9C%BA%E9%AA%8C%E6%94%B6) · [官方下载 / Model sources](https://github.com/tobecsw/Thor-Foundation/blob/main/GETTING-STARTED.md#%E6%8E%A8%E8%8D%90%E6%9D%83%E9%87%8D--recommended-model-assets).

**0.6.3 历史 AWQ + cuDNN 9.29 实测 / Historical 0.6.3 AWQ + cuDNN 9.29 (2026-12-31):** 同规格新提示词热成片 **53.589 s**，主DiT与官方AWQ文本各50层常驻（768×448/124f/8步/立体声）。/ Verified warm generation with dual 50-layer residency. [实测与冷却口径 / Benchmark and cooling protocol](https://github.com/tobecsw/Thor-Tela/blob/main/BENCHMARK.md#official-awq-cudnn-929).

## 版本演进 / Version evolution

| 日期 / Date | 版本 / Version or source | 主要进展 / Highlights |
|---|---|---|
| 2027-01-02 | [Tela 0.6.4 R4](https://github.com/tobecsw/Thor-Tela/tree/main/tela/stacks/v0.6.4-r4) | Upstream rebase and external allocator/phase-budget correction; fresh 53.124 s, repeat 52.385 s · [Benchmark](https://github.com/tobecsw/Thor-Tela/blob/main/BENCHMARK.md#tela-064-r4) |
| 2026-12-31 | [Official AWQ + cuDNN 9.29](https://github.com/tobecsw/Thor-Tela/blob/main/BENCHMARK.md#official-awq-cudnn-929) | 双常驻直连验收 / Dual-resident model qualification · **53.589 s warm** |
| 2026-12-31 | [cuDNN 9.29 runtime qualification](https://github.com/tobecsw/Thor-Tela/blob/main/BENCHMARK.md#optional-cudnn-929-runtime--可选-cudnn-929-运行库) | 可逆运行库实机验收 / Reversible runtime qualification · 53.600 s warm |
| 2026-12-31 | [Tela 0.6.3 R6 signed release](https://github.com/tobecsw/Thor-Tela/releases/tag/v0.6.3-r6) | 正式签名发行、预编译 SM110a、配套更新与回退 / Signed prebuilt engine and paired update/rollback |
| 2026-12-31 | [官方AWQ验收 / Official AWQ](https://github.com/tobecsw/Thor-Tela/blob/main/BENCHMARK.md#official-nvfp4-awq--%E5%AE%98%E6%96%B9-awq-%E5%AE%9E%E6%9C%BA%E9%AA%8C%E6%94%B6) | 官方权重真实生成 / Official weight generation · 55.270 s warm |
| 2026-12-31 | [0.6.3 source](ELASTIC-RESIDENCY.md) | 双50层弹性常驻，连续视频与生图 / Dual residency, sequential video and stills · [本次实测 / Measured performance](BENCHMARK.md) |
| 2026-12-31 | [Native residency](https://github.com/tobecsw/Thor-Tela/commit/45e21283132d7a6cbcca335c1341ebd1b967e25d) | Serve常驻、全规格主机预算 / Managed Serve and all-size host budgeting · [历史专项实测 / Measured profiles](BENCHMARK.md#historical-profiles--历史专项实测) |
| 2026-12-30 | [R5 launcher](https://github.com/tobecsw/Thor-Tela/releases/tag/adapter-v0.6.2-r5) | 视频主机预算与spill保留 / Host budgeting and spill reserve |
| 2026-12-30 | [0.6.2 R4 + 0.6.1 R3](https://github.com/tobecsw/Thor-Tela/releases/tag/v0.6.2-r4) | SM110a重建及签名回退 / SM110a build and signed rollback · [56f历史实测 / Historical 56f](BENCHMARK.md#historical-profiles--历史专项实测) |
| 2026-12-18 | [0.5.24 / 0.5.25](https://github.com/tobecsw/Thor-Tela/releases/tag/v0.5.25) | 原生 ARM64 / SM110a releases |
| 2026-12-13 | [v0.1.0](https://github.com/tobecsw/Thor-Tela/releases/tag/v0.1.0) | 12/12测试与一致性 / Output-equivalent native build · [46.08 s / 56f](BENCHMARK.md#historical-profiles--历史专项实测) |


维护记录格式 / Update-record format: 日期 · 版本或提交链接 · 修改内容 · 实测性能（仅有实测时，链接唯一基线）。 / Date · version/commit · changes · measured performance when available (link the single benchmark).

**极简维护 · 能力解锁 · 性能调优**
**Minimal Maintenance · Capability Unlocking · Performance Tuning**

[中文](#中文) | [English](#english) | [Thor-H3 总入口 / Project hub](https://github.com/tobecsw/Thor-H3) | [v0.1.0 Release / 发布说明](RELEASE.md)

## 先看这里 / Start here

第二层：H3 推理引擎适配。复用 sfumato-ai/tela 原生模型算法，补足 SM110a 硬件支持并调优；可脱离 Studio 使用命令行。

Layer 2 — H3 inference adaptation. Reuses sfumato-ai/tela model algorithms, adds SM110a support and tuning, and can run without Studio.

**历史 v0.1.0 回归 / Historical verified results:** 12/12 测试；全量编译780.66秒；768×448、56帧带音频成片与既有引擎 SHA256 完全一致，46.11→46.08秒，峰值23302 MiB 不变。这是重建回归，不是对原版未适配引擎的加速。

12/12 tests; full build 780.66 s; 768×448, 56-frame audio render byte-identical to the existing engine, 46.11→46.08 s, same peak 23302 MiB. This is rebuild regression evidence, not a speedup over unadapted upstream.

**完整搭配 / Full stack:** [Thor-Foundation](https://github.com/tobecsw/Thor-Foundation) → [Thor-Tela](https://github.com/tobecsw/Thor-Tela) → [Thor-Studio](https://github.com/tobecsw/Thor-Studio)。底座 → 引擎 → 网页应用；foundation → inference → web UI. Foundation 可独立使用，Tela 不依赖 Studio；要完整网页生成，三个仓库都需要。 Foundation works independently; Tela needs no Studio; the complete web stack uses all three.

**[完整复现教程 / Complete setup guide](https://github.com/tobecsw/Thor-Foundation/blob/main/GETTING-STARTED.md)** — 从克隆、环境预检、编译到网页启动。 Clone, preflight, build, launch and verify. 需另行准备兼容 Linux、官方运行库和模型资产，不是一键整机安装包。 Compatible Linux, vendor runtime and model assets are separate prerequisites.

## 中文

在 [Tela 官方引擎](https://github.com/sfumato-ai/tela) 与 Thor-Foundation 基础上，提供 SM110a 必要适配和专项性能优化。最大化继承原生算法与功能，独立跟踪上游；保留经过实测的优化，不开发第二套推理引擎。不依赖 Thor-Studio。

- `tela/`：外置构建补丁、专项适配、CMake 配置与来源记录。
- `runtime/engine_launch.py`：独立引擎入口，使用显式环境变量配置模型、输出、共享运行库与资源锁。
- `prepare_build_workspace.py`：从本仓库与 Foundation 生成隔离构建工作区。
- `tools/tela-tools/`、`refresh_tela.py`：独立构建、源码重放和上游刷新。

构建示例：`python prepare_build_workspace.py --foundation ../Thor-Foundation --output /tmp/thor-tela-build-package --stack v0.6.4-r4`。
完整构建另传 `--repo <official-git-checkout> --stage <scratch>/native-verify-tela`，再使用生成的 `build_components.py`，显式指定 `--stage-root --runtime --deps --gpu-lock --pipeline-lock --health-url`（专用板可用 `--standalone`）。

独立启动需配置 THOR_TELA_MODELS、THOR_TELA_SPILL、THOR_CUDA_ROOT、THOR_TELA_BINARY、THOR_OUTPUT_ROOT、THOR_STAGING_ROOT、THOR_FFPROBE、THOR_GPU_LOCK、THOR_PIPELINE_LOCK，并将 Foundation 的 foundation 目录加入 PYTHONPATH。

更新示例：`python refresh_tela.py --foundation ../Thor-Foundation --repo <official-git-checkout> --commit <full-forward-commit> --output <new-candidate>`。来源提交用于复现，不锁定未来更新；解决冲突并验收后才切换。已完成独立全量编译及隔离生成回归，详见发布说明。

## English

SM110a adaptation and performance tuning for the [official Tela engine](https://github.com/sfumato-ai/tela), built on Thor-Foundation. Maximize upstream reuse and follow upstream independently; retain measured optimizations instead of building a second inference engine. No dependency on Thor-Studio.

- `tela/`: external build patch, adapter kernels, CMake configuration and provenance.
- `runtime/engine_launch.py`: independent launcher with explicit environment settings for model assets, output, runtime and resource locks.
- `prepare_build_workspace.py`: isolated build workspace from this repository and Foundation.
- `tools/tela-tools/` and `refresh_tela.py`: independent build, source replay and upstream refresh.

Build example: `python prepare_build_workspace.py --foundation ../Thor-Foundation --output /tmp/thor-tela-build-package --stack v0.6.4-r4`.
For a fresh build, add `--repo <official-git-checkout> --stage <scratch>/native-verify-tela`, then run the generated `build_components.py` with the positional stage path and explicit `--stage-root --runtime --deps --gpu-lock --pipeline-lock --health-url` (or `--standalone` on a dedicated board).

The launcher expects THOR_TELA_MODELS, THOR_TELA_SPILL, THOR_CUDA_ROOT, THOR_TELA_BINARY, THOR_OUTPUT_ROOT, THOR_STAGING_ROOT, THOR_FFPROBE, THOR_GPU_LOCK and THOR_PIPELINE_LOCK. Include Foundation's foundation directory on PYTHONPATH.

Refresh: `python refresh_tela.py --foundation ../Thor-Foundation --repo <official-git-checkout> --commit <full-forward-commit> --output <new-candidate>`. Recorded commits provide reproducibility, not an upgrade lock. Resolve conflicts and validate before promotion. Full split compilation and isolated rendering passed; see release notes.

## 许可 / Licensing

保留 [Tela BSL 1.1](tela/LICENSE) 和 [Pico MIT](licenses/pico-MIT.txt) 声明；不附带模型或厂商二进制。自主代码公开许可尚未选定。
Retain [Tela BSL 1.1](tela/LICENSE) and [Pico MIT](licenses/pico-MIT.txt) notices. No weights or vendor binaries. The public license for independently authored code is not yet selected. See [NOTICE](NOTICE.md).

## 2026-12-31 · All-size native host budget policy (source-only reference)

`runtime/host_budget_policy.py` and `runtime/test_host_budget_policy.py` publish a portable opt-in policy derived from a locally qualified Tela 0.6.3 SM110a deployment. No existing public R3/R4 launcher or signed engine package is changed, and the policy does not grant a new engine qualification. The caller must separately verify signed engine identity, native argument legality, original big-page topology, managed volume/owner/mode and both guards. The policy accepts positive 32-aligned dimensions and a positive native frame count (including 1, 5, non-grid remake lengths and a 224-pixel official preset edge); it computes native RAM cap from actual ordinary memory headroom, with 2500 MiB hard floor, 512 MiB margin and 2917 MiB example ceiling, minimum cap 512 MiB. Use an explicit protected staging directory on a verified data volume, owner-only 0700, data reserve ≥8 GiB and output default ≥8 GiB (explicit local 6 GiB choice); check both throughout render, preserve original locks/temperature/swap and quality. No automatic model switching, cache relocation, private paths, signatures or binaries supplied. 1,235 reproduced geometry/frame predicates plus 11 separate safety policy checks passed. The locally signed engine and complete production wrapper are distinct; three actual isolated local renders using equivalent final predicate passed: 832×480/124f/8 steps with A/V 91.4s, 480×832/56f with A/V 47.69s, 1024×1024/1f PNG 25.89s. Original cache identity preserved and pages returned; temperatures max 74.593/62.093/51.687°C; this does not prove every possible size/reference/long-duration job fits hardware. Lack of capacity must fail safely rather than decrease quality or protection. No public binary release implied.


## Guarded native Serve source adapter

See [native Serve residency interface](runtime/serve-residency-policy.md) and the [matching Thor Studio external source](https://github.com/tobecsw/Thor-Studio/tree/4fb84bd7dc185010b88d537c962d89009da5b5a6/studio/native-residency). The historical source adapter is now paired with the [signed Tela 0.6.3 R6 package](https://github.com/tobecsw/Thor-Tela/releases/tag/v0.6.3-r6). Earlier signed releases remain available for rollback.
