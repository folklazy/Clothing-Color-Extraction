# Clothing Color Extraction — 7-Method Benchmark & Production Engine

![CI](https://github.com/folklazy/Clothing-Color-Extraction/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Web Live](https://img.shields.io/badge/Web%20Live-M4%20LAB%20Prototypes%20(2.3ms%20CPU)-10B981)
![Strict Acc #1](https://img.shields.io/badge/Strict%20Acc%20%231-T4%20MLP%20(68.73%25)-6366F1)
![License](https://img.shields.io/badge/License-MIT-blue)

**A modular Python package, FastAPI service, and 7-method comparative benchmark for garment color classification under CCTV lighting — cleanly separating 12-class semantic color labels from observed RGB/HEX appearance palettes.**

แพ็กเกจและงานวิจัยเปรียบเทียบการสกัดสีเสื้อผ้า **7 วิธี** บนชุดข้อมูล **CCIHP (614 oracle garment regions)** พร้อมผลจับเวลา CPU มาตรฐานเดียวกัน (`COLOR_SEVEN_METHOD_CPU_TIMING_V2`, 614/614 parity PASS) และสถาปัตยกรรมแยก **กลุ่มสี 12 คลาส** ออกจาก **เฉดสีจริงจากภาพ (Observed RGB/HEX + Pixel Fractions)**

---

## Visual Benchmark Evidence

<table>
  <tr>
    <td><img src="reports/color-methods-20261101/METHOD_COMPARISON.svg" alt="7-Method Accuracy and Macro-F1 Comparison" /></td>
    <td><img src="reports/color-methods-20261101/PER_COLOR_F1.svg" alt="Per-Color F1 Breakdown across 12 Garment Colors" /></td>
  </tr>
  <tr>
    <td align="center"><b>7-Method Accuracy & Macro-F1 Comparison</b></td>
    <td align="center"><b>Per-Color F1 Breakdown (12 Garment Classes)</b></td>
  </tr>
</table>

<p align="center">
  <img src="examples/assets/color_diagnostics.png" alt="Color Extraction Diagnostic Output" width="76%" />
</p>

---

## 7-Method Benchmark & Harmonized CPU Latency (`threads=2`, Warmup 1 + 3 Passes)

Source: [`reports/color-methods-20261101/METHOD_RESULTS.csv`](reports/color-methods-20261101/METHOD_RESULTS.csv) · [`reports/COLOR_METHOD_TIMING_V2.json`](reports/COLOR_METHOD_TIMING_V2.json)

| Method | CCIHP Strict Acc (614) | CCIHP Macro-F1 (614) | CCIHP CPU Mean | CCTV600-first200 CPU Mean (463 regions) | Role |
|---|---:|---:|---:|---:|---|
| **`M4` (Category LAB Prototypes)** ⭐ | **67.59%** | **58.07% (#1)** | **2.34 ms** | **2.29 ms** | **Web Live Default (`m4_lab`)** — #1 Macro-F1, ~6x faster than MLP |
| **`T4_MLP_62_64_32_12_v1`** | **68.73% (#1)** | 52.55% | 13.65 ms | 14.09 ms | **Benchmark #1 Strict Acc** / Reversible rollback (`t4_mlp`) |
| `M5` | 66.29% | 56.22% | 150.02 ms | 146.33 ms | High-cost baseline |
| `M3` | 66.12% | 56.35% | 2.35 ms | 2.26 ms | Fast LAB baseline |
| `M1` | 64.01% | 54.19% | **0.44 ms** | **0.43 ms** | Ultra-fast baseline |
| `prototype_rules_v2` | 58.31% | 47.47% | 13.02 ms | 13.40 ms | Rule-based baseline |
| `M2` | 55.21% | 29.05% | 1.60 ms | 1.67 ms | Baseline |

> **Architectural Highlight:** Semantic color classification (`M4` on CPU, with reversible switch to `T4 MLP`) is decoupled from **Observed Palette** extraction (real RGB/HEX swatches & pixel fractions across 18 base shade groups), preserving visual truth without conflating it with taxonomy labels. See [`docs/WEBSITE_COLOR_METHOD_TH.md`](docs/WEBSITE_COLOR_METHOD_TH.md).

---

## Quickstart & Testing

```bash
# Run core garment color package unit tests (30 tests)
PYTHONPATH=src python -m unittest discover -s tests -p "test_*.py" -v

# Run benchmark contract & timing verification (3 tests)
pytest -q tests/test_color_delivery_contract.py
```

---

## Repository Guide

- [`src/garment_color/`](src/garment_color/) — Core color spaces, LAB prototypes, feature extractors, taxonomy & inference engine
- [`api/`](api/) — Standalone FastAPI wrapper
- [`runtime/color_contract.py`](runtime/color_contract.py) & [`runtime/color_methods.py`](runtime/color_methods.py) — Production Web Platform adapters (`m4_lab` / `t4_mlp`)
- [`docs/INTEGRATION_CONTRACT.md`](docs/INTEGRATION_CONTRACT.md) · [`docs/WEBSITE_COLOR_METHOD_TH.md`](docs/WEBSITE_COLOR_METHOD_TH.md) · [`SUMMARY_TH.md`](SUMMARY_TH.md)
- [`models/MANIFEST.json`](models/MANIFEST.json) — SHA256 artifact registry (noncommercial checkpoints excluded)

---

## Project Ecosystem

Part of the [**Human Body Extraction from CCTV**](https://github.com/folklazy/Human-Body-Extraction) portfolio:  
[1. YOLO Segmentation](https://github.com/folklazy/YOLO-Instance-Segmentation) · [2. Human Parsing](https://github.com/folklazy/Human-Parsing) · **3. Clothing Color** · [4. CCTV Dataset & QA](https://github.com/folklazy/CCTV-Ground-Truth-Dataset) · [5. Web Platform](https://github.com/folklazy/Human-Body-Extraction-Web-Platform) · [End-to-End Capstone](https://github.com/folklazy/A-Comparative-Study-of-YOLO-Based-Instance-Segmentation)
