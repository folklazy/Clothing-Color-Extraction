# Integration Contract — Clothing Color Extraction

## Upstream Input (from Human Parsing)
- **Image:** Original `uint8` **RGB** frame (`H × W × 3`); never overlay RGB, never raw BGR.
- **Garment Mask:** Binary mask per person for `UPPER` (CIHP `5 UpperClothes + 7 Coat`) or `LOWER` (CIHP `9 Pants + 12 Skirt`) after detector-mask ownership clipping.
- **Minimum Pixel Policy:** Require `>= 40` pixels before and after `MaskPreprocessor` boundary erosion (`5×5` ellipse when `>= 80` px, fallback `3×3` / uneroded); otherwise return `status = "unknown"` (never fabricate black/gray).

## Runtime Methods & Separation of Concerns
1. **Classifier (12 CCIHP classes: 1 Dark .. 12 Multicolor):**
   - **Web App Active Method (`m4_lab`):** `M4_CATEGORY_LAB_PROTOTYPES_v1` (pure JSON artifact, CPU, operates directly on `UPPER`/`LOWER`).
   - **Benchmark #1 Strict Accuracy (`t4_mlp`):** `T4_MLP_62_64_32_12_v1` (62D features + native category 5/7/9/12 one-hot, CPU).
   - **Standalone Library Default:** `prototype_rules_v2` (unchanged compatibility API).
2. **Observed Palette (18 shade groups + representative RGB/HEX + pixel fraction):**
   - Computed separately via `runtime/color_contract.py` for the Web **Color Spectrum Bar** and **AND Upper/Lower + HEX Search**.
   - `fraction` is measured pixel support — **never** classifier confidence or accuracy probability.
3. **Near-Grayscale / IR Guard:** Flag warning when median RGB channel spread `< 4` (cannot certify visible-light hue).
