"""Write JSON copies of every trial (trials/json/) from the YAML source.

    python tools/export_json.py          # rewrite the JSON files
    python tools/export_json.py --check  # exit 1 if any JSON file is out of date
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    out_dir = ROOT / "trials" / "json"
    stale = []
    for src in sorted((ROOT / "trials").glob("*.yaml")):
        text = json.dumps(yaml.safe_load(src.read_text()), indent=2) + "\n"
        dst = out_dir / f"{src.stem}.json"
        if "--check" in sys.argv:
            if not dst.exists() or dst.read_text() != text:
                stale.append(dst.name)
        else:
            out_dir.mkdir(exist_ok=True)
            dst.write_text(text)
            print("wrote", dst.relative_to(ROOT))
    if stale:
        print("out of date:", ", ".join(stale))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
