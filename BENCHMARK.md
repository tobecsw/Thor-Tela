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

¹ Minimum across the high-ceiling validation sequence. The third consecutive 124-frame attempt stopped on the original 80 °C application thermal guard (80.343 °C); no output was claimed. Full pool released and Media recovered. Peak pool of completed high-ceiling work: 35.70 GiB. A separate two-reference 480×832/56f render completed in 65.348 s, max temperature 70.937 °C, pool 35.70 GiB, min host RAM 3589 MiB.

**7.037 s faster** than the preceding warm local baseline (11.5%); text encoding is **14.2× faster**, with all 50 text layers and all 50 DiT layers resident under the unchanged physical pool. The next target is 2.087 s away. The public reference reports INT8 text and BF16 attention; local uses NVFP4 text and FP8 attention request settings, with actual dispatch dependent on the native kernels. Pool size, precision, cooling and output-stage timing differ. Output-quality equivalence is not assumed.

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
- Keep the original 45 GiB pool and 40 GiB logical native budget, actual runtime 80 °C, startup/cache-growth 75 °C, 2500 MiB ordinary host floor (3500 MiB for cache growth), swap disabled, volume reserves and lock/signed checks. Stop safely at limits; do not retry a failed job automatically.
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
