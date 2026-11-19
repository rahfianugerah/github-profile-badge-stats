"""Rank, trophy tiers, language shares, and repository order, computed from parsed GitHub data."""

import math
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass(frozen=True)
class Repo:
    name: str
    description: str
    is_fork: bool
    is_archived: bool
    stars: int
    forks: int
    pushed_at: str
    language: str | None
    language_color: str | None
    languages: tuple[tuple[str, str | None, int], ...] = ()  # name, colour, bytes


@dataclass(frozen=True)
class Profile:
    login: str
    name: str
    created_at: datetime
    avatar_url: str
    followers: int
    organizations: int
    pull_requests: int
    issues: int
    contributed_to: int
    reviews: int
    repositories: int
    commits_total: int
    commits_this_year: int
    year: int
    repos: tuple[Repo, ...]


@dataclass(frozen=True)
class Trophy:
    category: str
    tier: str
    score: float
    progress: float


@dataclass(frozen=True)
class Share:
    name: str
    color: str | None
    percent: float


LEVELS = ("S", "A+", "A", "A-", "B+", "B", "B-", "C+", "C")
PERCENTILES = (1, 12.5, 25, 37.5, 50, 62.5, 75, 87.5, 100)
TIERS = ("SSS", "SS", "S", "AAA", "AA", "A", "B", "C")
THRESHOLDS: dict[str, tuple[float, ...]] = {
    "Stars": (2000, 700, 200, 100, 50, 30, 10, 1),
    "Commits": (4000, 2000, 1000, 500, 200, 100, 10, 1),
    "Followers": (1000, 400, 200, 100, 50, 20, 10, 1),
    "Issues": (1000, 500, 200, 100, 50, 20, 10, 1),
    "PullRequest": (1000, 500, 200, 100, 50, 20, 10, 1),
    "Repositories": (50, 45, 40, 35, 30, 20, 10, 1),
    "Reviews": (70, 57, 45, 30, 20, 8, 3, 1),
    "Experience": (20, 15, 10, 7.5, 5, 3, 1.5, 0.5),
}
SECRETS = ("MultiLanguage", "AllSuperRank", "AncientUser", "OGUser", "LongTimeUser", "Organizations", "Joined2020")


def exponential_cdf(x: float) -> float:
    return 1 - math.pow(2, -x)


def log_normal_cdf(x: float) -> float:
    return x / (1 + x)


def rank(
    commits: int, prs: int, issues: int, reviews: int, stars: int, followers: int, commits_median: float = 1000
) -> tuple[str, float]:
    """Level and percentile, lower is better, ported from github-readme-stats."""
    score = (
        2 * exponential_cdf(commits / commits_median)
        + 3 * exponential_cdf(prs / 50)
        + 1 * exponential_cdf(issues / 25)
        + 1 * exponential_cdf(reviews / 2)
        + 4 * log_normal_cdf(stars / 50)
        + 1 * log_normal_cdf(followers / 10)
    ) / 12
    percentile = (1 - score) * 100
    return LEVELS[next(i for i, p in enumerate(PERCENTILES) if percentile <= p)], percentile


def stars(profile: Profile) -> int:
    return sum(repo.stars for repo in profile.repos)


def rank_for(profile: Profile) -> tuple[str, float]:
    p = profile
    return rank(p.commits_total, p.pull_requests, p.issues, p.reviews, stars(p), p.followers)


def tier(score: float, thresholds: tuple[float, ...]) -> tuple[str, float]:
    """The highest tier the score reaches, and its progress towards the next one."""
    for i, needed in enumerate(thresholds):
        if score >= needed:
            if i == 0:
                return TIERS[0], 1.0
            return TIERS[i], (score - needed) / (thresholds[i - 1] - needed)
    return "?", max(score, 0) / thresholds[-1]


def years_since(when: datetime, now: datetime) -> float:
    return (now - when).total_seconds() / (365.25 * 86400)


def trophies(profile: Profile, now: datetime | None = None) -> list[Trophy]:
    """The eight categories by tier, highest first, then every secret trophy earned."""
    p = profile
    years = years_since(p.created_at, now or datetime.now(UTC))
    scores: dict[str, float] = {
        "Stars": stars(p), "Commits": p.commits_total, "Followers": p.followers, "Issues": p.issues,
        "PullRequest": p.pull_requests, "Repositories": p.repositories, "Reviews": p.reviews, "Experience": years,
    }
    ranked: list[Trophy] = []
    for name, thresholds in THRESHOLDS.items():
        level, progress = tier(scores[name], thresholds)
        ranked.append(Trophy(name, level, scores[name], progress))
    ranked.sort(key=lambda t: (*TIERS, "?").index(t.tier))

    joined = p.created_at.year
    languages = {name for repo in p.repos if not repo.is_fork for name, _, _ in repo.languages}
    all_super = all(t.tier in ("SSS", "SS", "S") for t in ranked if t.category != "Experience")
    earned: dict[str, tuple[bool, float]] = {
        "MultiLanguage": (len(languages) >= 10, len(languages)),
        "AllSuperRank": (all_super, 7),
        "AncientUser": (joined <= 2010, joined),
        "OGUser": (joined <= 2008, joined),
        "LongTimeUser": (years >= 10, years),
        "Organizations": (p.organizations >= 3, p.organizations),
        "Joined2020": (joined == 2020, joined),
    }
    return ranked + [Trophy(name, "SECRET", earned[name][1], 1.0) for name in SECRETS if earned[name][0]]


def languages(profile: Profile, hide: frozenset[str] = frozenset(), exclude_repo: frozenset[str] = frozenset()) -> list[Share]:
    """Each language's share of all bytes in the non-fork repositories read, largest first."""
    sizes: Counter[str] = Counter()
    colors: dict[str, str | None] = {}
    for repo in profile.repos:
        if repo.is_fork or repo.name.lower() in exclude_repo:
            continue
        for name, color, size in repo.languages:
            if name.lower() not in hide:
                sizes[name] += size
                colors.setdefault(name, color)
    total = sum(sizes.values())
    return [Share(name, colors[name], 100 * size / total) for name, size in sizes.most_common()] if total else []


def top_repos(profile: Profile, count: int, sort: str = "stars") -> list[Repo]:
    """Non-fork repositories by stars then forks, or by latest push, with the name breaking ties."""
    own = sorted((repo for repo in profile.repos if not repo.is_fork), key=lambda repo: repo.name.lower())
    if sort == "pushed":
        own.sort(key=lambda repo: repo.pushed_at, reverse=True)
    else:
        own.sort(key=lambda repo: (repo.stars, repo.forks), reverse=True)
    return own[:count]


def fmt(number: float) -> str:
    """2,116 below ten thousand, then 12.3k, then 1.2M."""
    if number < 10_000:
        return f"{number:,.0f}"
    if number < 999_950:
        return f"{number / 1000:.1f}k"
    return f"{number / 1_000_000:.1f}M"
