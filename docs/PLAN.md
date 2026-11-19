# Technical Plan: GitHub Profile Stats

![Status](https://img.shields.io/badge/Status-WIP-D29922)

How the first release of GitHub Profile Stats is built: the modules, the GitHub queries, the scoring, the ASCII-to-SVG renderer, the caching, and the deployment. It exists so that every module traces to a requirement in [SRS.md](SRS.md), and so that **the one hard problem, borders that line up in every browser, is solved on paper before any code is written**.

| Field | Value |
| :- | :- |
| Derived from | [PRD.md](PRD.md) and [SRS.md](SRS.md) |
| Date | 19 November 2026 |
| Status | <code style="color: yellow">Draft</code> |

## Table of Contents

1. [What the Reference Projects Teach](#1-what-the-reference-projects-teach)
2. [One Function Behind the Hosting Cache](#2-one-function-behind-the-hosting-cache)
3. [Nine Modules and a Font](#3-nine-modules-and-a-font)
4. [Seven Routes With Three Shared Parameters](#4-seven-routes-with-three-shared-parameters)
5. [Two GraphQL Round Trips per Uncached Card](#5-two-graphql-round-trips-per-uncached-card)
6. [Scores Are Pure Functions](#6-scores-are-pure-functions)
7. [Borders Align Because Every Span Sits on Its Own Cell](#7-borders-align-because-every-span-sits-on-its-own-cell)
8. [Six Themes With Fixed Palettes](#8-six-themes-with-fixed-palettes)
9. [Caching Without a Database](#9-caching-without-a-database)
10. [Tokens Rotate on Limits, Never on Missing Users](#10-tokens-rotate-on-limits-never-on-missing-users)
11. [Errors Render as Cards With HTTP 200](#11-errors-render-as-cards-with-http-200)
12. [Vercel Runs It as One Python Function](#12-vercel-runs-it-as-one-python-function)
13. [Tests Mock GitHub at the Transport](#13-tests-mock-github-at-the-transport)
14. [Documentation Ships With the Code](#14-documentation-ships-with-the-code)
15. [Build Order](#15-build-order)
16. [Limits the README Will State](#16-limits-the-readme-will-state)

## 1. What the Reference Projects Teach

Two MIT-licensed projects solve parts of this problem with graphical cards. Their data logic is adapted here; their rendering is not, because their cards are graphical and these are text.

**github-readme-stats** (anuraghazra):

| Part | Taken | Changed or not taken |
| :- | :- | :- |
| Rank formula | The weights, medians, CDFs, thresholds, and levels, verified against the reference's own test vectors | The commit median is always 1000, because commits here are all-time |
| GraphQL fields | The stats, top-languages, and pin field shapes | Merged into one profile query instead of three fetchers |
| Token variables | The `PAT_1` to `PAT_n` names, so self-hosters can reuse their settings | Not taken: the retry off-by-one that sends an empty token, the unanchored variable pattern, and the missing rotation on a REST 403 |
| Cache headers | The per-card TTLs and their clamps, a one-day `stale-while-revalidate`, and the `CACHE_SECONDS` override | `ETag` and 304 are added |
| Language aggregation | Non-fork owned repositories, top 10 languages per repository by size | Not taken: the per-language repository counter shared across languages. Shares are taken over all languages, not only the ones shown |
| Error cards | SVG error cards served with HTTP 200 | The secondary message is escaped too |
| Free-form styling | Nothing | Not taken: the unvalidated `border_radius` and gradient angle, and the crash on an unknown theme. Themes are a fixed list |

**github-profile-trophy** (ryo-ma):

| Part | Taken | Changed or not taken |
| :- | :- | :- |
| Tier thresholds | The eight categories and their thresholds, in section 6 | Commits are all-time instead of the last year. Experience is counted in years instead of 100-day units |
| Secret trophies | All seven, with their conditions | None |
| Progress to the next tier | The formula | None |
| Token handling | Nothing | Not taken: fixed failover across two tokens that also retried a missing user |
| Caching | Nothing | Not taken: the rendered-file cache in `/tmp` and the optional Redis cache. Error pages were HTML cached for 8 hours; here they are SVG cards cached for 10 minutes |
| Escaping | Nothing, because it had none | Every value is escaped |

## 2. One Function Behind the Hosting Cache

A README image link is fetched by GitHub's image proxy, served from the Vercel edge cache when it can be, and otherwise answered by one FastAPI function.

```mermaid
flowchart LR
  R["Profile README"] --> P["GitHub image proxy"]
  P --> E["Vercel edge cache"]
  E -->|"cache miss"| F["FastAPI function: app.main"]
  F --> G[("GitHub GraphQL API")]
  F --> A["avatars.githubusercontent.com"]
```

An uncached stats card, end to end:

```mermaid
sequenceDiagram
  participant P as Image proxy
  participant E as Edge cache
  participant F as FastAPI function
  participant G as GitHub GraphQL
  P->>E: GET /api/stats?username=user-0001
  E->>F: cache miss
  F->>F: validate parameters
  F->>G: profile query with the next token
  G-->>F: user, counts, repositories
  F->>G: commits-by-year query
  G-->>F: yearly totals
  F->>F: score, lay out the grid, render the SVG
  F-->>E: 200 image/svg+xml with Cache-Control and ETag
  E-->>P: the card
```

## 3. Nine Modules and a Font

Each module stays within a few hundred lines. Nothing is abstracted until it has a second use.

```text
api/index.py               Vercel entrypoint, re-exports app
app/main.py                routes, query models, response headers
app/settings.py            typed settings, collects PAT_n
app/github.py              httpx client, token pool, queries, per-instance cache, avatar fetch
app/scoring.py             rank, trophies, languages, top repositories
app/ascii.py               cell grid: spans, rows, dot leaders, rules, boxes, bars, portrait
app/cards.py               the six card layouts and the error card
app/svg.py                 grid to SVG, font embedding, escaping, CSP hash
app/themes.py              the six palettes
app/font/                  the subset WOFF2 and its OFL licence
scripts/subset_font.py     builds app/font/ from the upstream font
scripts/render_examples.py renders docs/examples/ from the test fixtures
tests/                     test_scoring.py, test_render.py, test_api.py, fakes.py, data/*.json
```

| Module | Satisfies |
| :- | :- |
| `app/main.py` | FR-PARAM-01 to FR-PARAM-05, FR-CACHE-01 to FR-CACHE-04, FR-ERR-01 to FR-ERR-04, FR-HEALTH-01, FR-ACCESS-01 |
| `app/settings.py` | FR-TOKEN-01, FR-CACHE-04, FR-ACCESS-01 |
| `app/github.py` | FR-TOKEN-02 to FR-TOKEN-06, FR-CACHE-05, FR-ERR-05, NFR-SEC-04 |
| `app/scoring.py` | FR-STATS-03, FR-STATS-05, FR-TROPHY-02, FR-TROPHY-04, FR-TROPHY-07, FR-LANG-01, FR-LANG-04 to FR-LANG-06, FR-REPO-01 |
| `app/ascii.py`, `app/cards.py` | FR-STATS-01 to FR-STATS-07, FR-TROPHY-01 to FR-TROPHY-06, FR-LANG-02, FR-LANG-03, FR-LANG-07, FR-REPO-02 to FR-REPO-05, FR-DASH-01 to FR-DASH-05, NFR-ALIGN-01 |
| `app/svg.py`, `app/font/` | NFR-ALIGN-02, NFR-SEC-01, NFR-SEC-03, NFR-SIZE-01, NFR-A11Y-01 |
| `app/themes.py` | FR-THEME-01 to FR-THEME-03 |

## 4. Seven Routes With Three Shared Parameters

Every card route takes `username`, `theme`, and `cache_seconds`. Each route's parameters are one Pydantic model with `extra="forbid"`, so an unknown parameter is rejected rather than ignored. A failed validation becomes the `invalid_param` error card, per section 11.

| Route | Own parameters | Default TTL | TTL clamp |
| :- | :- | :- | :- |
| `/api/stats` | `hide` | 1 day | 12 hours to 2 days |
| `/api/trophies` | `columns` (1 to 8, default 4), `hide` | 1 day | 12 hours to 2 days |
| `/api/top-langs` | `langs_count` (1 to 20, default 8), `hide`, `exclude_repo` | 6 days | 2 to 10 days |
| `/api/top-repos` | `count` (1 to 10, default 4), `sort` (`stars` or `pushed`), `repos` | 2 days | 1 to 10 days |
| `/api/pin` | `repo` (required) | 10 days | 1 to 10 days |
| `/api/card` | `sections`, `avatar` (default `true`), and the section parameters above | 1 day | 12 hours to 2 days |
| `/health` | None | `no-store` | None |

| Shared parameter | Rule |
| :- | :- |
| `username` | 1 to 39 characters matching `^[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*$`, cached in lowercase |
| `theme` | One of `dark`, `light`, `auto`, `dracula`, `gruvbox`, `matrix`. Default `dark` |
| `cache_seconds` | An integer, clamped to the route's TTL range |
| `repo`, `repos`, `exclude_repo` | Each name matches `^[A-Za-z0-9._-]{1,100}$` |
| A list parameter | Comma-separated, trimmed, compared in lowercase |
| A boolean parameter | `true` or `false`. Pydantic's other boolean words, such as `1` and `0`, are accepted too |

The routes are unversioned on purpose. They are pasted into READMEs, so a short URL matters more than room for a second version, and a later change adds parameters instead of breaking paths.

## 5. Two GraphQL Round Trips per Uncached Card

Every card for one user reads the same profile query, so the cards share one fetch per instance, per section 9. Every request uses variables, never string interpolation.

**Round trip 1, the profile.** It returns everything except the commit history:

```graphql
query Profile($login: String!) {
  user(login: $login) {
    login
    name
    createdAt
    avatarUrl(size: 64)
    followers { totalCount }
    organizations(first: 1) { totalCount }
    pullRequests(first: 1) { totalCount }
    openIssues: issues(states: OPEN) { totalCount }
    closedIssues: issues(states: CLOSED) { totalCount }
    repositoriesContributedTo(first: 1, contributionTypes: [COMMIT, ISSUE, PULL_REQUEST, REPOSITORY]) { totalCount }
    contributionsCollection {
      totalPullRequestReviewContributions
      contributionYears
    }
    repositories(first: 100, privacy: PUBLIC, ownerAffiliations: OWNER, orderBy: {field: STARGAZERS, direction: DESC}) {
      totalCount
      nodes {
        name
        description
        isFork
        isArchived
        isPrivate
        stargazerCount
        forkCount
        pushedAt
        primaryLanguage { name color }
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
  }
}
```

**Round trip 2, commits by year.** GitHub reports contributions in windows of at most one year, so the query carries one alias per year listed in `contributionYears`, built at runtime with one pair of variables per year. Each window runs from `YYYY-01-01T00:00:00Z` to `YYYY-12-31T23:59:59Z`, and the current year's window ends at the time of the request. The aliases sum to the all-time total, and the current year's alias is the current-year count. This avoids GitHub's REST commit search, which has its own limit of 30 requests per minute and counts commits differently.

```graphql
query Commits($login: String!, $from0: DateTime!, $to0: DateTime!, $from1: DateTime!, $to1: DateTime!) {
  user(login: $login) {
    y0: contributionsCollection(from: $from0, to: $to0) { totalCommitContributions restrictedContributionsCount }
    y1: contributionsCollection(from: $from1, to: $to1) { totalCommitContributions restrictedContributionsCount }
  }
}
```

A year's commit count is `totalCommitContributions + restrictedContributionsCount`, per FR-STATS-05. GitHub exposes no private commit count, only a private contribution count across every contribution type, so the private part is an approximation.

**Explicit repositories** (`repos` and `/api/pin`) take one more query with one alias per name. A missing name comes back as an `errors` entry with type `NOT_FOUND` on that alias, which becomes `repo_not_found`. So does a private repository, which a token with scopes could otherwise see.

```graphql
query Repos($login: String!, $r0: String!) {
  r0: repository(owner: $login, name: $r0) {
    name description isFork isArchived isPrivate stargazerCount forkCount pushedAt
    primaryLanguage { name color }
  }
}
```

**The avatar** is fetched only for the dashboard. It is downloaded only when `avatarUrl` is on the host `avatars.githubusercontent.com`, with a 3 s timeout, stopping the download past 1 MB. Pillow decodes it with its decompression-bomb limit left on, composites it onto the theme background, converts it to grayscale, and resizes it to the portrait size. The resize corrects for a cell being taller than it is wide. Each pixel then maps to the ramp ` .:-=+*#%@`, reversed for dark themes so that bright pixels draw dense characters. Any failure drops the portrait, per FR-DASH-04.

## 6. Scores Are Pure Functions

`app/scoring.py` reads nothing and writes nothing. Its functions take the parsed GitHub data and return numbers, so every rule below is tested without a network.

**Rank**, ported from github-readme-stats:

```python
def exponential_cdf(x: float) -> float:
    return 1 - 2 ** -x

def log_normal_cdf(x: float) -> float:
    return x / (1 + x)

def rank(commits: int, prs: int, issues: int, reviews: int, stars: int, followers: int,
         commits_median: float = 1000) -> tuple[str, float]:
    score = (
        2 * exponential_cdf(commits / commits_median)
        + 3 * exponential_cdf(prs / 50)
        + 1 * exponential_cdf(issues / 25)
        + 1 * exponential_cdf(reviews / 2)
        + 4 * log_normal_cdf(stars / 50)
        + 1 * log_normal_cdf(followers / 10)
    ) / 12
    percentile = (1 - score) * 100
    thresholds = [1, 12.5, 25, 37.5, 50, 62.5, 75, 87.5, 100]
    levels = ["S", "A+", "A", "A-", "B+", "B", "B-", "C+", "C"]
    return levels[next(i for i, t in enumerate(thresholds) if percentile <= t)], percentile
```

The inputs are all-time commits, pull requests, issues opened, reviews in the last year, stars on owned repositories, and followers. These vectors are the tests, checked against a run of this exact function. The reference project's own vectors, which use a commit median of 250, all reproduce exactly, which proves the port.

| Commits, PRs, issues, reviews, stars, followers | Commit median | Level | Percentile |
| :- | :- | :- | :- |
| 0, 0, 0, 0, 0, 0 | 1000 | C | 100.0 |
| 1000, 50, 25, 10, 50, 10 | 1000 | B+ | 46.09375 |
| 500, 100, 50, 20, 200, 40 | 1000 | A- | 28.459917707275785 |
| 1000, 200, 100, 40, 800, 160 | 1000 | A | 12.86765500610949 |
| 1300, 1500, 4500, 1000, 600000, 50000 | 1000 | A+ | 6.7732138726339315 |
| 125, 25, 10, 5, 25, 5 | 250 | B- | 65.02918514848255 |
| 500, 100, 50, 20, 200, 40 | 250 | A | 20.841471354166664 |
| 1300, 1500, 4500, 1000, 600000, 50000 | 250 | S | 0.4578556547153667 |

**Trophy tiers**, ported from github-profile-trophy. A category's tier is the first tier, from `SSS` down, whose threshold the score reaches. Below `C` the tier is `?`.

| Category | Score | SSS | SS | S | AAA | AA | A | B | C |
| :- | :- | :- | :- | :- | :- | :- | :- | :- | :- |
| Stars | Stars on owned repositories | 2000 | 700 | 200 | 100 | 50 | 30 | 10 | 1 |
| Commits | All-time commits | 4000 | 2000 | 1000 | 500 | 200 | 100 | 10 | 1 |
| Followers | Followers | 1000 | 400 | 200 | 100 | 50 | 20 | 10 | 1 |
| Issues | Issues opened | 1000 | 500 | 200 | 100 | 50 | 20 | 10 | 1 |
| PullRequest | Pull requests opened | 1000 | 500 | 200 | 100 | 50 | 20 | 10 | 1 |
| Repositories | Owned repositories, forks included | 50 | 45 | 40 | 35 | 30 | 20 | 10 | 1 |
| Reviews | Pull request reviews in the last year | 70 | 57 | 45 | 30 | 20 | 8 | 3 | 1 |
| Experience | Years since the account was created | 20 | 15 | 10 | 7.5 | 5 | 3 | 1.5 | 0.5 |

Progress to the next tier is `(score - current threshold) / (next threshold - current threshold)`. At `SSS` it is 1. At `?` it is `score / C threshold`.

The secret trophies have the tier `SECRET` and appear only when earned, after the eight categories:

| Trophy | Earned when |
| :- | :- |
| MultiLanguage | 10 or more distinct languages across the owned repositories read |
| AllSuperRank | Stars, Commits, Followers, Issues, PullRequest, Repositories, and Reviews are all at `S`, `SS`, or `SSS` |
| AncientUser | The account was created in 2010 or earlier |
| OGUser | The account was created in 2008 or earlier |
| LongTimeUser | The account is at least 10 years old |
| Organizations | The user is a public member of 3 or more organizations |
| Joined2020 | The account was created in 2020 |

The eight category tiles sort by `SSS`, `SS`, `S`, `AAA`, `AA`, `A`, `B`, `C`, then `?`, keeping the table order within a tier. The earned secret trophies follow, in the order of the table above.

**Languages.** Bytes per language are summed with `collections.Counter` over the non-fork repositories read, after removing `exclude_repo` and the `hide` languages. Each language's share is its bytes over the total of all languages. The top `langs_count` are listed, and the rest fold into a labelled `+[n] more` row, so no language is dropped silently.

**Top repositories.** Non-fork repositories are sorted by `(stars, forks)` descending, or by `pushedAt` descending with `sort=pushed`, with the name as the final tiebreak.

**Number format.** Below 10,000 a count gets a thousands separator. From 10,000 it shows one decimal and `k`, and from a million one decimal and `M`.

## 7. Borders Align Because Every Span Sits on Its Own Cell

The renderer turns a grid of characters into an SVG whose box-drawing borders join exactly. Three things break that in other ASCII renderers, and each has a fix here.

| What breaks alignment | Fix |
| :- | :- |
| The viewer's monospace font lacks a box-drawing glyph, so a proportional fallback font draws it at a different width | One subset font is embedded in every SVG, so every viewer uses the same glyphs |
| Glyph widths accumulate across a row, so one wrong-width character shifts everything after it | Every span is positioned at its absolute cell column, so an error cannot travel past its own span |
| Line height leaves gaps between rows, so vertical borders look dashed | The line height is the font's own ascender-to-descender height, which box-drawing glyphs are designed to fill |

**1. Layouts build a grid.** A card is a list of rows. A row is a list of spans:

```python
@dataclass(frozen=True)
class Span:
    text: str
    style: str  # theme class: "k" key, "v" value, "b" border, "m" muted, "a" accent

Row = list[Span]
```

`app/ascii.py` provides the pieces: a dot-leader `key: ..... value` row, a `- Title ----` rule, a rounded or square box with a title in its top border, a bar with one-eighth-cell precision using U+2588 to U+258F, word-wrapping, truncation with `...`, and the portrait. Every row is padded to the card's width, and the renderer asserts that all rows have the same cell count, per NFR-ALIGN-01.

**2. Cell width is measured, not assumed.** A character's width comes from `unicodedata.east_asian_width`: `W` and `F` count as 2 cells, a combining mark as 0, and everything else as 1. Text from GitHub is NFC-normalized and has its control characters stripped before it is measured, and it is truncated to its column.

**3. One embedded font.** JetBrains Mono Regular, under the SIL Open Font License 1.1, is subset by `scripts/subset_font.py` using fontTools, a development dependency only. The subset holds:

- printable ASCII, U+0020 to U+007E
- box drawing, U+2500 to U+257F
- block elements, U+2580 to U+259F
- the bullet U+25CF before a language name

It is committed as `app/font/` in WOFF2, 6.5 KB, and embedded in each card as a base64 `@font-face`. GitHub shows a README image through `<img>`, which blocks external fonts but allows a `data:` URI. JetBrains Mono has no star (U+2605) and no fork (U+2442) glyph, so the cards draw them as `*` and `Y`. The script stops and names any code point of the charset the font lacks, and a test checks that every fixed glyph a card can draw is in the subset, per NFR-ALIGN-02.

**4. Fixed metrics.** At a 14 px font size, `CELL_W` is the advance width divided by units-per-em, times 14. `LINE_H` is the `hhea` ascender minus the descender, divided by units-per-em, times 14. The subset script prints both values, and a test reads the font file and asserts the constants in `app/svg.py` match. For JetBrains Mono they are 8.4 px and 18.48 px, with an ascent of 14.28 px. Its vertical box glyph reaches past the line height at both ends, so stacked rows join without a gap.

**5. Every span is a positioned `tspan`.** One `<text>` per row, and inside it one `<tspan>` per span with its own `x`:

```xml
<text y="40"><tspan x="16" class="b">│</tspan><tspan x="32.8" class="k">Stars:</tspan><tspan x="89.2" class="m">.......</tspan><tspan x="152.2" class="v">342</tspan></text>
```

`x` is `PAD + column * CELL_W` and `y` is `PAD + row * LINE_H + ascender`. A span of text from GitHub can only be wrong inside its own width; the next span and the border still land on their cells. Runs of two or more spaces are never emitted: each stretch of text between them gets its own `tspan` at its own cell, so the viewer's whitespace handling cannot shift anything.

**6. The document.** Each card is a single SVG:

- `<svg>` with `role="img"`, a `<title>`, and a `<desc>` stating the card's numbers in words, per NFR-A11Y-01
- one `<style>` block holding the `@font-face`, `text { font: 14px "GPS Mono", ui-monospace, monospace; white-space: pre; }`, and the theme classes
- one rounded background `<rect>`
- one `<text>` per row

Every text value and attribute goes through `xml.sax.saxutils.escape` with `"` and `'` added to the entity map, per NFR-SEC-01. A language colour from GitHub is used only when it matches `^#[0-9a-fA-F]{6}$`; otherwise it falls back to the accent colour.

**7. Response headers.** Every card response carries these headers:

```text
Content-Type: image/svg+xml; charset=utf-8
Content-Security-Policy: default-src 'none'; style-src 'sha256-<base64 SHA-256 of the style block>'; font-src data:
X-Content-Type-Options: nosniff
Referrer-Policy: no-referrer
```

The style block is hashed per response, so the policy never needs `unsafe-inline`, per NFR-SEC-03.

## 8. Six Themes With Fixed Palettes

A theme is a fixed palette in `app/themes.py`. `dark` follows the reference design's terminal palette: orange keys, light blue values, grey leaders, on GitHub's dark background.

| Theme | Background | Border | Text | Key | Value | Muted | Accent | Positive | Negative |
| :- | :- | :- | :- | :- | :- | :- | :- | :- | :- |
| `dark` | `#161b22` | `#30363d` | `#c9d1d9` | `#ffa657` | `#a5d6ff` | `#616e7f` | `#79c0ff` | `#3fb950` | `#f85149` |
| `light` | `#ffffff` | `#d0d7de` | `#1f2328` | `#953800` | `#0a3069` | `#6e7781` | `#0969da` | `#1a7f37` | `#cf222e` |
| `dracula` | `#282a36` | `#44475a` | `#f8f8f2` | `#ffb86c` | `#8be9fd` | `#6272a4` | `#bd93f9` | `#50fa7b` | `#ff5555` |
| `gruvbox` | `#282828` | `#504945` | `#ebdbb2` | `#fe8019` | `#83a598` | `#928374` | `#fabd2f` | `#b8bb26` | `#fb4934` |
| `matrix` | `#0d0208` | `#003b00` | `#00ff41` | `#00ff41` | `#d6ffd6` | `#008f11` | `#39ff14` | `#00ff41` | `#ff3131` |

| Theme | S tiers | A tiers | B | C and `?` | SECRET |
| :- | :- | :- | :- | :- | :- |
| `dark` | `#e3b341` | `#c9d1d9` | `#db6d28` | `#616e7f` | `#d2a8ff` |
| `light` | `#9a6700` | `#57606a` | `#bc4c00` | `#6e7781` | `#8250df` |
| `dracula` | `#f1fa8c` | `#f8f8f2` | `#ffb86c` | `#6272a4` | `#ff79c6` |
| `gruvbox` | `#fabd2f` | `#ebdbb2` | `#d65d0e` | `#928374` | `#d3869b` |
| `matrix` | `#39ff14` | `#00ff41` | `#00b82e` | `#008f11` | `#d6ffd6` |

`auto` writes the `dark` classes and repeats them with the `light` colours inside `@media (prefers-color-scheme: light)`. That media query follows the viewer's operating system or browser preference, not the theme chosen in GitHub's own settings, which an image cannot see.

## 9. Caching Without a Database

Three caches sit in front of GitHub, and the service runs only one of them.

| Layer | Owner | Keyed by | Lifetime |
| :- | :- | :- | :- |
| GitHub image proxy | GitHub | The image URL | GitHub's own schedule, informed by `Cache-Control` |
| Vercel edge cache | Vercel | The full request URL, query string included | `s-maxage`, then `stale-while-revalidate` |
| Per-instance memory | This service | Lowercase username and query kind | 10 minutes, at most 256 entries |

**Data cards** are served with `Cache-Control: public, max-age=T, s-maxage=T, stale-while-revalidate=86400`, where `T` comes from section 4 after `cache_seconds`. **Error cards** get `public, max-age=600, s-maxage=600`. When `CACHE_SECONDS` is set it replaces every `T`, and `0` sends `no-store`.

**ETag.** The `ETag` is the first 16 hex characters of the SHA-256 of the body, in quotes. A request whose `If-None-Match` matches it gets a 304 with no body.

**Per-instance memory.** A plain dict stores the `asyncio.Task` of each GitHub fetch rather than its result, so concurrent requests for one user on one warm instance await the same fetch. A README holding four cards then costs one profile query instead of four. An entry expires after 10 minutes, and the oldest entry is evicted past 256. A failed fetch is removed at once, so an error is never cached in memory. A comment in the code marks this as a known ceiling: the cache is per instance only, and the upgrade path is a shared store once the token pool runs dry under real load.

## 10. Tokens Rotate on Limits, Never on Missing Users

`app/settings.py` reads every environment key matching `^PAT_(\d+)$`, sorts them by number, and fails at startup with `No GitHub token configured: set PAT_1` when there are none. A token's value is never logged; a log line names its index, such as `PAT_2`.

Each request starts at the next token in a round-robin counter and tries each token at most once. Every GitHub answer is classified:

| GitHub answer | Meaning | Action |
| :- | :- | :- |
| `errors[].type` is `RATE_LIMITED` | This token's budget is spent | Next token. Cool this one down until `x-ratelimit-reset` |
| HTTP 403 or 429 with `x-ratelimit-remaining: 0` or a rate-limit message | A primary or secondary limit | Next token. Cool down until `retry-after` when present, otherwise `x-ratelimit-reset` |
| HTTP 401 | Bad credentials | Next token. Log the index as invalid |
| HTTP 403 with a suspended-account message | The token's account is suspended | Next token |
| `errors[].type` is `NOT_FOUND` on `user` | The user does not exist, or is an organization | `user_not_found`, no retry |
| A timeout or a connection error | Network failure | `upstream`, no retry |
| Any other HTTP 5xx | GitHub failure | `upstream`, no retry |

When every token has been tried or is cooling down, the request returns `rate_limited`. When every token was rejected rather than limited, it returns `upstream` with `GitHub rejected every token of this instance`, so an instance owner looks at the tokens and not at the limit. The httpx client is created once, with `base_url="https://api.github.com"`, a 3 s connect timeout, a 4 s read timeout, and a `User-Agent` naming the project. That way two sequential queries and the avatar fit inside the 10 s function limit.

## 11. Errors Render as Cards With HTTP 200

GitHub's image proxy shows any response other than HTTP 200 as a broken image, so an error status would hide the message from the reader. **Every error is an SVG card served with HTTP 200**, its cause in the `X-Card-Error` header for tools and tests, and its cache limited to 10 minutes.

| `X-Card-Error` | When | First line | Second line |
| :- | :- | :- | :- |
| `invalid_param` | A parameter fails validation | `error: invalid value for "[parameter]"` | `hint: [accepted values or range]` |
| `user_not_found` | GitHub has no such user | `error: user "[login]" was not found` | `hint: check the spelling of the username` |
| `repo_not_found` | `repo` or `repos` names a missing repository | `error: repository "[name]" was not found` | `hint: use a repository owned by [login]` |
| `forbidden` | `ALLOWED_USERNAMES` excludes the user | `error: this instance serves selected users only` | `hint: deploy your own instance` |
| `rate_limited` | Every token is limited | `error: GitHub rate limit reached` | `hint: try again later, or deploy your own instance` |
| `upstream` | GitHub timed out or failed | `error: GitHub did not answer` | `hint: try again later` |
| `upstream` | GitHub rejected every token | `error: GitHub rejected every token of this instance` | `hint: the instance owner must replace PAT_1` |
| `internal` | Anything else | `error: something went wrong` | `hint: open an issue if this persists` |

An error card uses the requested theme when it is valid, and `dark` otherwise. An `internal` error is logged to stdout with its stack trace; the card itself never shows internal detail. The service never renders a data card with a missing number, per FR-ERR-05.

## 12. Vercel Runs It as One Python Function

| File | Content |
| :- | :- |
| `api/index.py` | `from app.main import app`, so Vercel finds the ASGI app |
| `vercel.json` | One rewrite sending every path to the function, and a 10 s maximum duration |
| `.python-version` | `3.13` |
| `pyproject.toml` | `requires-python = "~=3.13.0"`, runtime and development dependencies |
| `uv.lock` | The lockfile Vercel installs from |
| `.vercelignore` | `tests/`, `docs/`, and `scripts/` stay out of the deployment |
| `.env.example` | Every setting name with a `__fill__` placeholder |

```json
{
  "rewrites": [{ "source": "/(.*)", "destination": "/api/index" }],
  "functions": { "api/index.py": { "maxDuration": 10 } }
}
```

**Dependencies.** At runtime: `fastapi`, `httpx`, `pydantic-settings`, and `pillow`. For development, under `[project.optional-dependencies] dev`: `pytest`, `mypy`, `fonttools[woff]`, and `uvicorn[standard]` for running locally. Each is pinned to its current major with a bounded range at scaffold time, such as `fastapi>=0.165,<1.0`.

**Settings.**

| Setting | Required | Purpose |
| :- | :- | :- |
| `PAT_1` | Yes | The first GitHub token |
| `PAT_2` to `PAT_n` | No | More tokens for the pool |
| `CACHE_SECONDS` | No | Replaces every TTL. `0` disables caching |
| `ALLOWED_USERNAMES` | No | Comma-separated usernames this instance serves |

A token needs no scopes, because every field read here is public. On Vercel each token is added as a Sensitive environment variable in the project settings, or with `vercel env add PAT_1 production`. The README's Deploy button opens `https://vercel.com/new/clone` with the repository URL and `env=PAT_1`, and the repository URL is <code style="color: yellow">Needs Confirmation</code> until the remote exists.

**Branches.** `dev` is the default branch, and contributors open pull requests into it. `staging` and `main` are promoted to by pull request. `main` is the production deployment; `dev` and `staging` get preview deployments.

**Running locally:**

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env               # then set PAT_1 by hand
uvicorn app.main:app --reload
```

## 13. Tests Mock GitHub at the Transport

Plain pytest functions, no fixtures framework, and no new mocking library:

- GitHub is mocked with `httpx.MockTransport`, which httpx already ships.
- Async code runs inside `asyncio.run`, so `pytest-asyncio` is not needed.
- Fixture data lives in `tests/data/*.json` under the placeholder login `user-0001`, never a real person's profile.

| File | Checks | Codes |
| :- | :- | :- |
| `tests/test_scoring.py` | The rank vectors in section 6. Each trophy threshold and the value one below it. Progress at the tier edges. The secret trophy conditions. Language shares summing to 100%. Repository sort orders | FR-STATS-03, FR-TROPHY-02, FR-TROPHY-04, FR-LANG-05, FR-REPO-01 |
| `tests/test_render.py` | Equal row widths for every card and theme. The SVG parses with `xml.etree.ElementTree`. A hostile description is escaped. Every fixed glyph is in the font's `cmap`. The cell and line constants match the font. The CSP hash matches the style block. The dashboard stays under 80 KB. `auto` carries the light media query | NFR-ALIGN-01, NFR-ALIGN-02, NFR-SEC-01, NFR-SEC-03, NFR-SIZE-01, NFR-A11Y-01, FR-THEME-03 |
| `tests/test_api.py` | Each route through FastAPI's `TestClient`: the content type, `Cache-Control`, `ETag`, and 304. `PAT_1` limited falling through to `PAT_2`. Every token limited. An unknown user. A missing repository. An unknown parameter. The avatar failing. `/health` making no GitHub request. No token in any response or log | FR-PARAM, FR-CACHE, FR-TOKEN, FR-ERR, FR-DASH-04, FR-HEALTH-01, NFR-SEC-02 |

`scripts/render_examples.py` renders every card in the dark theme, and the stats card in every theme, into `docs/examples/`, through the real app and the fake GitHub. Those files are the README's images and the material for the visual check in NFR-ALIGN-03.

All three query shapes in section 5 have also been validated against GitHub's published GraphQL schema, since the fake cannot catch a field GitHub does not have.

CI runs on every pull request with GitHub Actions: `pytest`, `mypy app api scripts`, and `pip-audit`. Any known vulnerability fails the build.

## 14. Documentation Ships With the Code

Written in step 6 of the build order, each in the same pull request as the code it describes:

| File | Holds |
| :- | :- |
| `README.md` | What it is, shown with the cards from `docs/examples/`. Copy-paste embed snippets, including a `<picture>` snippet for light and dark. Parameter tables for every route. Self-hosting with the Deploy button. Local setup. Known Limitations. The licence and credits to both reference projects |
| `CONTRIBUTING.md` | Local setup and tests. The layout rules: equal row widths, glyphs from the font only. Conventional Commits with a `-` list body and no emoji. The flow: fork, branch as `<type>/<description>`, pull request into `dev`. AI assistance is welcome and credited with a `Co-Authored-By` trailer, and the contributor stays accountable for the change |
| `CODE_OF_CONDUCT.md` | Contributor Covenant 2.1. The enforcement contact is an open question in the PRD, so none is invented |
| `SECURITY.md` | Reports through GitHub private vulnerability reporting. The supported version is the latest `main`. How tokens are held: environment settings only, never logged, never rendered, no scopes needed |
| `LICENSE` | MIT, with the copyright notices of github-readme-stats and github-profile-trophy appended for the adapted logic. The font's OFL licence ships beside it in `app/font/` |

## 15. Build Order

Each step lands as its own pull request into `dev`, and cites the codes it satisfies.

| Step | Delivers | Codes |
| :- | :- | :- |
| 1 | Scaffold: `pyproject.toml`, settings, `/health`, the Vercel files, `.env.example`, CI | FR-TOKEN-01, FR-HEALTH-01 |
| 2 | Font subset, grid primitives, SVG renderer, render tests | NFR-ALIGN-01, NFR-ALIGN-02, NFR-SEC-01, NFR-SEC-03, NFR-A11Y-01 |
| 3 | GitHub client, token pool, per-instance cache | FR-TOKEN-02 to FR-TOKEN-06, FR-CACHE-05, NFR-SEC-04 |
| 4 | Scoring and its tests | FR-STATS-03, FR-TROPHY-02, FR-TROPHY-04, FR-LANG-05 |
| 5 | The cards, one per pull request: stats, languages, trophies, repositories and pin, then the dashboard and portrait | FR-STATS, FR-LANG, FR-TROPHY, FR-REPO, FR-DASH, FR-THEME, FR-CACHE, FR-ERR |
| 6 | Documentation suite and examples | None. It describes the steps above |
| 7 | Preview deployment, the visual and timing checks, then production | NFR-ALIGN-03, NFR-PERF-01, NFR-PERF-02 |

## 16. Limits the README Will State

- **Only the 100 most-starred public repositories are read.** Stars and languages from the rest are not counted. Reading further pages would slow every uncached card; the PRD keeps it as an open question.
- **Reviews cover the last year only.** That is the only window GitHub's API reports for them.
- **Private work counts only if the user shows it.** The private part of the commit count is GitHub's private contribution count, which spans every contribution type.
- **`auto` follows the viewer's system preference**, not the theme chosen in GitHub's settings.
- **Numbers lag by up to the cache lifetime**, one day for the stats card by default.
- **Each instance caches on its own.** There is no shared cache, so a busy public instance can still run out of token budget.
- **Text outside the font, such as CJK or emoji in a repository description, uses the viewer's fallback font.** It stays inside its own column but may look uneven.
- **Stars and forks are marked `*` and `Y`**, because the font has neither glyph.
- **`auto` draws the portrait for a dark background**, since an image's text cannot change with the media query.
- **Box alignment has been checked in Chromium only.** Firefox and Safari are checked on the first preview deployment.
