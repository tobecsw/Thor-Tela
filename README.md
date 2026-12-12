# Thor-Tela
Layer 2: official Tela source integration, SM110a adapter and optimized kernels, generic guarded engine CLI.
Depends on Thor-Foundation and official Tela; never imports Thor-Studio.
- tela/: external build patch, adapter kernels, CMake config and provenance.
- runtime/engine_launch.py: independent launcher; expects explicit THOR_TELA_MODELS, THOR_TELA_SPILL, THOR_CUDA_ROOT, THOR_TELA_BINARY, THOR_OUTPUT_ROOT, THOR_STAGING_ROOT, THOR_FFPROBE, THOR_GPU_LOCK and THOR_PIPELINE_LOCK. Include Foundation's foundation directory on PYTHONPATH. Optional lifecycle integration is supplied by the deployer.
- prepare_build_workspace.py: generate an isolated build workspace from this repo and a Foundation checkout; common header copied only at build time.
- tools/legacy-build/: previously tested build/verification algorithms; use only Tela mode.
Example: python prepare_build_workspace.py --foundation ../Thor-Foundation --output /tmp/thor-tela-build-package
In that workspace prepare official source with prepare_sources.py tela --repo <official checkout> --output <fresh source>; create a native-verify-* stage with that source as tela/, the adapter as tela-adapter/, the configure-template.json and makefile.sha256 from foundation/, then use build_components.py --component tela with explicit resource and runtime settings.
The source reference describes the known-good build, not a runtime version lock. No upstream binaries or weights. Tela build patch remains subject to Tela license; preserve Pico MIT notice for adapted NVFP4 layout code.
