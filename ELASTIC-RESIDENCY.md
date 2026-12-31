# Elastic text-layer residency / 文本弹性常驻

Tela v0.6.3 (ABI 5), pin `2fad9cdcaf5e39f2874c142f259dcad89a1a098e`. Reuses the existing SM110a native runtime, original H3/DiT, Qwen pageable ring and admission Ledger. The optional cache stores actual packed text-weight layers in Arena/Grant-managed GPU allocations, with exact asset/layout/device identity and phase-aware tail release. Independent new prompts are still encoded. No prompt, reference, KV or output content is cached by this layer.

## External replay / 外置补丁

From a clean official checkout at the pinned commit, apply `tela/patches/thor-r6.patch`, then `tela/patches/elastic-text.patch` with `git apply --check` before each application. Or use the combined `tela/thor.patch` (not both). [Patch stack and checksums](tela/patch-stack.json) records the verified 1349-file tree, and the existing `prepare_build_workspace.py` consumes the combined patch through `prepare_sources.py`. The complete replay and independent reverse/forward comparison matched all 1349 files. Build using the existing Foundation tools on the target or equivalent verified AArch64/SM110a toolchain; run doctor and qualify the resulting binary and matching launcher before manual installation. The previously signed engine remains the rollback choice. Upstream improvements should replace this patch when they provide equivalent behavior.

## Opt-in / 可选启用

Source default: **off**. On a locally qualified matching build, the root-owned audited native Serve service may set:

```ini
[Service]
Environment=TELA_THOR_ELASTIC_TEXT_CACHE_MIB=2048
```

The strict integer ceiling is 1–16384 MiB. It is an upper limit, not a reservation; 2048 MiB is the conservative tested starting point (7 layers), and 16384 MiB was explicitly enabled on the tested 45 GiB THOR-U (50 layers, 12.77 GiB actual cache). The cache grows only with original native/physical guard checks; available capacity and actual phase demands determine retained layers. Keep the original resources and safety configuration; do not enlarge the physical pool or alter hardware protection for this feature. Remove the opt-in (or roll back the previously qualified signed pair) to disable; drain and prove full native release before changing the service.

[Signed prebuilt Tela 0.6.3 R6](https://github.com/tobecsw/Thor-Tela/releases/tag/v0.6.3-r6) is available alongside this reproducible external source path. See [benchmark](BENCHMARK.md) for completed video and still results, genuine thermal stop, and validation scope.

## Credit / 致谢

The elastic-layer reuse concept follows [promisezackr's MIT-licensed THOR-U optimizations](https://github.com/promisezackr/Minimax-H3-Tela-Thor-U/tree/cbde7ab05fcd2749229b65b8dac8e7e81a9ce891). This integration uses Tela 0.6.3's actual lifecycle, admission ledger and mapped-file identity. Preserve the original [MIT license](licenses/promisezackr-MIT.txt), Tela BSL and other notices.
