# Source Inventory — Clothing Color Extraction

Audited: 2026-12-03 (Asia/Bangkok). Original source repositories remain untouched.

| Source Repository | Audited Commit / Branch | Included in Delivery Repo | Excluded (and Why) |
|---|---|---|---|
| `folklazy/Garment-Color-Extractor` | `study/color-timing-v2-20261201 @ f2caf4cb8cbf7727756325013797001f20205159` (includes `main @ 4ecdbb5afaecf3b559dfde777ba1fbdc22539de6`) | `src/garment_color/*`, `api/*`, `configs/*`, `registry/*`, `manifests/*`, `reports/*` (canonical 7-method results + `COLOR_METHOD_TIMING_V2.json`), `docs/WEBSITE_COLOR_METHOD_TH.md`, `docs/research/*`, `scripts/*`, `examples/*`, `tests/*` | `outputs/` (noncommercial trained `.pt`/`.joblib`/`.json` artifacts, `private_cctv_gallery/`), `docs/history/*_before_review.md` |
| `folklazy/Body-Extraction-Human-WebApp` (Private) | `main @ 5c6099f0332ca66b7f9db5aa25ca6965a9a2fc17` | `inference/color_contract.py`, `inference/color_methods.py` (Web observed-palette & M4 runtime adapters) | Web API/UI/DB/secrets (belong in repo #5 Private) |

Exact per-file SHA256 records are stored in `provenance/FILE_INVENTORY.csv`.
