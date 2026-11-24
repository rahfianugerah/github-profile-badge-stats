"""The card layouts and the error card: rows of cells plus the words a screen reader announces."""

import math
from collections.abc import Callable
from dataclasses import dataclass

from app.ascii import (
    Pixel, Row, Span, bar, bitmap, box, clean, fit, leader, pad, pixel_rows, portrait, rule, width_of, wrap,
)
from app.scoring import (
    DECORATIONS, Badge, Profile, Repo, Share, badges, decorations, fmt, languages, overall, stars, top_repos,
)
from app.svg import CELL_W, LINE_H
from app.themes import Theme

WIDTH = 56
DASHBOARD_WIDTH = 80
BADGE = 25
LANGUAGE_COLUMN = 18
PIE_ROWS = 9
STAR, FORK, DOT = "★", "⑂", "●"  # the renderer draws the first two as shapes
ART_HEIGHT = 18  # insignia and decorations, in half-cell pixels
OFFICERS = (  # pay grade, abbreviation, and title of each U.S. Army commissioned officer rank
    ("O-1", "2LT", "Second Lieutenant"), ("O-2", "1LT", "First Lieutenant"), ("O-3", "CPT", "Captain"),
    ("O-4", "MAJ", "Major"), ("O-5", "LTC", "Lieutenant Colonel"), ("O-6", "COL", "Colonel"),
    ("O-7", "BG", "Brigadier General"), ("O-8", "MG", "Major General"), ("O-9", "LTG", "Lieutenant General"),
    ("O-10", "GEN", "General"), ("", "GA", "General of the Army"),
)
GOLD = (0, 3)  # the second lieutenant's bar and the major's oak leaf are gold; the rest are silver
STAT_KEYS = ("stars", "commits", "prs", "issues", "contribs", "followers", "repos", "rank")
SECTIONS = ("stats", "badges", "langs", "repos")
FALLBACK_COLORS = ("a", "k", "v", "p", "n", "gold", "silver", "t")
PAINTS = {"#": "gold", "s": "silver", "v": "v", "t": "t", "n": "n", "a": "a"}

STAR_11 = """
.....#.....
....###....
....###....
...#####...
###########
.#########.
..#######..
..#######..
.####.####.
.###...###.
.#.......#.
"""
STAR_9 = """
....#....
...###...
...###...
#########
.#######.
..#####..
.###.###.
.##...##.
.#.....#.
"""
STAR_7 = """
...#...
..###..
#######
.#####.
..###..
.##.##.
.#...#.
"""
STAR_5 = """
..#..
.###.
#####
.###.
.#.#.
"""
BAR_ART = """
.###.
#####
#####
#####
#####
#####
#####
#####
#####
#####
#####
#####
#####
#####
#####
.###.
"""
OAK_LEAF = """
.......#.......
......###......
...#..###..#...
..###.###.###..
..###########..
.#.#########.#.
.##.#######.##.
.#############.
..###########..
#..#########..#
##..#######..##
.#############.
..###########..
...#########...
.....#####.....
.......#.......
........#......
"""
EAGLE = """
#.....................#
##...................##
###........##.......###
.###......###......###.
.####.....###.....####.
..####...#####...####..
...####..#####..####...
....###############....
.....#############.....
......###########......
.......#########.......
..###################..
........#.#####.#......
.........#######.......
..........#####........
...........###.........
"""
DECORATION_ART = {
    "honor": """
.vvvvvvvvvvv.
.vtvvvtvvvtv.
.vvvvvvvvvvv.
....vvvvv....
.....###.....
......#......
......#......
.....###.....
.....###.....
....#####....
.###########.
..#########..
...#######...
...#######...
..####.####..
..###...###..
..#.......#..
""",
    "service": """
.nnttaaattnn.
.nnttaaattnn.
.nnttaaattnn.
..nttaaattn..
....taaat....
......#......
....#####....
...#######...
..##.....##..
.##...s...##.
.##..sss..##.
.##.sssss.##.
.##..sss..##.
.##..s.s..##.
..##.....##..
...#######...
....#####....
""",
    "ribbon": """
nnnttaaaaaaattnnn
nnnttaaaaaaattnnn
nnnttaa###aattnnn
nnnttaa###aattnnn
nnnttaaaaaaattnnn
nnnttaaaaaaattnnn
""",
}


@dataclass(frozen=True)
class Card:
    rows: list[Row]
    title: str
    description: str
    window: str | None = None  # terminal window title, drawn as a title bar


@dataclass(frozen=True)
class DashboardOptions:
    sections: tuple[str, ...] = SECTIONS
    hide: frozenset[str] = frozenset()
    columns: int = 3
    langs_count: int = 8
    count: int = 4
    layout: str = "bars"


def even(rows: list[Row]) -> list[Row]:
    """Rows padded to the widest one, so every row of a card has the same cell count."""
    width = max((width_of(row) for row in rows), default=0)
    return [pad(row, width) for row in rows]


def centered(rows: list[Row], width: int) -> list[Row]:
    """Rows of one width moved to the middle of a wider area."""
    left = (width - max((width_of(row) for row in rows), default=0)) // 2
    return [[Span(" " * left), *row] if left > 0 else row for row in rows]


def rank_name(grade: int, with_pay: bool = True) -> str:
    """The rank's title, after its pay grade unless with_pay is false."""
    pay, _, title = OFFICERS[grade]
    return f"{pay} {title}".strip() if with_pay else title


def stats_rows(profile: Profile, width: int, hide: frozenset[str]) -> tuple[list[Row], list[str]]:
    p = profile
    rows = [leader("Name:", clean(p.name) or p.login, width)]
    facts: list[str] = []
    if "rank" not in hide:
        title = rank_name(overall(p))
        rows.append(leader("Rank:", title, width))
        facts.append(f"rank {title}")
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


def score_text(badge: Badge) -> str:
    if badge.key == "experience":
        return f"{badge.score:.1f}y"
    text = fmt(badge.score)
    return f"{badge.score / 1000:.0f}k" if len(text) > 5 else text  # a tile has five cells for the score


def tile(width: int, body: list[Row]) -> list[Row]:
    inner = width - 2
    return [
        [Span("┌" + "─" * inner + "┐", "b")],
        *[[Span("│", "b"), *pad(row, inner), Span("│", "b")] for row in body],
        [Span("└" + "─" * inner + "┘", "b")],
    ]


def middle(text: str, width: int, style: str) -> Row:
    return [Span(fit(text, width).center(width), style)]


def place(art: list[list[Pixel]], spots: list[tuple[int, int]]) -> list[list[Pixel]]:
    """Copies of art with their top-left corners at each (x, y), on the smallest bitmap that holds them."""
    width = max(x for x, _ in spots) + len(art[0])
    height = max(y for _, y in spots) + len(art)
    grid: list[list[Pixel]] = [[None] * width for _ in range(height)]
    for left, top in spots:
        for y, line in enumerate(art):
            for x, pixel in enumerate(line):
                if pixel:
                    grid[top + y][left + x] = pixel
    return grid


def captain(pixel: str) -> list[list[Pixel]]:
    """Two bars joined by two links, as on the captain's insignia."""
    bars = place(bitmap(BAR_ART, {"#": pixel}), [(0, 0), (10, 0)])
    for y in (3, 12):
        for x in range(5, 10):
            bars[y][x] = pixel
    return bars


STARS = {  # grade: star art and the top-left corner of each star
    6: (STAR_11, [(0, 0)]),
    7: (STAR_9, [(0, 0), (12, 0)]),
    8: (STAR_7, [(0, 0), (8, 0), (16, 0)]),
    9: (STAR_5, [(0, 0), (6, 0), (12, 0), (18, 0)]),
    10: (STAR_7, [(7, 0), (0, 5), (14, 5), (3, 11), (11, 11)]),
}


def metal(grade: int) -> str:
    """The insignia's colour class: gold or silver."""
    return "gold" if grade in GOLD else "silver"


def insignia(grade: int) -> list[list[Pixel]]:
    """The officer's insignia for a grade, as a bitmap."""
    pixel = metal(grade)
    if grade <= 1:
        return bitmap(BAR_ART, {"#": pixel})
    if grade == 2:
        return captain(pixel)
    if grade <= 4:
        return bitmap(OAK_LEAF, {"#": pixel})
    if grade == 5:
        return bitmap(EAGLE, {"#": pixel})
    art, spots = STARS[grade]
    return place(bitmap(art, {"#": pixel}), spots)


def canvas(art: list[list[Pixel]], width: int, height: int) -> list[list[Pixel]]:
    """The art in the middle of an empty width by height bitmap."""
    top, left = (height - len(art)) // 2, (width - len(art[0])) // 2
    grid: list[list[Pixel]] = [[None] * width for _ in range(height)]
    for y, line in enumerate(art):
        for x, pixel in enumerate(line):
            grid[top + y][left + x] = pixel
    return grid


def rank_facts(badge: Badge) -> str:
    """The rank in words for a screen reader: the title, abbreviation, and pay grade."""
    pay, abbreviation, title = OFFICERS[badge.grade]
    return f"{badge.label} {title} ({abbreviation}{', ' + pay if pay else ''})"


def badge_tile(badge: Badge) -> list[Row]:
    s, inner = metal(badge.grade), BADGE - 2
    art = pixel_rows(canvas(insignia(badge.grade), inner, ART_HEIGHT))
    score = [Span(" " + score_text(badge).ljust(6), "v"), Span(" ▕", "m"), *bar(badge.progress, inner - 10, style=s), Span("▏", "m")]
    return tile(BADGE, [*art, middle(badge.label, inner, "k"), middle(rank_name(badge.grade), inner, s), score])


def decoration_tile(key: str) -> list[Row]:
    name, reason = DECORATIONS[key]
    inner = BADGE - 2
    art = pixel_rows(canvas(bitmap(DECORATION_ART[key], PAINTS), inner, ART_HEIGHT))
    return tile(BADGE, [*art, middle(name, inner, "k"), middle(reason, inner, "gold"), middle("decoration", inner, "m")])


def badge_grid(items: list[Badge], awards: list[str], columns: int) -> list[Row]:
    tiles = [badge_tile(b) for b in items] + [decoration_tile(key) for key in awards]
    full = min(columns, len(tiles)) * (BADGE + 1) - 1
    rows: list[Row] = []
    for start in range(0, len(tiles), columns):
        group = tiles[start : start + columns]
        left = (full - (len(group) * (BADGE + 1) - 1)) // 2  # a short last row sits in the middle
        if rows:
            rows.append([])
        for i in range(len(group[0])):
            row: Row = [Span(" " * left)] if left else []
            for j, lines in enumerate(group):
                row += ([Span(" ")] if j else []) + lines[i]
            rows.append(row)
    return even(rows)


def badge_card(login: str, items: list[Badge], awards: list[str], columns: int) -> Card:
    rows = badge_grid(items, awards, columns) or [[Span("no badges to show", "m")]]
    facts = [rank_facts(b) for b in items] + [DECORATIONS[key][0] for key in awards]
    return Card(rows, f"{login} on GitHub: rank badges", "; ".join(facts) or "no badges")


def language_row(name: str, percent: float, color: str | None, width: int, name_style: str = "k") -> Row:
    return [
        *pad([Span(fit(name, LANGUAGE_COLUMN - 1), name_style)], LANGUAGE_COLUMN),
        *bar(percent / 100, width - LANGUAGE_COLUMN - 8, color),
        Span(f"  {percent:5.1f}%", "v"),
    ]


def slices(shares: list[Share], count: int) -> list[tuple[str, float, str]]:
    """Name, percent, and pixel paint for each listed language, then one muted slice for the rest."""
    shown, rest = shares[:count], shares[count:]
    out = [(s.name, s.percent, s.color or FALLBACK_COLORS[i % len(FALLBACK_COLORS)]) for i, s in enumerate(shown)]
    if rest:
        out.append((f"+{len(rest)} more", sum(s.percent for s in rest), "m"))
    return out


def language_rows(shares: list[Share], count: int, width: int) -> list[Row]:
    if not shares:
        return [[Span(fit("no language data in the owned repositories read", width), "m")]]
    return [
        language_row(name, percent, paint if paint.startswith("#") else None, width, "m" if paint == "m" else "k")
        for name, percent, paint in slices(shares, count)
    ]


def pie(parts: list[tuple[str, float, str]], rows: int) -> list[Row]:
    """A pixel pie chart rows cells tall, starting at twelve o'clock and running clockwise."""
    radius = rows * LINE_H / 2
    columns = round(2 * radius / CELL_W)
    total = sum(percent for _, percent, _ in parts) or 1
    pixels: list[list[Pixel]] = []
    for py in range(rows * 2):
        line: list[Pixel] = []
        for x in range(columns):
            dx, dy = (x + 0.5) * CELL_W - radius, (py + 0.5) * LINE_H / 2 - radius
            if dx * dx + dy * dy > (radius - 2) ** 2:
                line.append(None)
                continue
            turn = (math.atan2(dx, -dy) / (2 * math.pi)) % 1
            reached, paint = 0.0, parts[-1][2]
            for _, percent, part_paint in parts:
                reached += percent / total
                if turn <= reached:
                    paint = part_paint
                    break
            line.append(paint)
        pixels.append(line)
    return even([pad(row, columns) for row in pixel_rows(pixels)])


def pie_rows(shares: list[Share], count: int, width: int) -> list[Row]:
    if not shares:
        return language_rows(shares, count, width)
    parts = slices(shares, count)
    chart = pie(parts, max(PIE_ROWS, len(parts)))
    legend_width = width - width_of(chart[0]) - 3
    legend = [
        [Span(DOT + " ", "a", paint) if paint.startswith("#") else Span(DOT + " ", paint),
         *pad([Span(fit(name, legend_width - 9), "m" if paint == "m" else "k")], legend_width - 9),
         Span(f"{percent:5.1f}%", "v")]
        for name, percent, paint in parts
    ]
    top = (len(chart) - len(legend)) // 2
    legend = [[] for _ in range(top)] + legend + [[] for _ in range(len(chart) - len(legend) - top)]
    return [[*row, Span("   "), *entry] for row, entry in zip(chart, legend)]


def language_card(login: str, shares: list[Share], count: int, layout: str = "bars") -> Card:
    draw = pie_rows if layout == "pie" else language_rows
    facts = "; ".join(f"{s.name} {s.percent:.1f}%" for s in shares[:count]) or "no language data"
    return Card(box("Most used languages", draw(shares, count, WIDTH - 4), WIDTH), f"{login} on GitHub: languages", facts)


def repo_box(repo: Repo, width: int) -> list[Row]:
    inner = width - 4
    label = [Span(STAR + " ", "gold"), Span(fmt(repo.stars), "v"), Span("  " + FORK + " ", "m"), Span(fmt(repo.forks), "v")]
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
    fits = (DASHBOARD_WIDTH + 1) // (BADGE + 1)  # three badges across the default width
    earned = badges(p)
    tiles = badge_grid(earned, decorations(earned), max(1, min(o.columns, fits))) if "badges" in o.sections else []
    width = max(DASHBOARD_WIDTH, (width_of(tiles[0]) + 4) if tiles else 0)
    inner = width - 4
    draw_languages: Callable[[list[Share], int, int], list[Row]] = pie_rows if o.layout == "pie" else language_rows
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
                top = (height - len(rows)) // 2
                rows = [[] for _ in range(top)] + rows + [[] for _ in range(height - len(rows) - top)]
                rows = [[Span(art, "v"), Span("  "), *row] for art, row in zip(picture, rows)]
            body += rows
        elif section == "badges":
            body += [rule("Rank badges", inner), *centered(tiles or [[Span("no badges to show", "m")]], inner)]
        elif section == "langs":
            body += [rule("Languages", inner), *draw_languages(languages(p), o.langs_count, inner)]
        elif section == "repos":
            body += [rule("Repositories", inner), *(repo_rows(top_repos(p, o.count), inner) or [[Span("no public repositories to show", "m")]])]
    return Card(box(f"{p.login}@github", body, width), f"{p.login} on GitHub: dashboard", "; ".join(facts) or p.login)


def terminal(card: Card, login: str, command: str) -> Card:
    """The card as the output of a command in a terminal window, with the prompt above and the cursor below."""
    prompt = [Span(f"{login}@github", "p"), Span(":", "t"), Span("~", "a"), Span("$ ", "t")]
    rows = [[*prompt, Span(command, "v")], *card.rows, [], [*prompt, Span("█", "a")]]
    return Card(even(rows), card.title, card.description, window=f"{login}@github: ~")


def error(message: str, hint: str) -> Card:
    inner = WIDTH - 4
    message, hint = clean(message), clean(hint)
    body = [[Span(fit(f"error: {message}", inner), "n")], [Span(fit(f"hint: {hint}", inner), "m")]]
    return Card(box("github-profile-stats", body, WIDTH), "github-profile-stats error", f"error: {message}. hint: {hint}")
