import csv, hashlib, json, py_compile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_seven_methods_canonical_results_and_timing():
    rows = list(csv.DictReader((ROOT / "reports/color-methods-20261101/METHOD_RESULTS.csv").open(encoding="utf-8")))
    assert len(rows) == 7
    by_m = {r["method"]: r for r in rows}
    assert int(by_m["T4_MLP_62_64_32_12_v1"]["correct_regions"]) == 422
    assert int(by_m["M4"]["correct_regions"]) == 415

    t = json.loads((ROOT / "reports/COLOR_METHOD_TIMING_V2.json").read_text(encoding="utf-8"))
    assert t["summary"]["status"] == "COMPLETE"
    assert t["verification"]["status"] == "PASS"
    assert len(t["summary"]["results"]["ccihp_614"]) == 7
    assert len(t["summary"]["results"]["cctv600_first200"]) == 7

def test_manifest_excludes_weights_and_adapters_compile():
    man = json.loads((ROOT / "models/MANIFEST.json").read_text(encoding="utf-8"))
    assert man["weights_committed"] is False
    py_compile.compile(str(ROOT / "runtime/color_contract.py"), doraise=True)
    py_compile.compile(str(ROOT / "runtime/color_methods.py"), doraise=True)

def test_provenance_sha256_inventory_matches_disk():
    rows = list(csv.DictReader((ROOT / "provenance/FILE_INVENTORY.csv").open(encoding="utf-8")))
    assert len(rows) >= 70
    for r in rows:
        p = ROOT / r["dst_path"]
        assert p.is_file(), f"Missing {r['dst_path']}"
        assert hashlib.sha256(p.read_bytes()).hexdigest() == r["sha256"]
