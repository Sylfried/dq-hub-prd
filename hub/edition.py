"""The hub's edition, read from edition.json at the root of its folder: "dev" (everything) or "prd" (the published one: no point
spent, every tab open from the start, points from the achievements alone, the hidden things revealed for free, no Designer, no
battles nor rushes; hub/bonus.py, the page's window.EDITION). Without the file: dev."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
try:
    EDITION = json.loads((ROOT / "edition.json").read_text("utf-8")).get("edition") or "dev"
except (OSError, ValueError, AttributeError):
    EDITION = "dev"
PRD = EDITION == "prd"
