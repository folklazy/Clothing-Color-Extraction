"""Versioned human-readable observed palette, distinct from trained CCIHP12.

Thresholds describe an engineering naming convention, not calibrated accuracy.
Fractions are measured pixel support, never detection/model confidence.
"""

import colorsys
import math

COLOR_CATALOG = (
    {"id": "black", "label": "ดำ", "hex": "#1d2939", "group": "neutral"},
    {"id": "white", "label": "ขาว", "hex": "#fafafa", "group": "neutral"},
    {"id": "gray", "label": "เทา", "hex": "#8d98a8", "group": "neutral"},
    {"id": "red", "label": "แดง", "hex": "#e64b4b", "group": "warm"},
    {"id": "maroon", "label": "แดงเลือดหมู", "hex": "#7d2027", "group": "warm"},
    {"id": "orange", "label": "ส้ม", "hex": "#f19542", "group": "warm"},
    {"id": "brown", "label": "น้ำตาล", "hex": "#926c4b", "group": "warm"},
    {"id": "beige", "label": "ครีม / เบจ", "hex": "#dfd0b8", "group": "warm"},
    {"id": "yellow", "label": "เหลือง", "hex": "#edc44b", "group": "warm"},
    {"id": "lime", "label": "เหลืองอมเขียว", "hex": "#a8cf45", "group": "cool"},
    {"id": "green", "label": "เขียว", "hex": "#4d9971", "group": "cool"},
    {"id": "olive", "label": "เขียวขี้ม้า", "hex": "#65713b", "group": "cool"},
    {"id": "teal", "label": "เขียวอมฟ้า", "hex": "#268d8c", "group": "cool"},
    {"id": "sky_blue", "label": "ฟ้า", "hex": "#83c7e7", "group": "cool"},
    {"id": "blue", "label": "น้ำเงิน", "hex": "#487bc1", "group": "cool"},
    {"id": "navy", "label": "กรมท่า", "hex": "#1f355e", "group": "cool"},
    {"id": "purple", "label": "ม่วง", "hex": "#9570bf", "group": "cool"},
    {"id": "pink", "label": "ชมพู", "hex": "#e48fae", "group": "warm"},
)
_CATALOG_BY_ID = {entry["id"]: entry for entry in COLOR_CATALOG}


def describe_color(name, fallback_hex=None):
    entry = _CATALOG_BY_ID.get(name)
    if entry:
        return {**entry, "custom": False}
    return {
        "id": name,
        "label": name,
        "hex": fallback_hex or "#8d98a8",
        "group": "custom",
        "custom": True,
    }


def _srgb_to_lab(rgb):
    def linearize(channel):
        u = float(channel) / 255.0
        return u / 12.92 if u <= 0.04045 else ((u + 0.055) / 1.055) ** 2.4

    r, g, b = (linearize(c) for c in rgb)
    x = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047
    y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z = (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883

    def f(t):
        return t ** (1.0 / 3.0) if t > 0.008856 else 7.787 * t + 16.0 / 116.0

    fx, fy, fz = f(x), f(y), f(z)
    return 116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz)


def color_name(rgb):
    l_star, a_star, b_star = _srgb_to_lab(rgb)
    chroma = math.hypot(a_star, b_star)
    r, g, b = [float(x) / 255 for x in rgb]
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    h *= 360
    if l_star < 9.0 or (l_star < 16.0 and chroma < 14.0):
        return "black"
    # In CIELAB, dark chromatic garments (e.g. dark brown #5A4445) have compressed
    # absolute C* even when their HSV saturation is clearly chromatic (s >= 22%).
    # Scale the dark neutral chroma floor gently with L* while keeping low-chroma
    # charcoal / slate grays neutral.
    neutral_chroma = (
        max(8.5, 10.5 * (l_star / 50.0)) if (l_star < 50.0 and s >= 0.22) else 10.5
    )
    if chroma < neutral_chroma or (l_star > 86.0 and chroma < 11.0):
        return "white" if l_star >= 83.5 else ("black" if l_star < 22.0 else "gray")
    if chroma < 24.0 and l_star >= 68.0 and 15 <= h < 55:
        return "beige"
    if h < 18 or h >= 345:
        if l_star > 62.0 and chroma < 48.0:
            return "pink"
        if v < 0.54:
            return "maroon" if s >= 0.45 else "brown"
        return "red"
    if h < 43:
        return "brown" if v < 0.62 else "orange"
    if h < 65:
        return "brown" if v < 0.47 else "yellow"
    if h < 90:
        if s >= 0.38 and v >= 0.45:
            return "lime"
        return "olive" if v < 0.48 else "green"
    if h < 158:
        return "olive" if (v < 0.42 and s < 0.45) else "green"
    if h < 185:
        return "teal" if s >= 0.28 else "green"
    if h < 210:
        return "sky_blue"
    if h < 265:
        return "navy" if v < 0.44 else "blue"
    if h < 318:
        return "purple"
    return "pink" if v > 0.55 else "purple"


def observed_palette(clusters):
    grouped = {}
    for c in clusters:
        name = color_name(c.centroid_rgb)
        row = grouped.setdefault(
            name,
            dict(name=name, fraction=0.0, hex=c.hex_code, largest_cluster_fraction=0.0),
        )
        row["fraction"] += float(c.weight)
        if c.weight > row["largest_cluster_fraction"]:
            row["hex"] = c.hex_code
            row["largest_cluster_fraction"] = float(c.weight)
    return sorted(grouped.values(), key=lambda p: (-p["fraction"], p["name"]))


def extract_search_colors(palette, min_fraction=0.10, max_colors=4):
    selected = [p["name"] for p in palette if float(p.get("fraction", 0.0)) >= min_fraction][:max_colors]
    if not selected and palette:
        selected = [palette[0]["name"]]
    return selected
