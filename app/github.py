"""GitHub GraphQL client: a token pool that rotates on limits, a short per-instance cache, and the avatar fetch."""

import asyncio
import logging
import time
from collections.abc import Callable, Coroutine, Sequence
from datetime import UTC, datetime
from typing import Any, cast
from urllib.parse import urlsplit

import httpx

from app.scoring import Profile, Repo

log = logging.getLogger("github_profile_stats")

API = "https://api.github.com"
AVATAR_HOST = "avatars.githubusercontent.com"
AVATAR_MAX_BYTES = 1_000_000
CACHE_SECONDS = 600
CACHE_ENTRIES = 256
DEFAULT_COOLDOWN = 60
TIMEOUT = httpx.Timeout(4.0, connect=3.0)

REPO_FIELDS = "name description isFork isArchived isPrivate stargazerCount forkCount pushedAt primaryLanguage { name color }"
PROFILE_QUERY = f"""query Profile($login: String!) {{
  user(login: $login) {{
    login
    name
    createdAt
    avatarUrl(size: 64)
    followers {{ totalCount }}
    organizations(first: 1) {{ totalCount }}
    pullRequests(first: 1) {{ totalCount }}
    openIssues: issues(states: OPEN) {{ totalCount }}
    closedIssues: issues(states: CLOSED) {{ totalCount }}
    repositoriesContributedTo(first: 1, contributionTypes: [COMMIT, ISSUE, PULL_REQUEST, REPOSITORY]) {{ totalCount }}
    contributionsCollection {{ totalPullRequestReviewContributions contributionYears }}
    repositories(first: 100, privacy: PUBLIC, ownerAffiliations: OWNER, orderBy: {{field: STARGAZERS, direction: DESC}}) {{
      totalCount
      nodes {{
        {REPO_FIELDS}
        languages(first: 10, orderBy: {{field: SIZE, direction: DESC}}) {{ edges {{ size node {{ name color }} }} }}
      }}
    }}
  }}
}}"""


class CardError(Exception):
    """A failure shown to the reader as an error card; the code goes in the X-Card-Error header."""

    def __init__(self, code: str, message: str, hint: str) -> None:
        super().__init__(message)
        self.code, self.message, self.hint = code, message, hint


def upstream() -> CardError:
    return CardError("upstream", "GitHub did not answer", "try again later")


def parse_repo(node: dict[str, Any]) -> Repo:
    language = node.get("primaryLanguage") or {}
    edges = (node.get("languages") or {}).get("edges") or []
    return Repo(
        name=node["name"],
        description=node.get("description") or "",
        is_fork=node["isFork"],
        is_archived=node["isArchived"],
        stars=node["stargazerCount"],
        forks=node["forkCount"],
        pushed_at=node.get("pushedAt") or "",
        language=language.get("name"),
        language_color=language.get("color"),
        languages=tuple((edge["node"]["name"], edge["node"].get("color"), edge["size"]) for edge in edges),
    )


def parse_profile(user: dict[str, Any], commits: dict[int, int], year: int) -> Profile:
    """A Profile from the profile query's user object and the commit count per year."""
    return Profile(
        login=user["login"],
        name=user.get("name") or "",
        created_at=datetime.fromisoformat(user["createdAt"]),
        avatar_url=user.get("avatarUrl") or "",
        followers=user["followers"]["totalCount"],
        organizations=user["organizations"]["totalCount"],
        pull_requests=user["pullRequests"]["totalCount"],
        issues=user["openIssues"]["totalCount"] + user["closedIssues"]["totalCount"],
        contributed_to=user["repositoriesContributedTo"]["totalCount"],
        reviews=user["contributionsCollection"]["totalPullRequestReviewContributions"],
        repositories=user["repositories"]["totalCount"],
        commits_total=sum(commits.values()),
        commits_this_year=commits.get(year, 0),
        year=year,
        repos=tuple(parse_repo(node) for node in user["repositories"]["nodes"]),
    )


def commits_query(years: Sequence[int], now: datetime) -> tuple[str, dict[str, Any]]:
    """One aliased contributionsCollection per year, since GitHub reports at most one year per window."""
    params = ", ".join(f"$from{i}: DateTime!, $to{i}: DateTime!" for i in range(len(years)))
    fields = " ".join(
        f"y{i}: contributionsCollection(from: $from{i}, to: $to{i}) {{ totalCommitContributions restrictedContributionsCount }}"
        for i in range(len(years))
    )
    variables: dict[str, Any] = {}
    for i, year in enumerate(years):
        variables[f"from{i}"] = f"{year}-01-01T00:00:00Z"
        variables[f"to{i}"] = min(f"{year}-12-31T23:59:59Z", now.strftime("%Y-%m-%dT%H:%M:%SZ"))
    return f"query Commits($login: String!, {params}) {{ user(login: $login) {{ {fields} }} }}", variables


class GitHub:
    def __init__(self, tokens: Sequence[tuple[str, str]], transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.tokens = list(tokens)  # (setting name, token), only the name is ever logged
        self.transport = transport
        self.turn = 0
        self.cooling: dict[str, float] = {}
        self.cache: dict[tuple[str, ...], tuple[float, asyncio.Task[Any]]] = {}
        self.client: httpx.AsyncClient | None = None
        self.client_loop: asyncio.AbstractEventLoop | None = None

    def http(self) -> httpx.AsyncClient:
        # One client per event loop: a client cannot cross loops, and a host may run a loop per request
        loop = asyncio.get_running_loop()
        if self.client is None or self.client_loop is not loop:
            self.client = httpx.AsyncClient(
                base_url=API, timeout=TIMEOUT, headers={"User-Agent": "github-profile-stats"}, transport=self.transport
            )
            self.client_loop = loop
        return self.client

    def order(self) -> list[tuple[str, str]]:
        """Every token not cooling down, starting from the next one in turn."""
        start, self.turn = self.turn, (self.turn + 1) % len(self.tokens)
        now = time.time()
        rotated = self.tokens[start:] + self.tokens[:start]
        return [(name, token) for name, token in rotated if self.cooling.get(name, 0) <= now]

    def cool(self, name: str, response: httpx.Response) -> None:
        retry_after, reset = response.headers.get("retry-after", ""), response.headers.get("x-ratelimit-reset", "")
        if retry_after.isdigit():
            until = time.time() + int(retry_after)
        elif reset.isdigit():
            until = float(reset)
        else:
            until = time.time() + DEFAULT_COOLDOWN
        self.cooling[name] = until
        log.warning("%s rate limited for %d s", name, max(0, until - time.time()))

    def spent(self, name: str, response: httpx.Response) -> str | None:
        """Why this token cannot serve the request, "limited" or "rejected", or None when it can."""
        if response.status_code == 401:
            log.warning("%s rejected: bad credentials", name)
            return "rejected"
        if response.status_code in (403, 429):
            text = response.text.lower()
            if response.headers.get("x-ratelimit-remaining") == "0" or "rate limit" in text:
                self.cool(name, response)
                return "limited"
            if "suspended" in text:
                log.warning("%s rejected: account suspended", name)
                return "rejected"
        return None

    async def graphql(self, query: str, variables: dict[str, Any]) -> dict[str, Any]:
        reasons: list[str] = []
        for name, token in self.order():
            try:
                response = await self.http().post(
                    "/graphql", json={"query": query, "variables": variables}, headers={"Authorization": f"bearer {token}"}
                )
            except httpx.HTTPError as error:
                log.warning("GitHub request failed: %s", type(error).__name__)
                raise upstream() from error
            reason = self.spent(name, response)
            if reason:
                reasons.append(reason)
                continue
            if response.status_code != 200:
                log.warning("GitHub answered HTTP %d", response.status_code)
                raise upstream()
            try:
                body = cast(dict[str, Any], response.json())
            except ValueError as error:
                raise upstream() from error
            if any(e.get("type") == "RATE_LIMITED" for e in body.get("errors") or []):
                self.cool(name, response)
                reasons.append("limited")
                continue
            return body
        if reasons and all(reason == "rejected" for reason in reasons):
            raise CardError("upstream", "GitHub rejected every token of this instance", "the instance owner must replace PAT_1")
        raise CardError("rate_limited", "GitHub rate limit reached", "try again later, or deploy your own instance")

    async def cached[T](self, key: tuple[str, ...], fetch: Callable[[], Coroutine[Any, Any, T]]) -> T:
        """One fetch per key every CACHE_SECONDS; concurrent callers on one loop share the fetch in flight."""
        # Known ceiling: per instance only; a shared store is the upgrade once the token pool runs dry
        now = time.monotonic()
        entry = self.cache.get(key)
        if entry and now - entry[0] < CACHE_SECONDS:
            shared = entry[1]
            if shared.done():
                return cast(T, shared.result())
            if shared.get_loop() is asyncio.get_running_loop():
                return cast(T, await shared)
        task = asyncio.ensure_future(fetch())
        self.cache.pop(key, None)
        self.cache[key] = (now, task)
        while len(self.cache) > CACHE_ENTRIES:
            del self.cache[next(iter(self.cache))]
        try:
            return await task
        except BaseException:
            if key in self.cache and self.cache[key][1] is task:
                del self.cache[key]
            raise

    async def profile(self, login: str) -> Profile:
        return await self.cached(("profile", login.lower()), lambda: self.fetch_profile(login))

    async def fetch_profile(self, login: str) -> Profile:
        body = await self.graphql(PROFILE_QUERY, {"login": login})
        user = (body.get("data") or {}).get("user")
        if user is None:
            if any(e.get("type") == "NOT_FOUND" for e in body.get("errors") or []):
                raise CardError("user_not_found", f'user "{login}" was not found', "check the spelling of the username")
            raise upstream()
        now = datetime.now(UTC)
        years = user["contributionsCollection"]["contributionYears"]
        commits: dict[int, int] = {}
        if years:
            query, variables = commits_query(years, now)
            data = (await self.graphql(query, {"login": user["login"], **variables})).get("data") or {}
            if not data.get("user"):
                raise upstream()
            for i, year in enumerate(years):
                window = data["user"][f"y{i}"]
                commits[year] = window["totalCommitContributions"] + window["restrictedContributionsCount"]
        return parse_profile(user, commits, now.year)

    async def repos(self, login: str, names: Sequence[str]) -> list[Repo]:
        return await self.cached(("repos", login.lower(), *names), lambda: self.fetch_repos(login, names))

    async def fetch_repos(self, login: str, names: Sequence[str]) -> list[Repo]:
        params = ", ".join(f"$r{i}: String!" for i in range(len(names)))
        fields = " ".join(f"r{i}: repository(owner: $login, name: $r{i}) {{ {REPO_FIELDS} }}" for i in range(len(names)))
        variables = {"login": login, **{f"r{i}": name for i, name in enumerate(names)}}
        data = (await self.graphql(f"query Repos($login: String!, {params}) {{ {fields} }}", variables)).get("data") or {}
        found: list[Repo] = []
        for i, name in enumerate(names):
            node = data.get(f"r{i}")
            if node is None or node.get("isPrivate"):
                raise CardError("repo_not_found", f'repository "{name}" was not found', f"use a public repository owned by {login}")
            found.append(parse_repo(node))
        return found

    async def avatar(self, url: str) -> bytes | None:
        """The avatar image, or None when it is not on GitHub's avatar host, too large, or unavailable."""
        if urlsplit(url).hostname != AVATAR_HOST:
            return None
        try:
            async with self.http().stream("GET", url, timeout=3.0) as response:
                if response.status_code != 200:
                    return None
                data = bytearray()
                async for chunk in response.aiter_bytes():
                    data += chunk
                    if len(data) > AVATAR_MAX_BYTES:
                        return None
                return bytes(data)
        except httpx.HTTPError:
            return None
