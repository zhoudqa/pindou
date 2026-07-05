#!/usr/bin/env python3
"""Validate every preset file under presets/ against palette/artkal221.json.

For each presetN.json it checks:
  * every code exists in the artkal221 master palette
  * no duplicate codes
  * the color count matches the number in the filename (and totalColors)

Prints, for example:
    \u2714 preset24.json
    \u2714 preset221.json
    \u2714 All presets validated successfully.

Exits non-zero if any preset fails or is missing.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MASTER_PATH = ROOT / "palette" / "artkal221.json"
PRESETS_DIR = ROOT / "presets"
EXPECTED = [24, 48, 72, 96, 120, 144, 221]


def load_master_codes() -> set[str]:
    with MASTER_PATH.open(encoding="utf-8") as fh:
        data = json.load(fh)
    return {c["code"] for c in data["colors"]}


def check_preset(path: Path, master: set[str]) -> tuple[bool, str]:
    num = int(re.search(r"(\d+)", path.stem).group(1))
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)

    colors = data.get("colors", [])
    total = data.get("totalColors")

    if total != num:
        return False, f"totalColors={total} but filename says {num}"
    if len(colors) != num:
        return False, f"expected {num} colors, found {len(colors)}"

    seen: set[str] = set()
    for c in colors:
        if c not in master:
            return False, f"code {c!r} not in artkal221 master"
        if c in seen:
            return False, f"duplicate code {c!r}"
        seen.add(c)
    return True, f"{num} colors ok"


def main() -> int:
    if not MASTER_PATH.exists():
        print(f"ERROR: master palette not found at {MASTER_PATH}", file=sys.stderr)
        return 1
    master = load_master_codes()

    ok = True
    for num in EXPECTED:
        path = PRESETS_DIR / f"preset{num}.json"
        if not path.exists():
            print(f"\u2716 preset{num}.json  (missing -- run tools/generate_presets.py)")
            ok = False
            continue
        passed, msg = check_preset(path, master)
        if passed:
            print(f"\u2714 preset{num}.json")
        else:
            print(f"\u2716 preset{num}.json  -- {msg}")
            ok = False

    if ok:
        print("\u2714 All presets validated successfully.")
        return 0
    print("\u2716 Validation failed.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
