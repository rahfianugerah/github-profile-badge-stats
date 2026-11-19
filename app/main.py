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
from app.svg import render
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
    "trophies": (DAY, DAY // 2, 2 * DAY),
    "langs": (6 * DAY, 2 * DAY, 10 * DAY),
    "repos": (2 * DAY, DAY, 10 * DAY),
    "pin": (10 * DAY, DAY, 10 * DAY),
    "card": (DAY, DAY // 2, 2 * DAY),
}
ERROR_TTL = 600
LOGIN = r"^[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*$"
REPO_NAME = r"^[A-Za-z0-9._-]{1,100}$"
TROPHY_NAMES = tuple(name.lower() for name in (*scoring.THRESHOLDS, *scoring.SECRETS))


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
    cache_seconds: Annotated[int | None, Field(ge=0)] = None


class StatsQuery(CardQuery):
    hide: StatHide = ()


class TrophiesQuery(CardQuery):
    columns: Columns = 4
    hide: Annotated[Names, only(*TROPHY_NAMES)] = ()


class LangsQuery(CardQuery):
    langs_count: LangsCount = 8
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
    hide: StatHide = ()
    columns: Columns = 4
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


def svg_response(request: Request, card: cards.Card, theme: str, ttl: int, error: str | None = None) -> Response:
    base, light = palettes(theme)
    out = render(card.rows, base, light, card.title, card.description)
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


def error_response(request: Request, error: CardError) -> Response:
    theme = request.query_params.get("theme", "dark")
    card = cards.error(error.message, error.hint)
    return svg_response(request, card, theme if theme in NAMES else "dark", ERROR_TTL, error.code)


async def serve(request: Request, query: CardQuery, kind: str, build: Callable[[], Awaitable[cards.Card]]) -> Response:
    default, low, high = TTL[kind]
    ttl = default if query.cache_seconds is None else min(max(query.cache_seconds, low), high)
    try:
        if settings.allowed and query.username.lower() not in settings.allowed:
            raise CardError("forbidden", "this instance serves selected users only", "deploy your own instance")
        return svg_response(request, await build(), query.theme, ttl)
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
    async def build() -> cards.Card:
        return cards.stats(await github.profile(q.username), frozenset(q.hide))

    return await serve(request, q, "stats", build)


@app.get("/api/trophies")
async def trophies_route(request: Request, q: Annotated[TrophiesQuery, Query()]) -> Response:
    async def build() -> cards.Card:
        profile = await github.profile(q.username)
        items = [t for t in scoring.trophies(profile) if t.category.lower() not in q.hide]
        return cards.trophy_card(profile.login, items, q.columns)

    return await serve(request, q, "trophies", build)


@app.get("/api/top-langs")
async def languages_route(request: Request, q: Annotated[LangsQuery, Query()]) -> Response:
    async def build() -> cards.Card:
        profile = await github.profile(q.username)
        shares = scoring.languages(profile, frozenset(q.hide), frozenset(q.exclude_repo))
        return cards.language_card(profile.login, shares, q.langs_count)

    return await serve(request, q, "langs", build)


@app.get("/api/top-repos")
async def repos_route(request: Request, q: Annotated[ReposQuery, Query()]) -> Response:
    async def build() -> cards.Card:
        if q.repos:
            return cards.repo_card(q.username, await github.repos(q.username, q.repos))
        profile = await github.profile(q.username)
        return cards.repo_card(profile.login, scoring.top_repos(profile, q.count, q.sort))

    return await serve(request, q, "repos", build)


@app.get("/api/pin")
async def pin_route(request: Request, q: Annotated[PinQuery, Query()]) -> Response:
    async def build() -> cards.Card:
        return cards.pin_card((await github.repos(q.username, [q.repo]))[0])

    return await serve(request, q, "pin", build)


@app.get("/api/card")
async def dashboard_route(request: Request, q: Annotated[DashboardQuery, Query()]) -> Response:
    async def build() -> cards.Card:
        profile = await github.profile(q.username)
        avatar = await github.avatar(profile.avatar_url) if q.avatar and "stats" in q.sections else None
        options = cards.DashboardOptions(q.sections, frozenset(q.hide), q.columns, q.langs_count, q.count)
        return cards.dashboard(profile, options, avatar, palettes(q.theme)[0])

    return await serve(request, q, "card", build)
