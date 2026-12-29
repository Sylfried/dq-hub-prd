"""The hub's edition, read from edition.json at the root of its folder: "dev" (everything) or "prd" (the published one: no
points shown, no Designer; the page's window.EDITION, ports/hub_card.py). Without the file: dev."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
try:
    EDITION = json.loads((ROOT / "edition.json").read_text("utf-8")).get("edition") or "dev"
except (OSError, ValueError, AttributeError):
    EDITION = "dev"
