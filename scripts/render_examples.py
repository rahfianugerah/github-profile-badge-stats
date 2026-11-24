"""Render this app's cards from the test fixtures into docs/example/, the images the README shows.

Usage:
    python scripts/render_examples.py
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("PAT_1", "example-token")

from fastapi.testclient import TestClient  # noqa: E402

from app import cards  # noqa: E402
from app import main as service  # noqa: E402
from app.scoring import DECORATIONS, LADDERS, Badge  # noqa: E402
from app.svg import render  # noqa: E402
from app.themes import NAMES, palettes  # noqa: E402
from tests import fakes  # noqa: E402

OUT = ROOT / "docs" / "example"
USER = "username=user-0001"
REQUESTS = {
    "dashboard": f"/api/card?{USER}",
    "dashboard-pie": f"/api/card?{USER}&layout=pie",
    "dashboard-terminal": f"/api/card?{USER}&style=terminal&sections=stats,langs",
    "stats": f"/api/stats?{USER}",
    "stats-terminal": f"/api/stats?{USER}&style=terminal",
    "badges": f"/api/badges?{USER}",
    "badges-terminal": f"/api/badges?{USER}&style=terminal&hide=followers,issues,reviews,repos,service",
    "langs": f"/api/top-langs?{USER}",
    "langs-pie": f"/api/top-langs?{USER}&layout=pie",
    "repos": f"/api/top-repos?{USER}&count=2",
    "pin": f"/api/pin?{USER}&repo=terminal-kit",
    "error": "/api/stats?username=nobody-here",
    **{f"theme-{theme}": f"/api/stats?{USER}&theme={theme}" for theme in NAMES},
}


def ladder() -> list[Badge]:
    """One Stars badge at the score that reaches each officer grade."""
    _, steps = LADDERS["stars"]
    return [Badge("stars", "Stars", score, grade, 0.0) for grade, score in enumerate(steps)]


def run() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for stale in OUT.glob("*.svg"):
        stale.unlink()
    service.github = fakes.github()
    http = TestClient(service.app)
    images = {name: http.get(url).content for name, url in REQUESTS.items()}
    card = cards.badge_card("user-0001", ladder(), list(DECORATIONS), 4)
    images["ranks"] = render(card.rows, *palettes("dark"), card.title, card.description).svg.encode()
    for name, svg in images.items():
        (OUT / f"{name}.svg").write_bytes(svg)
        print(f"{name}.svg  {len(svg):>6} bytes")


if __name__ == "__main__":
    run()
