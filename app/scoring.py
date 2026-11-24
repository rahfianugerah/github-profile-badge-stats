"""Officer badges, language shares, and repository order, computed from parsed GitHub data."""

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
class Badge:
    key: str
    label: str
    score: float
    grade: int  # 0 for O-1 Second Lieutenant up to 10 for General of the Army
    progress: float  # towards the next grade


@dataclass(frozen=True)
class Share:
    name: str
    color: str | None
    percent: float


# The score each category needs for O-1 up to General of the Army, on a 1, 2.5, 5 scale of this project's own
LADDERS: dict[str, tuple[str, tuple[float, ...]]] = {
    "stars": ("Stars", (0, 1, 10, 25, 50, 100, 250, 500, 1000, 2500, 10000)),
    "commits": ("Commits", (0, 10, 50, 100, 250, 500, 1000, 2500, 5000, 10000, 25000)),
    "followers": ("Followers", (0, 1, 10, 25, 50, 100, 250, 500, 1000, 2500, 10000)),
    "issues": ("Issues", (0, 1, 10, 25, 50, 100, 250, 500, 1000, 2500, 5000)),
    "prs": ("Pull Requests", (0, 1, 10, 25, 50, 100, 250, 500, 1000, 2500, 5000)),
    "repos": ("Repositories", (0, 1, 5, 10, 20, 30, 40, 50, 75, 100, 200)),
    "reviews": ("Reviews", (0, 1, 5, 10, 25, 50, 100, 200, 300, 500, 1000)),
    "experience": ("Experience", (0, 1, 2, 3, 4, 5, 7, 10, 12, 15, 18)),
}


def stars(profile: Profile) -> int:
    return sum(repo.stars for repo in profile.repos)


def grade(score: float, ladder: tuple[float, ...]) -> tuple[int, float]:
    """The highest grade whose score the ladder reaches, and the progress towards the next one."""
    reached = max(i for i, needed in enumerate(ladder) if score >= needed) if score >= ladder[0] else 0
    if reached == len(ladder) - 1:
        return reached, 1.0
    return reached, (max(score, ladder[0]) - ladder[reached]) / (ladder[reached + 1] - ladder[reached])


def years_since(when: datetime, now: datetime) -> float:
    return (now - when).total_seconds() / (365.25 * 86400)


def badges(profile: Profile, now: datetime | None = None) -> list[Badge]:
    """One officer badge per category, highest grade first, ties kept in ladder order."""
    p = profile
    scores: dict[str, float] = {
        "stars": stars(p), "commits": p.commits_total, "followers": p.followers, "issues": p.issues,
        "prs": p.pull_requests, "repos": p.repositories, "reviews": p.reviews,
        "experience": years_since(p.created_at, now or datetime.now(UTC)),
    }
    earned = [Badge(key, label, scores[key], *grade(scores[key], ladder)) for key, (label, ladder) in LADDERS.items()]
    return sorted(earned, key=lambda b: -b.grade)


DECORATIONS = {  # key: name, and the reason it is awarded
    "honor": ("Medal of Honor", "a General of the Army"),
    "service": ("Distinguished Service", "every rank Major or up"),
    "ribbon": ("Service Ribbon", "five years of service"),
}


def decorations(earned: list[Badge]) -> list[str]:
    """The decorations a full set of badges earns, in the order of DECORATIONS."""
    by_key = {b.key: b for b in earned}
    won = {
        "honor": any(b.grade == 10 for b in earned),
        "service": bool(earned) and all(b.grade >= 3 for b in earned),
        "ribbon": "experience" in by_key and by_key["experience"].score >= 5,
    }
    return [key for key in DECORATIONS if won[key]]


def overall(profile: Profile, now: datetime | None = None) -> int:
    """The overall grade: the average of the category grades, rounded down."""
    earned = badges(profile, now)
    return sum(b.grade for b in earned) // len(earned)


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
