"""Render every card from the test fixtures into docs/examples/, the images the README shows.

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

from app import main as service  # noqa: E402
from app.themes import NAMES  # noqa: E402
from tests import fakes  # noqa: E402

OUT = ROOT / "docs" / "examples"
CARDS = {
    "stats": "/api/stats?username=user-0001",
    "trophies": "/api/trophies?username=user-0001",
    "top-langs": "/api/top-langs?username=user-0001",
    "top-repos": "/api/top-repos?username=user-0001&count=2",
    "pin": "/api/pin?username=user-0001&repo=terminal-kit",
    "card": "/api/card?username=user-0001",
    "error": "/api/stats?username=nobody-here",
}


def run() -> None:
    service.github = fakes.github()
    http = TestClient(service.app)
    OUT.mkdir(parents=True, exist_ok=True)
    urls = {**CARDS, **{f"stats-{theme}": f"/api/stats?username=user-0001&theme={theme}" for theme in NAMES}}
    for name, url in urls.items():
        response = http.get(url)
        (OUT / f"{name}.svg").write_bytes(response.content)
        print(f"{name}.svg  {len(response.content):>6} bytes  {response.headers.get('x-card-error', 'ok')}")


if __name__ == "__main__":
    run()
