#!/usr/bin/env python3
"""Deterministically (re)generate Artkal Mini-M preset palette files.

Outputs (in presets/):
    preset24.json  preset48.json  preset72.json
    preset96.json  preset120.json preset144.json
    preset221.json

Each file matches the schema:
    {
      "name": "Artkal Mini 72",
      "brand": "Artkal",
      "series": "Mini 2.6mm",
      "totalColors": 72,
      "colors": ["A1", "A2", ...]
    }

------------------------------------------------------------------------------
IMPORTANT -- DATA SOURCE CONSTRAINT
------------------------------------------------------------------------------
The official Artkal website
(https://www.artkalfusebeads.com/collections/mini-m-box-set) does NOT publish
the per-box-set color lists as text.  Each product page only states e.g.
"Contains: 24 colors"; the actual color codes exist only in the product
photos.  The official RGB chart PDF (M_MINI_Beads_RGB_Color_Chart_2025.pdf,
already used to build palette/artkal221.json) lists all 221 colors but does
NOT partition them into box sets.

Therefore:
  * preset221  -> derived automatically from palette/artkal221.json
                  (the full, authoritative 221-color master, sourced from the
                  official PDF).  No hardcoding.
  * preset24..144 -> read from data/preset_codes.json, which the user fills
                     from the official product color cards/photos.  Until a
                     list is provided, that preset is skipped with a warning.

This keeps generation deterministic and free of hardcoded color codes: rerun
`python tools/generate_presets.py` any time data/preset_codes.json changes.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MASTER_PATH = ROOT / "palette" / "artkal221.json"
DATA_PATH = ROOT / "data" / "preset_codes.json"
OUT_DIR = ROOT / "presets"

BRAND = "Artkal"
SERIES = "Mini 2.6mm"
PRESET_NUMS = [24, 48, 72, 96, 120, 144]
FULL_NUM = 221


def load_master() -> list[str]:
    """Return the ordered list of 221 color codes from the master palette."""
    with MASTER_PATH.open(encoding="utf-8") as fh:
        data = json.load(fh)
    codes = [c["code"] for c in data["colors"]]
    if len(codes) != FULL_NUM:
        raise SystemExit(f"ERROR: master palette has {len(codes)} colors, expected {FULL_NUM}")
    return codes


def load_preset_sources() -> dict[str, list[str]]:
    """Return {preset_number_str: [codes]} from the user-editable data file."""
    with DATA_PATH.open(encoding="utf-8") as fh:
        data = json.load(fh)
    return {k: v for k, v in data.items() if k.isdigit()}


def validate_codes(name: str, codes: list[str], master_set: set[str], expected: int) -> list[str]:
    """Return the validated, ordered code list or raise on any problem."""
    if len(codes) != expected:
        raise ValueError(f"{name}: expected {expected} codes, got {len(codes)}")
    seen: set[str] = set()
    for c in codes:
        if not isinstance(c, str) or not c:
            raise ValueError(f"{name}: empty/non-string code {c!r}")
        if c not in master_set:
            raise ValueError(f"{name}: code {c!r} does not exist in artkal221 master")
        if c in seen:
            raise ValueError(f"{name}: duplicate code {c!r}")
        seen.add(c)
    return codes


def write_preset(num: int, codes: list[str]) -> None:
    obj = {
        "name": f"Artkal Mini {num}",
        "brand": BRAND,
        "series": SERIES,
        "totalColors": num,
        "colors": codes,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"preset{num}.json"
    with out_path.open("w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print(f"  wrote presets/preset{num}.json  ({len(codes)} colors)")


def main() -> int:
    if not MASTER_PATH.exists():
        print(f"ERROR: master palette not found at {MASTER_PATH}", file=sys.stderr)
        return 1
    if not DATA_PATH.exists():
        print(f"ERROR: preset source data not found at {DATA_PATH}", file=sys.stderr)
        return 1

    master_codes = load_master()
    master_set = set(master_codes)
    sources = load_preset_sources()

    print("Generating Artkal Mini-M presets...")
    written = 0
    skipped = 0

    # preset221 = full authoritative master palette (derived, not hardcoded)
    try:
        codes221 = validate_codes("preset221", master_codes, master_set, FULL_NUM)
        write_preset(FULL_NUM, codes221)
        written += 1
    except ValueError as exc:
        print(f"  ERROR preset221: {exc}", file=sys.stderr)
        return 1

    # preset24..144 = from user-editable data file
    for num in PRESET_NUMS:
        key = str(num)
        raw = sources.get(key, [])
        if not raw:
            print(f"  skip   presets/preset{num}.json  (no data yet in data/preset_codes.json)")
            skipped += 1
            continue
        try:
            codes = validate_codes(f"preset{num}", raw, master_set, num)
            write_preset(num, codes)
            written += 1
        except ValueError as exc:
            print(f"  ERROR preset{num}: {exc}", file=sys.stderr)
            return 1

    print(f"\nDone: {written} written, {skipped} awaiting data.")
    if skipped:
        print("Fill the empty arrays in data/preset_codes.json and rerun this script.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
