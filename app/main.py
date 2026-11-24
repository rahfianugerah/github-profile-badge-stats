"""HTTP layer: query validation, the card routes, error cards, and the cache, ETag, and security headers."""

import hashlib
import logging
import re
from collections.abc import Awaitable, Callable
from typing import Annotated, Literal

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field

from app import cards, scoring
from app.github import CardError, GitHub
from app.settings import get_settings
from app.svg import Rendered, render
from app.themes import NAMES, palettes

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("github_profile_stats")

settings = get_settings()
if not settings.tokens:
    raise RuntimeError("No GitHub token configured: set PAT_1")
github = GitHub(settings.tokens)

app = FastAPI(title="GitHub Profile Stats", docs_url=None, redoc_url=None, openapi_url=None)

DAY = 86400
TTL = {  # default, minimum, maximum
    "stats": (DAY, DAY // 2, 2 * DAY),
    "badges": (DAY, DAY // 2, 2 * DAY),
    "langs": (6 * DAY, 2 * DAY, 10 * DAY),
    "repos": (2 * DAY, DAY, 10 * DAY),
    "pin": (10 * DAY, DAY, 10 * DAY),
    "card": (DAY, DAY // 2, 2 * DAY),
}
ERROR_TTL = 600
LOGIN = r"^[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*$"
REPO_NAME = r"^[A-Za-z0-9._-]{1,100}$"
BADGE_KEYS = (*scoring.LADDERS, *scoring.DECORATIONS)


def split(value: object) -> tuple[str, ...]:
    items = value if isinstance(value, (list, tuple)) else [value]
    return tuple(dict.fromkeys(part.strip().lower() for item in items for part in str(item).split(",") if part.strip()))


def only(*allowed: str) -> AfterValidator:
    def check(values: tuple[str, ...]) -> tuple[str, ...]:
        if any(value not in allowed for value in values):
            raise ValueError(f"use any of {', '.join(allowed)}")
        return values

    return AfterValidator(check)


def repo_names(values: tuple[str, ...]) -> tuple[str, ...]:
    if any(not re.fullmatch(REPO_NAME, value) for value in values):
        raise ValueError("use repository names made of letters, digits, '.', '_' and '-'")
    return values


Names = Annotated[tuple[str, ...], BeforeValidator(split)]
Count = Annotated[int, Field(ge=1, le=10)]
Columns = Annotated[int, Field(ge=1, le=8)]
LangsCount = Annotated[int, Field(ge=1, le=20)]
StatHide = Annotated[Names, only(*cards.STAT_KEYS)]


class CardQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: Annotated[str, Field(min_length=1, max_length=39, pattern=LOGIN)]
    theme: Literal["dark", "light", "auto", "dracula", "gruvbox", "matrix"] = "dark"
    style: Literal["ascii", "terminal"] = "ascii"
    cache_seconds: Annotated[int | None, Field(ge=0)] = None


Layout = Literal["bars", "pie"]


class StatsQuery(CardQuery):
    hide: StatHide = ()


class BadgesQuery(CardQuery):
    columns: Columns = 3
    hide: Annotated[Names, only(*BADGE_KEYS)] = ()


class LangsQuery(CardQuery):
    langs_count: LangsCount = 8
    layout: Layout = "bars"
    hide: Names = ()
    exclude_repo: Annotated[Names, AfterValidator(repo_names)] = ()


class ReposQuery(CardQuery):
    count: Count = 4
    sort: Literal["stars", "pushed"] = "stars"
    repos: Annotated[Names, AfterValidator(repo_names), Field(max_length=10)] = ()


class PinQuery(CardQuery):
    repo: Annotated[str, Field(pattern=REPO_NAME)]


class DashboardQuery(CardQuery):
    sections: Annotated[Names, only(*cards.SECTIONS), Field(min_length=1)] = cards.SECTIONS
    avatar: bool = True
    layout: Layout = "bars"
    hide: StatHide = ()
    columns: Columns = 3
    langs_count: LangsCount = 8
    count: Count = 4


def cache_control(ttl: int, error: bool = False) -> str:
    if settings.cache_seconds == 0:
        return "no-store"
    if error:
        return f"public, max-age={ERROR_TTL}, s-maxage={ERROR_TTL}"
    if settings.cache_seconds is not None:
        ttl = settings.cache_seconds
    return f"public, max-age={ttl}, s-maxage={ttl}, stale-while-revalidate={DAY}"


def svg_response(request: Request, out: Rendered, ttl: int, error: str | None = None) -> Response:
    body = out.svg.encode()
    etag = f'"{hashlib.sha256(body).hexdigest()[:16]}"'
    headers = {
        "Cache-Control": cache_control(ttl, error is not None),
        "ETag": etag,
        "Content-Security-Policy": f"default-src 'none'; style-src 'sha256-{out.style_hash}'; font-src data:",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
    }
    if error:
        headers["X-Card-Error"] = error
    if etag in (tag.strip().removeprefix("W/") for tag in request.headers.get("if-none-match", "").split(",")):
        return Response(status_code=304, headers=headers)
    return Response(body, media_type="image/svg+xml; charset=utf-8", headers=headers)


def picture(card: cards.Card, query: CardQuery, command: str) -> Rendered:
    """An ASCII card as an SVG, inside a terminal window when the style asks for one."""
    if query.style == "terminal":
        card = cards.terminal(card, query.username, f"github-stats {command}")
    return render(card.rows, *palettes(query.theme), card.title, card.description, card.window)


def error_response(request: Request, error: CardError) -> Response:
    theme = request.query_params.get("theme", "dark")
    card = cards.error(error.message, error.hint)
    out = render(card.rows, *palettes(theme if theme in NAMES else "dark"), card.title, card.description)
    return svg_response(request, out, ERROR_TTL, error.code)


async def serve(request: Request, query: CardQuery, kind: str, build: Callable[[], Awaitable[Rendered]]) -> Response:
    default, low, high = TTL[kind]
    ttl = default if query.cache_seconds is None else min(max(query.cache_seconds, low), high)
    try:
        if settings.allowed and query.username.lower() not in settings.allowed:
            raise CardError("forbidden", "this instance serves selected users only", "deploy your own instance")
        return svg_response(request, await build(), ttl)
    except CardError as error:
        log.info("%s card failed: %s", kind, error.code)
        return error_response(request, error)
    except Exception:
        log.exception("%s card failed", kind)
        return error_response(request, CardError("internal", "something went wrong", "open an issue if this persists"))


@app.exception_handler(RequestValidationError)
async def invalid_query(request: Request, exc: RequestValidationError) -> Response:
    first = exc.errors()[0]
    name = next((str(part) for part in first.get("loc", ())[1:] if isinstance(part, str)), "query")
    if first["type"] == "extra_forbidden":
        message, hint = f'unknown parameter "{name}"', "remove it, or check its spelling"
    elif first["type"] == "missing":
        message, hint = f'missing parameter "{name}"', f"add {name} to the URL"
    else:
        reason = str(first["msg"]).removeprefix("Value error, ")
        message, hint = f'invalid value for "{name}"', reason[:1].lower() + reason[1:]
    return error_response(request, CardError("invalid_param", message, hint))


@app.get("/health")
async def health() -> JSONResponse:
    return JSONResponse({"status": "ok"}, headers={"Cache-Control": "no-store"})


@app.get("/api/stats")
async def stats_route(request: Request, q: Annotated[StatsQuery, Query()]) -> Response:
    async def build() -> Rendered:
        return picture(cards.stats(await github.profile(q.username), frozenset(q.hide)), q, "stats")

    return await serve(request, q, "stats", build)


@app.get("/api/badges")
async def badges_route(request: Request, q: Annotated[BadgesQuery, Query()]) -> Response:
    async def build() -> Rendered:
        earned = scoring.badges(await github.profile(q.username))
        shown = [b for b in earned if b.key not in q.hide]
        awards = [key for key in scoring.decorations(earned) if key not in q.hide]
        return picture(cards.badge_card(q.username, shown, awards, q.columns), q, "badges")

    return await serve(request, q, "badges", build)


@app.get("/api/top-langs")
async def languages_route(request: Request, q: Annotated[LangsQuery, Query()]) -> Response:
    async def build() -> Rendered:
        profile = await github.profile(q.username)
        shares = scoring.languages(profile, frozenset(q.hide), frozenset(q.exclude_repo))
        return picture(cards.language_card(profile.login, shares, q.langs_count, q.layout), q, "langs")

    return await serve(request, q, "langs", build)


@app.get("/api/top-repos")
async def repos_route(request: Request, q: Annotated[ReposQuery, Query()]) -> Response:
    async def build() -> Rendered:
        if q.repos:
            return picture(cards.repo_card(q.username, await github.repos(q.username, q.repos)), q, "repos")
        profile = await github.profile(q.username)
        return picture(cards.repo_card(profile.login, scoring.top_repos(profile, q.count, q.sort)), q, "repos")

    return await serve(request, q, "repos", build)


@app.get("/api/pin")
async def pin_route(request: Request, q: Annotated[PinQuery, Query()]) -> Response:
    async def build() -> Rendered:
        repo = (await github.repos(q.username, [q.repo]))[0]
        return picture(cards.pin_card(repo), q, f"pin {repo.name}")

    return await serve(request, q, "pin", build)


@app.get("/api/card")
async def dashboard_route(request: Request, q: Annotated[DashboardQuery, Query()]) -> Response:
    async def build() -> Rendered:
        profile = await github.profile(q.username)
        avatar = await github.avatar(profile.avatar_url) if q.avatar and "stats" in q.sections else None
        options = cards.DashboardOptions(q.sections, frozenset(q.hide), q.columns, q.langs_count, q.count, q.layout)
        return picture(cards.dashboard(profile, options, avatar, palettes(q.theme)[0]), q, "card")

    return await serve(request, q, "card", build)
