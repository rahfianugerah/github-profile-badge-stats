"""FR-PARAM, FR-CACHE, FR-TOKEN, FR-ERR, FR-DASH-04, FR-HEALTH-01, FR-ACCESS-01, NFR-SEC-02, NFR-SEC-03."""

import logging
import os

os.environ.setdefault("PAT_1", "test-token-1")

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main
from tests import fakes

ROUTES = [
    "/api/stats?username=user-0001",
    "/api/badges?username=user-0001",
    "/api/top-langs?username=user-0001",
    "/api/top-repos?username=user-0001",
    "/api/top-repos?username=user-0001&repos=dotfiles,web-hooks",
    "/api/pin?username=user-0001&repo=terminal-kit",
    "/api/card?username=user-0001",
    "/api/card?username=user-0001&theme=auto&sections=langs,stats&avatar=false",
    "/api/stats?username=user-0001&style=terminal",
    "/api/badges?username=user-0001&style=terminal&columns=4",
    "/api/badges?username=user-0001&hide=experience,service",
    "/api/top-langs?username=user-0001&layout=pie",
    "/api/pin?username=user-0001&repo=terminal-kit&style=terminal",
    "/api/card?username=user-0001&layout=pie&sections=badges,langs",
    "/api/card?username=user-0001&style=terminal",
]


def client(handle: fakes.Handler | None = None) -> TestClient:
    main.github = fakes.github(handle)
    return TestClient(main.app)


def error_code(response: httpx.Response) -> str | None:
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/svg+xml")
    return response.headers.get("x-card-error")


@pytest.mark.parametrize("url", ROUTES)
def test_every_route_serves_a_cacheable_svg(url: str) -> None:
    response = client().get(url)
    assert error_code(response) is None
    assert "s-maxage=" in response.headers["cache-control"]
    assert "stale-while-revalidate=86400" in response.headers["cache-control"]
    assert response.headers["etag"].startswith('"')
    assert response.headers["content-security-policy"].startswith("default-src 'none'; style-src 'sha256-")
    assert "unsafe-inline" not in response.headers["content-security-policy"]
    assert response.headers["x-content-type-options"] == "nosniff"


def test_stats_card_shows_the_fixture_numbers() -> None:
    text = client().get(ROUTES[0]).text
    for value in ("user-0001@github", "Test User", "O-6 Colonel", "342", "2,190", "412", "152", "133", "196", "95"):
        assert f">{value}<" in text, value


def test_matching_etag_returns_304() -> None:
    http = client()
    first = http.get(ROUTES[0])
    second = http.get(ROUTES[0], headers={"If-None-Match": first.headers["etag"]})
    assert second.status_code == 304 and second.content == b""


@pytest.mark.parametrize(
    ("url", "max_age"),
    [
        ("/api/stats?username=user-0001", 86400),
        ("/api/stats?username=user-0001&cache_seconds=1", 43200),
        ("/api/stats?username=user-0001&cache_seconds=999999", 172800),
        ("/api/top-langs?username=user-0001", 518400),
        ("/api/pin?username=user-0001&repo=dotfiles", 864000),
    ],
)
def test_cache_seconds_is_clamped_to_the_route(url: str, max_age: int) -> None:
    assert f"max-age={max_age}," in client().get(url).headers["cache-control"]


def test_cache_seconds_setting_of_zero_disables_caching(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(main.settings, "cache_seconds", 0)
    assert client().get(ROUTES[0]).headers["cache-control"] == "no-store"


def test_a_rate_limited_token_falls_through_to_the_next() -> None:
    seen: list[str] = []
    response = client(fakes.handler(limited=frozenset({"test-token-1"}), seen=seen)).get(ROUTES[0])
    assert error_code(response) is None
    assert seen[:2] == ["test-token-1", "test-token-2"]


def test_every_token_limited_returns_the_rate_limited_card() -> None:
    response = client(fakes.handler(limited=frozenset({"test-token-1", "test-token-2"}))).get(ROUTES[0])
    assert error_code(response) == "rate_limited"
    assert response.headers["cache-control"] == "public, max-age=600, s-maxage=600"


def test_every_token_rejected_names_the_tokens_not_the_rate_limit() -> None:
    seen: list[str] = []

    def reject(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers["authorization"])
        return httpx.Response(401, json={"message": "Bad credentials"})

    response = client(reject).get(ROUTES[0])
    assert error_code(response) == "upstream"
    assert "rejected every token" in response.text and len(seen) == 2


def test_tokens_already_cooling_down_return_rate_limited_without_a_request() -> None:
    seen: list[str] = []
    http = client(fakes.handler(limited=frozenset({"test-token-1", "test-token-2"}), seen=seen))
    http.get(ROUTES[0])
    seen.clear()
    assert error_code(http.get("/api/top-langs?username=user-0001")) == "rate_limited"
    assert seen == []


def test_a_missing_user_is_not_retried_with_the_next_token() -> None:
    seen: list[str] = []
    response = client(fakes.handler(seen=seen)).get("/api/stats?username=nobody-here")
    assert error_code(response) == "user_not_found"
    assert len(seen) == 1


def test_a_missing_repository_returns_repo_not_found() -> None:
    response = client().get("/api/pin?username=user-0001&repo=does-not-exist")
    assert error_code(response) == "repo_not_found"
    assert "does-not-exist" in response.text


@pytest.mark.parametrize(
    "url",
    [
        "/api/stats",
        "/api/stats?username=-bad-",
        "/api/stats?username=" + "a" * 40,
        "/api/stats?username=user-0001&theme=neon",
        "/api/stats?username=user-0001&colour=red",
        "/api/stats?username=user-0001&hide=everything",
        "/api/badges?username=user-0001&columns=9",
        "/api/top-langs?username=user-0001&langs_count=0",
        "/api/top-repos?username=user-0001&sort=random",
        "/api/top-repos?username=user-0001&repos=bad/name",
        "/api/pin?username=user-0001",
        "/api/card?username=user-0001&sections=wiki",
        "/api/stats?username=user-0001&style=fancy",
        "/api/badges?username=user-0001&design=badge",
        "/api/badges?username=user-0001&hide=medal",
        "/api/stats?username=user-0001&style=github",
        "/api/top-langs?username=user-0001&layout=donut",
    ],
)
def test_bad_parameters_return_invalid_param(url: str) -> None:
    response = client().get(url)
    assert error_code(response) == "invalid_param"
    assert response.headers["cache-control"] == "public, max-age=600, s-maxage=600"


def test_unknown_parameter_is_named_on_the_card() -> None:
    assert "colour" in client().get("/api/stats?username=user-0001&colour=red").text


def test_the_old_trophies_route_is_gone() -> None:
    assert client().get("/api/trophies?username=user-0001").status_code == 404


def test_badges_card_lists_ranks_then_decorations() -> None:
    text = client().get("/api/badges?username=user-0001").text
    assert "O-9 Lieutenant General" in text and "Distinguished Service" in text and "Service Ribbon" in text
    assert "Medal of Honor" not in text
    assert "img-src" not in client().get("/api/card?username=user-0001").headers["content-security-policy"]


def test_error_card_keeps_a_valid_theme() -> None:
    dark = client().get("/api/stats?username=nobody-here").text
    light = client().get("/api/stats?username=nobody-here&theme=light").text
    assert "#161b22" in dark and "#ffffff" in light


def test_dashboard_renders_without_the_portrait_when_the_avatar_fails() -> None:
    with_avatar = client().get(ROUTES[6])
    without = client(fakes.handler(avatar_status=500)).get(ROUTES[6])
    assert error_code(with_avatar) is None and error_code(without) is None
    assert "@" in with_avatar.text and len(without.text) < len(with_avatar.text)


def test_upstream_failure_returns_an_error_card_not_a_data_card() -> None:
    response = client(lambda request: httpx.Response(502)).get(ROUTES[0])
    assert error_code(response) == "upstream"
    assert "Stars" not in response.text


def test_network_failure_returns_upstream() -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out", request=request)

    assert error_code(client(fail).get(ROUTES[0])) == "upstream"


def test_an_unexpected_answer_returns_the_internal_card() -> None:
    response = client(lambda request: httpx.Response(200, json={"data": {"user": {"login": "user-0001"}}})).get(ROUTES[0])
    assert error_code(response) == "internal"


def test_allowed_usernames_forbid_everyone_else(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(main.settings, "allowed_usernames", "someone-else")
    assert error_code(client().get(ROUTES[0])) == "forbidden"
    monkeypatch.setattr(main.settings, "allowed_usernames", "User-0001")
    assert error_code(client().get(ROUTES[0])) is None


def test_health_answers_without_calling_github() -> None:
    seen: list[str] = []
    response = client(fakes.handler(seen=seen)).get("/health")
    assert response.json() == {"status": "ok"}
    assert response.headers["cache-control"] == "no-store"
    assert seen == []


def test_no_token_appears_in_a_response_or_a_log(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    bodies = [client(fakes.handler(limited=frozenset({"test-token-1"}))).get(url).text for url in ROUTES]
    bodies.append(client(fakes.handler(limited=frozenset({"test-token-1", "test-token-2"}))).get(ROUTES[0]).text)
    for text in [*bodies, caplog.text]:
        assert "test-token" not in text
    assert "PAT_1 rate limited" in caplog.text
