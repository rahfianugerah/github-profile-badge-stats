"""The six card layouts and the error card: rows of cells plus the words a screen reader announces."""

from dataclasses import dataclass

from app.ascii import Row, Span, bar, box, clean, fit, leader, pad, portrait, rule, width_of, wrap
from app.scoring import Profile, Repo, Share, Trophy, fmt, languages, rank_for, stars, top_repos, trophies
from app.svg import CELL_W, LINE_H
from app.themes import Theme

WIDTH = 56
DASHBOARD_WIDTH = 80
TILE = 16
LANGUAGE_COLUMN = 18
# The embedded font has no star or fork glyph, so these stand in for them
STAR, FORK, DOT = "*", "Y", "●"
TIER_STYLE = {
    "SSS": "s1", "SS": "s1", "S": "s1", "AAA": "s2", "AA": "s2", "A": "s2", "B": "s3", "C": "s4", "?": "s4", "SECRET": "s5",
}
STAT_KEYS = ("stars", "commits", "prs", "issues", "contribs", "followers", "repos", "rank")
SECTIONS = ("stats", "trophies", "langs", "repos")


@dataclass(frozen=True)
class Card:
    rows: list[Row]
    title: str
    description: str


@dataclass(frozen=True)
class DashboardOptions:
    sections: tuple[str, ...] = SECTIONS
    hide: frozenset[str] = frozenset()
    columns: int = 4
    langs_count: int = 8
    count: int = 4


def even(rows: list[Row]) -> list[Row]:
    """Rows padded to the widest one, so every row of a card has the same cell count."""
    width = max((width_of(row) for row in rows), default=0)
    return [pad(row, width) for row in rows]


def stats_rows(profile: Profile, width: int, hide: frozenset[str]) -> tuple[list[Row], list[str]]:
    p = profile
    rows = [leader("Name:", clean(p.name) or p.login, width)]
    facts: list[str] = []
    if "rank" not in hide:
        level, percentile = rank_for(p)
        rows.append(leader("Rank:", f"{level} top {percentile:.1f}%", width))
        facts.append(f"rank {level}, top {percentile:.1f}%")
    items = [
        ("stars", "Stars:", stars(p)),
        ("commits", f"Commits ({p.year}):", p.commits_this_year),
        ("commits", "Commits (total):", p.commits_total),
        ("prs", "Pull requests:", p.pull_requests),
        ("issues", "Issues:", p.issues),
        ("contribs", "Contributed to:", p.contributed_to),
        ("followers", "Followers:", p.followers),
        ("repos", "Repositories:", p.repositories),
    ]
    shown = [(label, value) for key, label, value in items if key not in hide]
    if shown:
        rows.append(rule("Stats", width))
        rows += [leader(label, fmt(value), width) for label, value in shown]
        facts += [f"{label.rstrip(':').lower()} {fmt(value)}" for label, value in shown]
    return rows, facts


def stats(profile: Profile, hide: frozenset[str]) -> Card:
    body, facts = stats_rows(profile, WIDTH - 4, hide)
    return Card(box(f"{profile.login}@github", body, WIDTH), f"{profile.login} on GitHub: stats", "; ".join(facts))


def score_text(trophy: Trophy) -> str:
    if trophy.category in ("Experience", "LongTimeUser"):
        return f"{trophy.score:.1f}y"
    if trophy.category in ("AncientUser", "OGUser", "Joined2020"):
        return str(int(trophy.score))
    text = fmt(trophy.score)
    return f"{trophy.score / 1000:.0f}k" if len(text) > 5 else text  # a tile has five cells for the score


def tile(trophy: Trophy) -> list[Row]:
    s = TIER_STYLE[trophy.tier]
    inner = TILE - 2

    def line(*spans: Span) -> Row:
        return [Span("│", "b"), *pad(list(spans), inner), Span("│", "b")]

    return [
        [Span("┌" + "─" * inner + "┐", "b")],
        line(Span("  .________.", s)),
        line(Span(" (|", s), Span(trophy.tier.center(8), s), Span("|)", s)),
        line(Span("   \\______/", s)),
        line(Span("     _||_", s)),
        line(Span("    [____]", s)),
        line(Span(fit(trophy.category, inner).center(inner), "k")),
        line(Span(" " + score_text(trophy).ljust(5), "v"), Span(" ▕", "m"), *bar(trophy.progress, 4, style=s), Span("▏", "m")),
        [Span("└" + "─" * inner + "┘", "b")],
    ]


def trophy_grid(items: list[Trophy], columns: int) -> list[Row]:
    rows: list[Row] = []
    for start in range(0, len(items), columns):
        tiles = [tile(t) for t in items[start : start + columns]]
        if rows:
            rows.append([])
        for i in range(len(tiles[0])):
            row: Row = []
            for j, lines in enumerate(tiles):
                row += ([Span(" ")] if j else []) + lines[i]
            rows.append(row)
    return even(rows)


def trophy_card(login: str, items: list[Trophy], columns: int) -> Card:
    rows = trophy_grid(items, columns) or [[Span("no trophies to show", "m")]]
    facts = "; ".join(f"{t.category} {t.tier}" for t in items) or "no trophies"
    return Card(rows, f"{login} on GitHub: trophies", facts)


def language_row(name: str, percent: float, color: str | None, width: int, name_style: str = "k") -> Row:
    return [
        *pad([Span(fit(name, LANGUAGE_COLUMN - 1), name_style)], LANGUAGE_COLUMN),
        *bar(percent / 100, width - LANGUAGE_COLUMN - 8, color),
        Span(f"  {percent:5.1f}%", "v"),
    ]


def language_rows(shares: list[Share], count: int, width: int) -> list[Row]:
    if not shares:
        return [[Span(fit("no language data in the owned repositories read", width), "m")]]
    shown, rest = shares[:count], shares[count:]
    rows = [language_row(s.name, s.percent, s.color, width) for s in shown]
    if rest:
        rows.append(language_row(f"+{len(rest)} more", sum(s.percent for s in rest), None, width, "m"))
    return rows


def language_card(login: str, shares: list[Share], count: int) -> Card:
    facts = "; ".join(f"{s.name} {s.percent:.1f}%" for s in shares[:count]) or "no language data"
    return Card(box("Most used languages", language_rows(shares, count, WIDTH - 4), WIDTH), f"{login} on GitHub: languages", facts)


def repo_box(repo: Repo, width: int) -> list[Row]:
    inner = width - 4
    label = [Span(STAR + " ", "s1"), Span(fmt(repo.stars), "v"), Span("  " + FORK + " ", "m"), Span(fmt(repo.forks), "v")]
    body: list[Row] = [[Span(line)] for line in wrap(clean(repo.description), inner, 2)] or [[Span("no description", "m")]]
    meta: Row = []
    if repo.language:
        meta += [Span(DOT, "a", repo.language_color), Span(" " + fit(clean(repo.language), 24))]
    if repo.is_archived:
        meta += [Span("  " if meta else ""), Span("archived", "n")]
    if meta:
        body.append(meta)
    return box(clean(repo.name), body, width, square=True, label=label)


def repo_rows(repos: list[Repo], width: int) -> list[Row]:
    rows: list[Row] = []
    for repo in repos:
        rows += ([[]] if rows else []) + repo_box(repo, width)
    return rows


def repo_card(login: str, repos: list[Repo]) -> Card:
    rows = repo_rows(repos, WIDTH) or box(f"{login}@github", [[Span("no public repositories to show", "m")]], WIDTH)
    facts = "; ".join(f"{r.name}, {r.stars} stars, {r.forks} forks" for r in repos) or "no repositories"
    return Card(even(rows), f"{login} on GitHub: repositories", facts)


def pin_card(repo: Repo) -> Card:
    return Card(repo_box(repo, WIDTH), f"{repo.name} on GitHub", f"{repo.name}: {repo.stars} stars, {repo.forks} forks")


def dashboard(profile: Profile, options: DashboardOptions, avatar: bytes | None, theme: Theme) -> Card:
    p, o = profile, options
    grid = trophy_grid(trophies(p), o.columns) if "trophies" in o.sections else []
    width = max(DASHBOARD_WIDTH, (width_of(grid[0]) + 4) if grid else 0)
    inner = width - 4
    body: list[Row] = []
    facts: list[str] = []
    for section in o.sections:
        if body:
            body.append([])
        if section == "stats":
            rows, stat_facts = stats_rows(p, inner, o.hide)
            facts += stat_facts
            height = max(8, len(rows))
            columns = round(height * LINE_H / CELL_W)
            picture = portrait(avatar, columns, height, theme.background, theme.dark) if avatar else None
            if picture:
                rows, _ = stats_rows(p, inner - columns - 2, o.hide)
                rows += [[] for _ in range(height - len(rows))]
                rows = [[Span(art, "v"), Span("  "), *row] for art, row in zip(picture, rows)]
            body += rows
        elif section == "trophies":
            body += [rule("Trophies", inner), *(grid or [[Span("no trophies to show", "m")]])]
        elif section == "langs":
            body += [rule("Languages", inner), *language_rows(languages(p), o.langs_count, inner)]
        elif section == "repos":
            body += [rule("Repositories", inner), *(repo_rows(top_repos(p, o.count), inner) or [[Span("no public repositories to show", "m")]])]
    return Card(box(f"{p.login}@github", body, width), f"{p.login} on GitHub: dashboard", "; ".join(facts) or p.login)


def error(message: str, hint: str) -> Card:
    inner = WIDTH - 4
    message, hint = clean(message), clean(hint)
    body = [[Span(fit(f"error: {message}", inner), "n")], [Span(fit(f"hint: {hint}", inner), "m")]]
    return Card(box("github-profile-stats", body, WIDTH), "github-profile-stats error", f"error: {message}. hint: {hint}")
