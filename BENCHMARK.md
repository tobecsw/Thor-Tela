# Performance baseline / 性能基线

## 目标 / Target

768×448 · 124 frames · 24 fps · 8 steps · stereo audio · new prompt · no references · single pass · no upscaling or second pass.

对标 / Reference: [promisezackr / Minimax-H3-Tela-Thor-U](https://github.com/promisezackr/Minimax-H3-Tela-Thor-U), upstream Tela 0.5.1 and the author's reported 52.16 s. Target: reproducible end-to-end **<52.16 s** on THOR-U with the original safeguards and matching output specification.

## 实机 / Measured

| Profile | Physical pool / logical budget | Text / DiT / VAE (s) | Wall (s) | Peak temp °C / min ordinary RAM MiB |
|---|---|---:|---:|---:|
| Public 0.5.1 (author reported) | 51 GiB | 0.30 / 43.04 / 8.41 | 52.16 | 52.9 / — |
| Local 0.5.1 historical warm | 45 GiB | — | 56.26 | — |
| Local 0.6.3 R6 cold | 45 GiB / 40 GiB | 7.00 / 43.37 / 10.13 | 75.370 | 72.812 / 3989 |
| Local 0.6.3 R6 warm | 45 GiB / 40 GiB | 7.24 / 43.15 / 10.13 | 61.284 | 77.156 / 3938 |
| Elastic option, 2048 MiB ceiling warm | 45 GiB / 40 GiB | 6.29 / — / — | 60.243 | — |
| Elastic option, 16384 MiB ceiling, cold | 45 GiB / 40 GiB | — | 76.366 | — |
| **Elastic option, 16384 MiB ceiling, warm** | **45 GiB / 40 GiB** | **0.51 / 43.21 / 10.04** | **54.247** | — / 3909¹ |
| Official NVFP4 AWQ, first NFS pack + cold fill | 45 GiB / 40 GiB | 276.27 / 45.42 / 10.21 | 347.716 | — / — |
| **Official NVFP4 AWQ, warm (same process, fresh prompt)** | **45 GiB / 40 GiB** | **0.81 / 43.19 / 10.03** | **55.270** | 77.750 / 3820² |

² Minimum/maximum across the two official AWQ runs; see the full qualification below.

¹ Minimum across the high-ceiling validation sequence. The third consecutive 124-frame attempt stopped on the original 80 °C application thermal guard (80.343 °C); no output was claimed. Full pool released and Media recovered. Peak pool of completed high-ceiling work: 35.70 GiB. A separate two-reference 480×832/56f render completed in 65.348 s, max temperature 70.937 °C, pool 35.70 GiB, min host RAM 3589 MiB.

**7.037 s faster** than the preceding warm local baseline (11.5%); text encoding is **14.2× faster**, with all 50 text layers and all 50 DiT layers resident under the unchanged physical pool. The 9.20 elastic result is 2.087 s from the target; the separately validated 9.29 runtime is recorded below. The public reference reports INT8 text and BF16 attention; local uses NVFP4 text and FP8 attention request settings, with actual dispatch dependent on the native kernels. Pool size, precision, cooling and output-stage timing differ. Output-quality equivalence is not assumed.


## Official NVFP4 AWQ / 官方 AWQ 实机验收

Official Comfy-Org text encoder, [source artifact](https://huggingface.co/Comfy-Org/MiniMax-H3/blob/692fad86c2884d799044955bfdcd9a5bdccd98a9/text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors) · [download](https://huggingface.co/Comfy-Org/MiniMax-H3/resolve/692fad86c2884d799044955bfdcd9a5bdccd98a9/text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors) · [ModelScope publisher repository](https://modelscope.cn/models/Comfy-Org/MiniMax-H3). Verified reference: 15,687,142,551 bytes, SHA256 `35a88d51044231fe332301d7a62aa81e3f2cba62febeb446e2c1e3e0ef76f2c6`.

Same qualified native Tela 0.6.3 SM110a engine and baseline geometry: 768×448, 124 frames, 24 fps, 8-step Euler / CFG 1 / Turbo LoRA 1.0, no references, INT8 DiT/video VAE, FP8 attention request, stereo AAC 32 kHz. Official AWQ native layout `comfy_awq`, `pre_scale=yes` (100 actual o/down pre-scale tensors). Source weight read-only over a temporary restricted NFSv4.1 mount; independent writable native packed cache. This is an isolated qualification, not a permanent storage-service configuration or a change to existing production model selection.

| Stage / 阶段 | First (cold + pack) | Warm, fresh prompt |
|---|---:|---:|
| Native pack/open / 权重打包读取 | 204.10 s | 0.02 s (cache hit) |
| Text phase (includes cold prepare and fill) / 文本阶段 | 276.27 s | **0.81 s** |
| DiT | 45.42 s | 43.19 s |
| VAE | 10.21 s | 10.03 s |
| Native core / 原生核心 | 332.18 s | 54.22 s |
| End-to-end / 成片 | 347.716 s | **55.270 s** |
| Text resident / cold layers | 50 / 50 | 50 / 0 |
| Main DiT residency | 50/50, 0 streamed | 50/50, 0 streamed |

Actual text cache 13,717,888,000 B, physical pool peak 35.70 GiB, same process across two new prompts. Both outputs passed full independent decode, H.264 yuv420p, 768×448/124 frames/24 fps with AAC 32 kHz stereo. 398 guard samples: min ordinary RAM 3820 MiB, peak TJ 77.750 °C, GPU 77.625 °C, no swap or reserved-page leak, original disk floors retained. Direct drain 0.65 s; all 23040 pages returned, normal Media restored. The first pack's NFS server-byte counters were about 14.93 GB read from the official weight and 14.91 GB written to the derived cache, followed by about 13.72 GB read for first GPU text-layer fill. Observations taken during warm processing and at completion showed no additional NFS server-byte transfer. The preparation time belongs to cold setup, not to warm generation.

Official AWQ's warm 55.270 s is 1.023 s longer than the earlier local compatible NVFP4 baseline of 54.247 s (different text weights and storage path), while still 9.81% faster than the preceding R6 warm baseline of 61.284 s. The public reference target remains 52.16 s. No quality equivalence is inferred from timing alone.

## Optional cuDNN 9.29 runtime / 可选 cuDNN 9.29 运行库

2026-12-31 · Same signed Tela 0.6.3 elastic engine, local compatible NVFP4 text profile (distinct from the official AWQ row), INT8 DiT/video VAE, same fixed geometry/steps, audio, codec, 45 GiB physical / 40 GiB logical, and ALGO off. Official vendor ARM64 cuDNN 9.29.0.40 runtime was tested as a separate, reversible library version. The original cuDNN 9.20 remains the reference installation and rollback. CUDA 13.5.1, cuBLAS 13.11 and the board's OEM driver/firmware were unchanged.

| Runtime / 运行库 | Native core (s) | TE / DiT / VAE (s) | Wall through verified artifact (s) | Peak °C / min RAM MiB |
|---|---:|---:|---:|---:|
| 9.20, same-profile comparison cold | 61.41 | 7.59 / 43.38 / 10.25 | 75.316 | 72.187 / 1971³ |
| 9.20, same-profile comparison warm | 54.09 | 0.57 / 43.18 / 10.12 | 54.681 | 77.312 / 3940 |
| 9.29, isolated cold | 61.39 | 7.61 / 43.45 / 10.12 | 75.337 | 73.656 / 3962 |
| **9.29, isolated warm (fresh prompt)** | **52.61** | **0.51 / 41.89 / 10.03** | **53.600** | **78.500 / 3924** |
| 9.29, selected production loader cold | 59.98 | 7.59 / 42.00 / 10.18 | 73.240 | 74.250 / 3973 |

³ One isolated 9.20 cold diagnostic RAM sample was below 2500 MiB (the unchanged three-consecutive-sample protection did not trigger); warm and all 9.29 trials stayed above the floor. The matched 9.20 runs used lightweight phase observation. Warm wall improves 1.081 s (1.98%) versus the matched 9.20 comparison; the earlier best 54.247 s remains recorded. The 52.16 s public target is still 1.440 s away. Both runtimes use the same model, sampling settings, and 50/50 main DiT plus 50-layer text residency; peak GPU pool 35.70 GiB. Both 9.29 outputs passed full H.264 yuv420p 124-frame / 24 fps and AAC 32 kHz stereo validation. Same-seed output is **not bit-identical** across library versions: video SSIM 0.961581 cold / 0.991469 warm, PSNR 32.16 / 44.78 dB; decoded audio had no clipped or nonfinite samples (cold correlation 0.9924). The selected production loader reproduced the isolated 9.29 cold artifact exactly. All pool pages returned after validation; no swap, ordinary-RAM or thermal guard reduction.

Official [cuDNN 9.29 release notes](https://docs.nvidia.com/deeplearning/cudnn/backend/v9.29.0/release-notes.html) and [support matrix](https://docs.nvidia.com/deeplearning/cudnn/backend/v9.29.0/reference/support-matrix.html). The generic matrix does not list CC 11.0; this is a measured local runtime option, not an assertion of vendor-wide automotive support. The official package and exact SHA are in [Foundation setup](https://github.com/tobecsw/Thor-Foundation/blob/main/GETTING-STARTED.md#optional-cudnn-929-runtime--可选-cudnn-929-运行库). Keep vendor libraries separately installed, do not mix component versions, and validate actual loaded libraries, same-profile output, resources, and an idle rollback. The public signed engine/package remains unchanged.

## cuDNN 9.28.1 comparison / cuDNN 9.28.1 对照

2026-12-31 · An additional official ARM64 runtime (9.28.1.4) was qualified in an isolated DATA directory with all ten components matching, actual SM110 cubins present and native doctor passing. Same signed Tela 0.6.3 engine, compatible local NVFP4 text profile (not official AWQ), identical 768×448/124f/8-step/audio prompts and seeds as the published 9.29 comparison, 45 GiB physical / 40 GiB logical, ALGO off. Runtime application guard 85 °C, entry/cache growth 75 °C; the original hardware protection was unchanged.

| Candidate | TE / DiT / VAE (s) | Core (s) | Verified wall (s) | Peak °C / min RAM MiB |
|---|---:|---:|---:|---:|
| 9.28.1 cold | 7.61 / 42.59 / 10.24 | 60.67 | 74.359 | 74.718 / 3949 |
| **9.28.1 warm, new prompt** | **0.53 / 41.91 / 10.03** | **52.65** | **53.596** | **76.906 / 3924** |

Both same-seed MP4 SHA and full decoded RGB/PCM were identical to the corresponding 9.29 outputs. Six actual native cuDNN component mappings were all 9.28.1, both DiT/text 50-layer resident, zero streamed blocks, 35.70 GiB peak, and all 23040 pages returned. The warm trial followed 78.291 s cooling to ≤45 °C sustained for 15 samples (entry maximum 44.562 °C); this is reported separately from generation time. The corresponding 9.29 warm wall is 53.600 s: **0.004 s difference is not evidence of a material improvement**. Cold 9.28.1 74.359 s lies between the 9.29 isolated and selected-loader observations. The selected production runtime remains 9.29, the signed engine remains unchanged, and 9.20 is retained as the reference rollback. No vendor files are redistributed, no new release is implied.

<a id="official-awq-cudnn-929"></a>
## Official AWQ + cuDNN 9.29 / 官方 AWQ + cuDNN 9.29

2026-12-31 · Same official AWQ artifact, signed SM110a Tela 0.6.3, 768×448/124 frames/24 fps/8-step Euler, CFG 1, Turbo LoRA 1, stereo audio, no reference image, original 45 GiB physical / 40 GiB logical pool, ALGO off. Direct wired, temporary read-only NFS access used the previously verified native packed cache; no repacking or production model substitution. Both complete runs used the original 80 °C runtime and 75 °C entry/cache-growth safeguards.

| Run / 实测 | Text / DiT / VAE (s) | Core (s) | Wall through verified artifact (s) | Peak °C / min ordinary RAM MiB |
|---|---:|---:|---:|---:|
| First direct cold (cache hit, first GPU fill) | 64.18 / 42.04 / 10.16 | 116.57 | 130.480 | 74.406 / 3949 |
| Repeat direct cold (same seed, identical MP4 SHA) | 71.19 / 42.05 / 10.16 | 123.60 | 136.965 | 75.156 / 3952 |
| **Warm, different prompt, same process** | **0.68 / 41.92 / 10.08** | **52.84** | **53.589** | **76.937 / 3915** |

The first GPU fill read ~13.72 GB of existing packed weights over direct wired NFS; packing/open was a cache hit, not a new pack. The verified warm request reused all 50 text layers (zero cold layers; 13,717,888,000 B), all 50 DiT layers (zero streamed blocks), with a 35.70 GiB peak; the NFS server-byte increment was only 217,088 B. It improves the earlier official AWQ/9.20 warm 55.270 s by 1.681 s (3.04%); the 52.16 s public target remains 1.429 s away.

Thermal accumulation matters: the initial direct warm attempt logged native core 52.89 s but hit the original 80 °C guard at 80.062 °C before artifact validation, so it is not a passing wall result. Before the successful warm run the same resident process cooled for **102.938 s**, with all three sensors ≤45 °C across 15 consecutive samples; warm-entry peak 44.500 °C. Cooling is recorded separately from warm generation and belongs in sustained production throughput planning. The prior SSH-forwarded cold attempt read 13.867 GB but exceeded the original 1200 s deadline; direct wired access resolved that transfer bottleneck.

Both completed cold/warm outputs passed full independent H.264 yuv420p / 768×448 / 124-frame / 24 fps and AAC 32 kHz stereo decode. Across 9.20 and 9.29 same-seed outputs are not bit-identical: cold/warm SSIM 0.922276/0.980944, PSNR 24.52/42.02 dB; PCM correlation 0.98616/0.90353, no clipped samples. All 23040 pages returned, zero swap, both disk floors, actual six cuDNN 9.29 component mappings, and normal Media restored. Temporary access was revoked; no vendor libraries, weights or test media are distributed.

After this measured benchmark, the tested board's **application** runtime thermal limit was explicitly adjusted from 80 to 85 °C in the guarded Studio/native fallback layer; initial admission/cache growth and Pico/Media switching remain at 75 °C. The local board exposed OEM hot/critical trip points at 125 °C; this is not a continuous operating-temperature rating. Hardware/firmware/driver/underlying thermal throttling were not changed, missing/invalid sensors remain fail-closed, and the 80 °C predecessor remains recoverable. No post-change 85 °C render is claimed by the results above.

## Continuous still generation / 连续生图

Same portable 0.6.3 elastic engine, same native PID, different fresh prompts, FL2VA profile, 1024×1024 PNG, 1 frame, 2 steps, no audio/LoRA.

| Run | Text (s) | DiT residency | Text residency | Wall (s) |
|---|---:|---|---|---:|
| Cold / 首张 | 7.53 | 50/50 | 50 filled | 34.863 |
| Warm / 第二张 | 0.53 | 50/50 | 50 reused, zero cold layers | **13.548** |

Peak 36.13 GiB, 49.687 °C, ordinary RAM min 4490 MiB, zero swap, valid PNGs, direct drain 0.525 s with all 23040 pages returned. Still measurements are separate from video target.

## Reproduction / 复现

- Pin the exact source and [patch stack](tela/patch-stack.json); use [Foundation setup](https://github.com/tobecsw/Thor-Foundation/blob/main/GETTING-STARTED.md) and [native Serve](https://github.com/tobecsw/Thor-Studio/tree/main/studio/native-residency).
- Compare consecutive different synthetic prompts under the same qualified model, LoRA, sampling, pixel/frames, audio, codec, startup profile and pool. Record cold and warm wall time from admission through validated artifact, native phase times, actual resident layers/cold layers/streamed blocks, process identity and thermal/ordinary RAM/physical pool samples. A repeated-prompt embedding cache hit does not count.
- Keep the original 45 GiB pool and 40 GiB logical native budget, runtime 80 °C for the recorded benchmark (the subsequent local 85 °C application option is described above), startup/cache-growth 75 °C, 2500 MiB ordinary host floor (3500 MiB for cache growth), swap disabled, volume reserves and lock/signed checks. Stop safely at limits; do not retry a failed job automatically.
- Validate full stream decode, output geometry/124 frames/24 fps/H.264 plus stereo AAC at 32 kHz, review the actual output quality, and prove full native drain. Native tail eviction is exercised by CPU fixtures; pressure-induced eviction has not yet been triggered by the video profiles above.

The benchmark records actual observations on one tested automotive THOR-U. Maintain this single table for comparisons; only call the public target surpassed after repeatable passing same-spec fresh-prompt runs. No model files or test media are distributed.


## Historical profiles / 历史专项实测

| Version or profile | Geometry and steps | Wall s | Ordinary RAM min MiB | Peak °C |
|---|---|---:|---:|---:|
| v0.1.0 rebuild (historical) | 768×448, 56f, audio | 46.08 (prior 46.11, identical output SHA) | — | — |
| 0.5.24 | 768×448, 56f, 8 steps, audio | 44.60 | 2688 | — |
| 0.6.1 R3 | 768×448, 56f, 8 steps, audio | 44.27 | 2620 | 58.406 |
| 0.6.2 R4 | 768×448, 56f, 8 steps, audio | 46.48 | 2507 | 60.5 |
| 0.6.3 R6 | 768×448, 56f, 8 steps, audio | 46.01 | 4520 | 60.593 |
| R6 host budget | 832×480, 124f, 8 steps, audio | 91.4 | 4318 | 74.593 |
| R6 host budget | 480×832, 56f, 8 steps, audio | 47.69 | 4543 | 62.093 |
| R6 host budget | 1024×1024, 1f PNG | 25.89 | 4780 | 51.687 |

The R4/R6 same-56f decoded A/V comparison matched. Distinct image/video geometries are separate acceptance profiles, not interchangeable speed rankings. Historical measurements without a recorded quantity remain blank.

<a id="tela-064-r4"></a>

## 2027-01-02 · Tela 0.6.4 R4

Official NVFP4 AWQ, 768x448 / 124 frames / 24 fps / 8-step Euler, CFG1, Turbo LoRA 1.0, no references, one pass, no upscaler, stereo AAC 32 kHz; same 45 GiB physical / 40 GiB logical pool and cuDNN 9.29. The corrected external stack preserves the newer upstream capabilities while restoring H3 INT8 throughput.

| Qualified run | TE / DiT / VAE (s) | Native core (s) | End-to-end (s) |
|---|---:|---:|---:|
| 0.6.3 R6 cold, same fixture | - | - | 136.965 |
| 0.6.3 R6 warm, fresh prompt | - / 41.94 / - | 52.81 | 52.965 |
| 0.6.4 R4 cold | 71.12 / 42.09 / 10.11 | 123.56 | 136.925 |
| 0.6.4 R4 warm, fresh prompt | 0.59 / 41.96 / 10.05 | 52.80 | **53.124** |
| 0.6.4 R4 warm, repeated prompt | 0.00 / 41.89 / 10.04 | 52.03 | **52.385** |

Cold/warm decoded video and audio acceptance matched historical/repeated outputs; 50/50 resident DiT, dual-resident text, zero warm model payload bytes and no heap parks. Whole-scope peak TJ 76.843 C, minimum ordinary RAM 3671 MiB, peak GPU pool 35.70 GiB for video. The same native process produced a verified 1024x1024 two-step PNG (core 14.36 s, pool peak 36.13 GiB). Local production/media qualification passed. Fresh-prompt R4 wall is 0.159 s above the matched R6 baseline (0.30%), with native core essentially unchanged. The repeated-prompt row is not a fresh-prompt result and does not count against the public 52.16 s target. [Pinned source stack](tela/stacks/v0.6.4-r4).

