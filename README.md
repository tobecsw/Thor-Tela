# Thor-Tela
Layer 2: official Tela source integration, SM110a adapter and optimized kernels, generic guarded engine CLI.
Depends on Thor-Foundation and official Tela; never imports Thor-Studio.
- tela/: external build patch, adapter kernels, CMake config and provenance.
- runtime/engine_launch.py: independent launcher; expects explicit THOR_TELA_MODELS, THOR_TELA_SPILL, THOR_CUDA_ROOT, THOR_TELA_BINARY, THOR_OUTPUT_ROOT, THOR_STAGING_ROOT, THOR_FFPROBE, THOR_GPU_LOCK and THOR_PIPELINE_LOCK. Include Foundation's foundation directory on PYTHONPATH. Optional lifecycle integration is supplied by the deployer.
- prepare_build_workspace.py: generate an isolated build workspace from this repo and a Foundation checkout; common header copied only at build time.
- tools/tela-tools/: Tela-only guarded build, source replay and refresh.
Example: python prepare_build_workspace.py --foundation ../Thor-Foundation --output /tmp/thor-tela-build-package
For a fresh build, add --repo <official-git-checkout> --stage <scratch>/native-verify-tela to the workspace preparation command. It replays and verifies the recorded upstream source, stages the external adapter and CMake template. Then run the workspace build_components.py with explicit --stage-root, --runtime, --deps, --gpu-lock, --pipeline-lock and --health-url (or --standalone on a dedicated board). CMake/Ninja/cuDNN Frontend are selected from --deps; no exact Ninja version is required.
The source reference describes the known-good build, not a runtime version lock. No upstream binaries or weights. Tela build patch remains subject to Tela license; preserve Pico MIT notice for adapted NVFP4 layout code.

Refresh: python refresh_tela.py --foundation ../Thor-Foundation --repo <official-git-checkout> --commit <full-forward-commit> --output <new-candidate>. The candidate contains only Tela code and updated source provenance; resolve conflicts explicitly, build and validate before promotion. No change to the installed engine.

Validation: independent Git refresh/replay and clean staging are covered by the fixture test. SM110a configure succeeded on the actual board; kernel bytes match the previously built and tested production engine. Fresh full split compilation is tracked separately from the isolated runtime comparison.
