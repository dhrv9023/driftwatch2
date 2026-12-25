# Phase 3 environment

Home laptop, 2026-12-25. Coarse facts only: no user name, host name, path, address or exact model.

| Item | Value |
|---|---|
| System | Windows 11 Home, 15.2 GB RAM, 12 logical CPUs, mains power |
| GPU | 4 GB NVIDIA laptop GPU. The display and the browser use the integrated GPU: 0 MiB of the NVIDIA memory was in use without a model |
| Docker | Docker 29.10.2, Compose 5.8.1, WSL2 VM with 3.8 GiB (`memory=4GB`, ADR-0018 D28, unchanged) |
| Ollama | 0.40.25, bound to `127.0.0.1`, no setting changed |
| Python, uv, Git | 3.14.11, 0.13.17, 2.56.1 |

## Models

Both proofs in `outputs/` were run from commit `1280c77`. The live one is marked `+changes`: only PROGRESS.md and this file had changed.

Pulled from the official Ollama library on 2026-12-25; the digests were read back from `/api/tags` and match PLAN section 3.3. 5.90 GB is new (limit 6 GB).

| Tag | Digest | Size | Quantisation | Origin |
|---|---|---|---|---|
| granite4:3b | `89962fcc75239ac434cdebceb6b7e0669397f92eaef9c487774b718bc36a3e5f` | 2.10 GB | Q4_K_M | new |
| phi4-mini | `78fad5d182a7c33065e153a5f8ba210754207ba9d91973f57dffa7f487363753` | 2.49 GB | Q4_K_M | new |
| qwen2.5:1.5b | `65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b` | 0.99 GB | Q4_K_M | new |
| nomic-embed-text:v1.5 | `0a109f422b47e3a30ba2b10eca18548e944e8a23073ee3f3e947efcf3c45e59f` | 0.27 GB | F16 | new |
| all-minilm:l6-v2 | `1b226e2802dbb772b5fc32a58f103ca1804ef7501331012de126ab22f67475ef` | 0.05 GB | F16 | new |
| qwen2.5:3b | `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b` | 1.93 GB | Q4_K_M | already present |
| qwen2.5:7b | `845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e` | 4.68 GB | Q4_K_M | already present |

The two models that were already present were not changed or removed. The Prometheus documentation, the two images and the Python packages are pinned by commit, digest and lockfile (PLAN section 3).
