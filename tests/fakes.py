"""A fake GitHub for the tests and the example renders, served through httpx.MockTransport."""

import io
import json
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx

from app.github import AVATAR_HOST, GitHub, parse_profile
from app.scoring import Profile

DATA = Path(__file__).parent / "data"
LOGIN = "user-0001"
TOKENS = [("PAT_1", "test-token-1"), ("PAT_2", "test-token-2")]

Handler = Callable[[httpx.Request], httpx.Response]


def load(name: str) -> Any:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def commits() -> dict[int, int]:
    return {int(year): sum(pair) for year, pair in load("commits.json").items()}


def profile() -> Profile:
    """The fixture user as the app sees it, with 2026 as the current year."""
    return parse_profile(load("profile.json")["data"]["user"], commits(), 2026)


def avatar_png() -> bytes:
    """A 64 by 64 test avatar: a bright disc with a darker ring on a transparent background."""
    from PIL import Image, ImageDraw

    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((4, 4, 60, 60), fill=(90, 90, 90, 255))
    draw.ellipse((14, 10, 50, 46), fill=(235, 235, 235, 255))
    draw.ellipse((22, 20, 30, 28), fill=(20, 20, 20, 255))
    draw.ellipse((34, 20, 42, 28), fill=(20, 20, 20, 255))
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


def not_found(path: str) -> dict[str, Any]:
    return {"type": "NOT_FOUND", "path": [path], "message": f"Could not resolve {path}"}


def answer(query: str, variables: dict[str, Any]) -> dict[str, Any]:
    if query.startswith("query Profile"):
        if variables["login"].lower() != LOGIN:
            return {"data": {"user": None}, "errors": [not_found("user")]}
        body: dict[str, Any] = load("profile.json")
        return body
    if query.startswith("query Commits"):
        per_year = load("commits.json")
        windows = {}
        for key, value in variables.items():
            if key.startswith("from"):
                made, private = per_year[value[:4]]
                windows[f"y{key[4:]}"] = {"totalCommitContributions": made, "restrictedContributionsCount": private}
        return {"data": {"user": windows}}
    if query.startswith("query Repos"):
        nodes = {node["name"].lower(): node for node in load("profile.json")["data"]["user"]["repositories"]["nodes"]}
        data, errors = {}, []
        for key, value in variables.items():
            if key.startswith("r") and key[1:].isdigit():
                found = nodes.get(value.lower()) if variables["login"].lower() == LOGIN else None
                data[key] = found
                if found is None:
                    errors.append(not_found(key))
        return {"data": data, "errors": errors} if errors else {"data": data}
    raise AssertionError(f"unexpected query: {query[:40]}")


def handler(limited: frozenset[str] = frozenset(), seen: list[str] | None = None, avatar_status: int = 200) -> Handler:
    """Serves the fixtures; a token in limited is answered with GitHub's RATE_LIMITED error."""

    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.host == AVATAR_HOST:
            return httpx.Response(avatar_status, content=avatar_png() if avatar_status == 200 else b"")
        token = request.headers["authorization"].removeprefix("bearer ")
        if seen is not None:
            seen.append(token)
        if token in limited:
            reset = str(int(time.time()) + 3600)
            body = {"errors": [{"type": "RATE_LIMITED", "message": "API rate limit exceeded"}]}
            return httpx.Response(200, json=body, headers={"x-ratelimit-reset": reset})
        payload = json.loads(request.content)
        return httpx.Response(200, json=answer(payload["query"], payload["variables"]))

    return handle


def github(handle: Handler | None = None) -> GitHub:
    return GitHub(TOKENS, transport=httpx.MockTransport(handle or handler()))


NOW = datetime.fromisoformat("2026-11-19T00:00:00+00:00")
