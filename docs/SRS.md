# SRS: GitHub Profile Stats

![Status](https://img.shields.io/badge/Status-WIP-D29922)

The numbered requirements GitHub Profile Stats must meet, each written so a tester can check it on its own. It exists so that every change can name the requirement it serves, and **every requirement can be proven true or false on the day it ships**.

| Field | Value |
| :- | :- |
| Derived from | [PRD.md](PRD.md) |
| Date | 19 November 2026 |
| Status | <code style="color: yellow">Draft</code> |

## Table of Contents

1. [Introduction](#1-introduction)
2. [Overall Description](#2-overall-description)
3. [Specific Requirements](#3-specific-requirements)

## 1. Introduction

### 1.1 Purpose

This document lists what GitHub Profile Stats must do, as numbered requirements. The owner approves it. Contributors cite its codes in commits, pull requests, and tests. Reviewers check a change against it.

### 1.2 Scope

GitHub Profile Stats is a web service that renders GitHub profile cards as SVG images in a terminal ASCII style. Its main functions are the stats, rank badges, languages, repositories, and dashboard cards, the themes, self-hosting, and the caching and token handling that keep cards available.

- **Inside the boundary:** receiving image requests, validating parameters, reading GitHub's API, computing officer ranks and decorations, laying out and rendering the SVG, and setting the response headers.
- **Outside the boundary:** the README that embeds the image, GitHub's image proxy, the hosting cache, and GitHub itself.

### 1.3 Definitions and Acronyms

| Term | Meaning |
| :- | :- |
| Card | One SVG image returned by one request |
| Cell | One character position in a card's monospace grid. Every row of a card has the same number of cells |
| PAT | A GitHub personal access token, used to call GitHub's API |
| Token pool | The PATs a deployment is configured with, named `PAT_1` to `PAT_n` |
| Rank | One of the eleven U.S. Army commissioned officer ranks, O-1 Second Lieutenant to General of the Army |
| Decoration | A medal or ribbon awarded for a milestone, shown after the rank badges |
| Image proxy | The GitHub service that fetches and caches every image a README embeds |
| Edge cache | The hosting platform's cache in front of the service, keyed by the full request URL |
| TTL | How long a response may be served from a cache, in seconds |
| Error card | An SVG card that states what went wrong, returned in place of a data card |

### 1.4 References

- [PRD.md](PRD.md), the problem and the non-goals
- [PLAN.md](PLAN.md), the technical design that satisfies these requirements
- GitHub GraphQL API: `https://docs.github.com/en/graphql`
- GitHub GraphQL rate limits: `https://docs.github.com/en/graphql/overview/rate-limits-and-node-limits-for-the-graphql-api`
- Vercel Python runtime: `https://vercel.com/docs/functions/runtimes/python`

## 2. Overall Description

### 2.1 Product Perspective

A standalone service with no database. A README's image link reaches it through GitHub's image proxy and the hosting edge cache, and it reads GitHub's GraphQL API and GitHub's avatar host. The request path is `README > image proxy > edge cache > service > GitHub`.

### 2.2 Product Functions

| Function | Description | Traces to |
| :- | :- | :- |
| F1 | Stats card | PRD What Is Built, item 1 |
| F2 | Rank badges and decorations | PRD What Is Built, item 2 |
| F3 | Languages card | PRD What Is Built, item 3 |
| F4 | Repositories card and single-repository card | PRD What Is Built, item 4 |
| F5 | Dashboard card with the ASCII portrait | PRD What Is Built, item 5 |
| F6 | Themes | PRD What Is Built, item 6 |
| F7 | Self-hosting with a token pool and an optional username allowlist | PRD What Is Built, item 7 |
| F8 | Caching, token rotation, and error cards | PRD What Is Built, item 8 |
| F9 | The ASCII and terminal styles | PRD What Is Built, item 9 |

### 2.3 User Characteristics

| Group | Access | Familiarity |
| :- | :- | :- |
| Profile owners | Anonymous, read-only image requests | Know Markdown and GitHub. Read only the README |
| Self-hosters | Their own deployment and its environment settings | Know how to create a GitHub token and use a hosting dashboard |
| Contributors | Pull requests | Know Python and Git |
| Owner | Approves requirements and merges | Knows the whole system |

### 2.4 Constraints

The external limits are listed in the PRD's Constraints section. Three of them shape the requirements below directly:

- GitHub's image proxy displays only HTTP 200 images and loads nothing external, so error cards are HTTP 200 and the font travels inside the SVG.
- Each token has an hourly API budget, so responses are cached and tokens are pooled.
- Hosting runs short-lived functions with no persistent storage, so every cache is optional and loss-tolerant.

### 2.5 Assumptions and Dependencies

- GitHub's GraphQL API and avatar host are reachable. When they are not, every uncached request returns an error card, per FR-ERR-05.
- At least one valid PAT is configured. Without one, the service refuses to start, per FR-TOKEN-01.
- GitHub keeps the fields this service reads. A removed field breaks the cards that use it until the query is changed.
- The hosting cache honours `s-maxage` and `stale-while-revalidate`.

## 3. Specific Requirements

### 3.1 Functional Requirements

Priority is `Must` or `Should`. A release is not done while any `Must` row is unmet.

#### Common Parameters

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-PARAM-01 | Every card route requires `username`, which must match GitHub's login pattern: 1 to 39 letters, digits, or single hyphens, not starting or ending with a hyphen. Any other value returns the `invalid_param` error card | Must | <code style="color: green">Done</code> |
| FR-PARAM-02 | Every card route accepts `theme`, one of `dark`, `light`, `auto`, `dracula`, `gruvbox`, or `matrix`, defaulting to `dark`. Any other value returns the `invalid_param` error card listing the accepted values | Must | <code style="color: green">Done</code> |
| FR-PARAM-03 | Every card route accepts `cache_seconds`, clamped to that route's minimum and maximum TTL from FR-CACHE-02 | Must | <code style="color: green">Done</code> |
| FR-PARAM-04 | A parameter a route does not define, or a value outside its range or list, returns the `invalid_param` error card naming the parameter | Must | <code style="color: green">Done</code> |
| FR-PARAM-05 | A list parameter takes comma-separated values, trimmed and compared without regard to case | Must | <code style="color: green">Done</code> |

#### Stats Card

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-STATS-01 | `/api/stats` returns a card whose top border carries the title `<login>@github` | Must | <code style="color: green">Done</code> |
| FR-STATS-02 | The card shows the display name, or the login when the display name is empty | Must | <code style="color: green">Done</code> |
| FR-STATS-03 | The card shows the rank level and percentile from the rank formula in PLAN, with all-time commits as the commit input | Must | <code style="color: red">Removed</code> |
| FR-STATS-04 | The card shows stars on owned repositories, commits in the current calendar year, commits in total, pull requests, issues opened, repositories contributed to, followers, and owned repositories, each as a `key: ..... value` row with the value aligned to the right edge | Must | <code style="color: green">Done</code> |
| FR-STATS-05 | Commit counts add the private contribution count GitHub reports, which is non-zero only when the user shows private contributions on their profile | Must | <code style="color: green">Done</code> |
| FR-STATS-06 | `hide` removes the named rows, from `stars`, `commits`, `prs`, `issues`, `contribs`, `followers`, `repos`, and `rank` | Should | <code style="color: green">Done</code> |
| FR-STATS-07 | A count below 10,000 shows with a thousands separator, such as `2,116`. A larger count shows with one decimal and a `k` or `M` suffix, such as `12.3k` | Must | <code style="color: green">Done</code> |
| FR-STATS-08 | The card's rank is the officer rank of the average category grade, rounded down, with its pay grade, such as `O-6 Colonel` | Must | <code style="color: green">Done</code> |

#### Trophy Showcase, Removed

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-TROPHY-01 | `/api/trophies` returns a grid of trophy tiles, one for each of Stars, Commits, Followers, Issues, PullRequest, Repositories, Reviews, and Experience | Must | <code style="color: red">Removed</code> |
| FR-TROPHY-02 | A category's tier is the highest tier whose threshold its score reaches, using the threshold table in PLAN. A score below the `C` threshold shows tier `?` | Must | <code style="color: red">Removed</code> |
| FR-TROPHY-03 | Each tile shows an ASCII cup carrying the tier, the category name, the score, and a bar showing progress from the current tier's threshold to the next. An `SSS` tile shows a full bar | Must | <code style="color: red">Removed</code> |
| FR-TROPHY-04 | Secret trophies (MultiLanguage, AllSuperRank, AncientUser, LongTimeUser, Organizations, OGUser, and Joined2020) appear only when earned, after the eight categories | Should | <code style="color: red">Removed</code> |
| FR-TROPHY-05 | `columns` sets the tiles per row, from 1 to 8, defaulting to 4 | Must | <code style="color: red">Removed</code> |
| FR-TROPHY-06 | `hide` removes the named categories | Should | <code style="color: red">Removed</code> |
| FR-TROPHY-07 | The eight category tiles are ordered by tier, highest first, with ties kept in category order | Must | <code style="color: red">Removed</code> |
| FR-TROPHY-08 | `design=badge` draws each category as the U.S. Army officer rank its score reaches, from O-1 Second Lieutenant to General of the Army, with that rank's official insignia, title, and pay grade, per the ladder in PLAN. A secret trophy is a medal | Should | <code style="color: red">Removed</code> |

#### Rank Badges

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-BADGE-01 | `/api/badges` returns one badge for each of Stars, Commits, Followers, Issues, Pull Requests, Repositories, Reviews, and Experience, highest grade first, with ties in that order | Must | <code style="color: green">Done</code> |
| FR-BADGE-02 | A category's grade is the highest step of its ladder in PLAN that its score reaches, from O-1 Second Lieutenant, which needs nothing, to General of the Army | Must | <code style="color: green">Done</code> |
| FR-BADGE-03 | Each badge shows the grade's official insignia as pixel art, the category, the pay grade and title, the score, and a bar showing progress to the next grade | Must | <code style="color: green">Done</code> |
| FR-BADGE-04 | Decorations follow the badges when earned: the Medal of Honor for any category at General of the Army, the Distinguished Service Medal for every category at Major or above, and the Service Ribbon for an account five years old or more | Should | <code style="color: green">Done</code> |
| FR-BADGE-05 | `columns` sets the badges per row, from 1 to 8, defaulting to 3, and a short last row sits in the middle | Must | <code style="color: green">Done</code> |
| FR-BADGE-06 | `hide` removes the named categories and decorations | Should | <code style="color: green">Done</code> |

#### Languages Card

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-LANG-01 | `/api/top-langs` sums language bytes over the user's owned, non-fork repositories that the service reads, and shows each language's share of that total with one decimal | Must | <code style="color: green">Done</code> |
| FR-LANG-02 | Each language row shows the name, an ASCII bar whose filled length is proportional to the share at one-eighth-cell precision, and the percentage | Must | <code style="color: green">Done</code> |
| FR-LANG-03 | A bar's filled part uses the language's GitHub colour when it is a valid six-digit hex colour, and the theme's accent colour otherwise | Must | <code style="color: green">Done</code> |
| FR-LANG-04 | `langs_count` sets how many languages are listed, from 1 to 20, defaulting to 8. When more languages exist, a final row reads `+[n] more` with their combined share | Must | <code style="color: green">Done</code> |
| FR-LANG-05 | Shares are computed over all languages, so the listed rows and the `+[n] more` row add up to 100% within rounding | Must | <code style="color: green">Done</code> |
| FR-LANG-06 | `hide` removes the named languages before shares are computed, and `exclude_repo` removes the named repositories before bytes are summed | Should | <code style="color: green">Done</code> |
| FR-LANG-07 | A user with no language data gets a card that says so, not an error card | Must | <code style="color: green">Done</code> |
| FR-LANG-08 | `layout=pie` draws the same shares as a pie chart from twelve o'clock clockwise, with a legend: a pixel pie, in both styles | Should | <code style="color: green">Done</code> |

#### Repositories Card

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-REPO-01 | `/api/top-repos` lists the user's owned, non-fork repositories, sorted by stars, or by the latest push with `sort=pushed`. `count` sets how many, from 1 to 10, defaulting to 4 | Must | <code style="color: green">Done</code> |
| FR-REPO-02 | `repos` names the repositories to show, in the given order, in place of the sorted list. A name that does not exist under the user returns the `repo_not_found` error card naming it | Should | <code style="color: green">Done</code> |
| FR-REPO-03 | `/api/pin` with `repo` returns a card for that one repository, under the same rules as FR-REPO-02 | Must | <code style="color: green">Done</code> |
| FR-REPO-04 | Each repository box shows the name, the description wrapped to at most two lines and cut with `...`, the primary language, the star count, and the fork count | Must | <code style="color: green">Done</code> |
| FR-REPO-05 | An archived repository is labelled `archived` | Should | <code style="color: green">Done</code> |

#### Dashboard Card

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-DASH-01 | `/api/card` combines the stats, trophies, languages, and repositories sections in one card, in that order | Must | <code style="color: red">Removed</code> |
| FR-DASH-02 | `sections` selects and orders the sections shown | Should | <code style="color: green">Done</code> |
| FR-DASH-03 | By default the stats section sits beside an ASCII portrait drawn from the user's GitHub avatar, and `avatar=false` removes it | Should | <code style="color: green">Done</code> |
| FR-DASH-04 | When the avatar cannot be fetched, the dashboard renders without the portrait instead of failing | Must | <code style="color: green">Done</code> |
| FR-DASH-05 | The dashboard accepts the section parameters of FR-STATS-06, FR-BADGE-05, FR-LANG-04, and FR-REPO-01 | Should | <code style="color: green">Done</code> |
| FR-DASH-06 | The dashboard accepts `design` and `layout`, as FR-TROPHY-08 and FR-LANG-08 define them | Should | <code style="color: red">Removed</code> |
| FR-DASH-07 | The badge grid sits in the middle of the dashboard's width | Must | <code style="color: green">Done</code> |
| FR-DASH-08 | The dashboard accepts `layout`, as FR-LANG-08 defines it | Should | <code style="color: green">Done</code> |
| FR-DASH-09 | `/api/card` combines the stats, badges, languages, and repositories sections in one card, in that order | Must | <code style="color: green">Done</code> |

#### Themes

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-THEME-01 | Each theme defines background, border, text, key, value, muted, accent, positive, and negative colours, plus one colour per tier group: the S tiers, the A tiers, `B`, `C` and `?`, and `SECRET` | Must | <code style="color: red">Removed</code> |
| FR-THEME-02 | `dark` is the default and uses the palette in PLAN | Must | <code style="color: green">Done</code> |
| FR-THEME-03 | `auto` renders the light colours when the viewer's browser prefers a light scheme, and the dark colours otherwise | Must | <code style="color: green">Done</code> |
| FR-THEME-04 | Each theme defines background, border, text, key, value, muted, accent, positive, and negative colours, plus the gold and silver of the insignia | Must | <code style="color: green">Done</code> |

#### Styles

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-STYLE-01 | Every card route accepts `style`, one of `ascii`, `terminal`, or `github`, defaulting to `ascii` | Must | <code style="color: red">Removed</code> |
| FR-STYLE-02 | `terminal` draws the ASCII card inside a terminal window: a title bar with three buttons and the window title, the command at a prompt above the card, and a prompt with a cursor below it | Should | <code style="color: green">Done</code> |
| FR-STYLE-03 | `github` draws a graphical card from the same data: icons beside each count, a rank ring, trophy and badge panels, bars or a pie, and repository panels, in the theme's colours | Should | <code style="color: red">Removed</code> |
| FR-STYLE-04 | An error card follows `style=github` when the request asks for it | Should | <code style="color: red">Removed</code> |
| FR-STYLE-05 | Every card route accepts `style`, `ascii` or `terminal`, defaulting to `ascii` | Must | <code style="color: green">Done</code> |

#### Caching

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-CACHE-01 | A data card is served with `Cache-Control: public, max-age=T, s-maxage=T, stale-while-revalidate=86400`, where `T` is the route's TTL after FR-PARAM-03 | Must | <code style="color: green">Done</code> |
| FR-CACHE-02 | The default TTLs, with their clamps: stats, badges, and dashboard 1 day (12 hours to 2 days); languages 6 days (2 to 10 days); repositories 2 days (1 to 10 days); pin 10 days (1 to 10 days) | Must | <code style="color: green">Done</code> |
| FR-CACHE-03 | Every card carries an `ETag`. A request whose `If-None-Match` matches it receives HTTP 304 with no body | Must | <code style="color: green">Done</code> |
| FR-CACHE-04 | The `CACHE_SECONDS` setting, when present, replaces every TTL, and `0` sends `Cache-Control: no-store` | Should | <code style="color: green">Done</code> |
| FR-CACHE-05 | Within one running instance, GitHub data for one username is fetched at most once every 10 minutes, and concurrent requests for it share one fetch | Should | <code style="color: green">Done</code> |

#### Token Pool

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-TOKEN-01 | The service reads every `PAT_<n>` setting into the token pool, and refuses to start when there is none | Must | <code style="color: green">Done</code> |
| FR-TOKEN-02 | Each GitHub request starts at the next token in turn and tries each token at most once | Must | <code style="color: green">Done</code> |
| FR-TOKEN-03 | The service moves to the next token when GitHub reports a rate limit, rejects the token's credentials, or reports the token's account as suspended | Must | <code style="color: green">Done</code> |
| FR-TOKEN-04 | A rate-limited token is skipped until the reset time GitHub reported for it | Should | <code style="color: green">Done</code> |
| FR-TOKEN-05 | A user-not-found answer or a network failure does not move to the next token | Must | <code style="color: green">Done</code> |
| FR-TOKEN-06 | When every token fails, the request returns the `rate_limited` error card | Must | <code style="color: green">Done</code> |

#### Errors

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-ERR-01 | Every failure returns an SVG error card with HTTP 200, stating the problem on one line and what to do on a second | Must | <code style="color: green">Done</code> |
| FR-ERR-02 | An error response carries `X-Card-Error` with one of `invalid_param`, `user_not_found`, `repo_not_found`, `forbidden`, `rate_limited`, `upstream`, or `internal` | Must | <code style="color: green">Done</code> |
| FR-ERR-03 | An error card is served with `Cache-Control: public, max-age=600, s-maxage=600` | Must | <code style="color: green">Done</code> |
| FR-ERR-04 | An unexpected failure is logged with its stack trace and returns the `internal` error card, which shows no internal detail | Must | <code style="color: green">Done</code> |
| FR-ERR-05 | When GitHub cannot be read, the service returns an error card. It never renders a data card with missing or invented numbers | Must | <code style="color: green">Done</code> |

#### Health and Access

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-HEALTH-01 | `GET /health` returns HTTP 200 with `{"status": "ok"}` and `Cache-Control: no-store`, without calling GitHub | Must | <code style="color: green">Done</code> |
| FR-ACCESS-01 | When the `ALLOWED_USERNAMES` setting lists usernames, any other username returns the `forbidden` error card | Should | <code style="color: green">Done</code> |

### 3.2 Non-Functional Requirements

| Code | Category | Requirement | How it is checked |
| :- | :- | :- | :- |
| NFR-PERF-01 | Performance | A card served from the edge cache arrives in under 300 ms at p95 | 20 timed requests for one cached URL on the deployed service |
| NFR-PERF-02 | Performance | An uncached card arrives in under 3 s at p95 | 20 timed requests with distinct usernames on a preview deployment |
| NFR-ALIGN-01 | Layout | Every row of every card has the same cell count | A test renders every card from fixtures and compares row widths |
| NFR-ALIGN-02 | Layout | Every fixed character a card can draw exists in the embedded font, and the cell and line constants match the font's metrics | A test reads the font file |
| NFR-ALIGN-03 | Layout | Box borders join without gaps or overlaps in current Chrome, Firefox, and Edge | A visual check on a preview deployment, recorded on the pull request |
| NFR-ALIGN-04 | Layout | Every pixel of the pixel art lands on whole screen pixels, and a cell holding two colours draws both | A test reads every pixel's position and size from the rendered SVG |
| NFR-SEC-01 | Security | Every text value and attribute that comes from GitHub or the request is XML-escaped | A test renders a description holding `<`, `>`, `&`, `"`, and `'`, then parses the SVG |
| NFR-SEC-02 | Security | A PAT never appears in a response or a log line | A test searches the responses and captured logs for the configured test token |
| NFR-SEC-03 | Security | A card response carries `Content-Security-Policy` with a hash of its style block and no `unsafe-inline`, and `X-Content-Type-Options: nosniff` | A test recomputes the hash from the body |
| NFR-SEC-04 | Security | Every outbound request has a timeout, and the avatar is fetched only from GitHub's avatar host and only up to 1 MB | A code review, and a test with an oversized avatar |
| NFR-SIZE-01 | Size | A dashboard card is under 80 KB, font included | A test measures the card rendered from the fixture |
| NFR-A11Y-01 | Accessibility | Every card has `role="img"`, a `<title>`, and a `<desc>` stating its numbers in words | A test parses the SVG |
| NFR-REL-01 | Reliability | Losing an instance loses nothing but cache, because the service writes no file and holds no database | A code review of every write path |

### 3.3 External Interfaces

#### 3.3.1 User Interface

Every card is an SVG image of a monospace text grid. Each wireframe below is drawn with its real border characters, and `[n]` marks a value.

Stats card, `/api/stats`:

```text
╭─ [login]@github ─────────────────────────────────────╮
│ Name: ....................................... [name] │
│ Rank: ........................... O-[n] [rank title] │
│ - Stats ──────────────────────────────────────────── │
│ Stars: ......................................... [n] │
│ Commits ([year]): .............................. [n] │
│ Commits (total): ............................... [n] │
│ Pull requests: ................................. [n] │
│ Issues: ........................................ [n] │
│ Contributed to: ................................ [n] │
│ Followers: ..................................... [n] │
│ Repositories: .................................. [n] │
╰──────────────────────────────────────────────────────╯
```

Languages card, `/api/top-langs`:

```text
╭─ Most used languages ────────────────────────────╮
│ [language]    ███████████████▌░░░░░░░  [n.n]%    │
│ [language]    ████████░░░░░░░░░░░░░░░  [n.n]%    │
│ [language]    ███▎░░░░░░░░░░░░░░░░░░░  [n.n]%    │
│ +[n] more     █░░░░░░░░░░░░░░░░░░░░░░  [n.n]%    │
╰──────────────────────────────────────────────────╯
```

Languages card, empty state:

```text
╭─ Most used languages ────────────────────────────╮
│ no language data in the owned repositories read  │
╰──────────────────────────────────────────────────╯
```

One repository box, `/api/top-repos` and `/api/pin`, with `[star]` and `[fork]` standing for the two count glyphs:

```text
┌─ [repository] ────────────────── [star] [n]  [fork] [n] ─┐
│ [description, line 1]                                    │
│ [description, line 2]...                                 │
│ [language]  [archived]                                   │
└──────────────────────────────────────────────────────────┘
```

Dashboard card, `/api/card`, with the portrait drawn from the avatar:

```text
╭─ [login]@github ─────────────────────────────────────────────────────────╮
│      .:-==++==-:.        Name: .................................. [name] │
│    :=*##%%%%%%##*=:      Rank: ...................... O-[n] [rank title] │
│   -*%%%%%%%%%%%%%%*-     - Stats ─────────────────────────────────────── │
│   +%%%#*+====+*#%%%+     Stars: .................................... [n] │
│   *%%*-.      .-*%%*     Commits (total): .......................... [n] │
│   =%#=  [portrait] #=    Pull requests: ............................ [n] │
│   .*%+:        :+%*.     Followers: ................................ [n] │
│     -*%#*+==+*#%*-                                                       │
│ - Rank badges ────────────────────────────────────────────────────────── │
│ [rank badges, as in /api/badges]                                         │
│ - Languages ──────────────────────────────────────────────────────────── │
│ [language rows, as in /api/top-langs]                                    │
│ - Repositories ───────────────────────────────────────────────────────── │
│ [repository boxes, as in /api/top-repos]                                 │
╰──────────────────────────────────────────────────────────────────────────╯
```

Rank badges, `/api/badges`, two of the tiles:

```text
┌───────────────────────┐ ┌───────────────────────┐
│                       │ │                       │
│       [insignia]      │ │       [insignia]      │
│                       │ │                       │
│       [category]      │ │       [category]      │
│   O-[n] [rank title]  │ │   O-[n] [rank title]  │
│ [n]    ▕██████░░░░░░▏ │ │ [n]    ▕██████░░░░░░▏ │
└───────────────────────┘ └───────────────────────┘
```

Languages card, `layout=pie`:

```text
╭─ Most used languages ────────────────────────────╮
│    ▄▄███▄▄       ● [language]       [n.n]%       │
│   ████████       ● [language]       [n.n]%       │
│   ████████       ● [language]       [n.n]%       │
│    ▀▀███▀▀       ● +[n] more        [n.n]%       │
╰──────────────────────────────────────────────────╯
```

Terminal style, `style=terminal`, with the title bar's three buttons as `( )`:

```text
( ) ( ) ( )             [login]@github: ~               
                                                        
[login]@github:~$ github-stats stats                    
[the card]                                              
                                                        
[login]@github:~$ █                                     
```

Error card, any route:

```text
╭─ github-profile-stats ───────────────────────────────╮
│ error: user "[login]" was not found                  │
│ hint: check the spelling of the username             │
╰──────────────────────────────────────────────────────╯
```

#### 3.3.2 Hardware and Software Interface

| Component | Interface |
| :- | :- |
| Runtime | Python 3.13 on Vercel Functions, with a 10 s maximum duration |
| GitHub API | GitHub GraphQL API at `https://api.github.com/graphql` |
| Avatar host | `https://avatars.githubusercontent.com`, PNG or JPEG up to 1 MB |
| Clients | GitHub's image proxy, and current desktop and mobile browsers |
| Storage | None |

#### 3.3.3 Communication Interface

| Pair | Protocol | Format | Authentication |
| :- | :- | :- | :- |
| Client and the service | HTTPS `GET` | Query string in. `image/svg+xml; charset=utf-8` out, and JSON from `/health` | None. Card routes are public by design |
| Edge cache and the service | HTTPS | Forwards the request. Caches by full URL, per `Cache-Control` | None |
| The service and GitHub's API | HTTPS `POST` | GraphQL JSON | `Authorization: bearer` with one PAT from the pool |
| The service and the avatar host | HTTPS `GET` | PNG or JPEG | None |

### 3.4 Acceptance Criteria

- [x] FR-PARAM-01 and FR-PARAM-04: an invalid username and an unknown parameter each return the `invalid_param` error card, in an API test.
- [x] FR-STATS-01 to FR-STATS-04: the stats card rendered from the fixture shows every row with the fixture's values, in an API test.
- [x] FR-STATS-08: the overall rank is the average grade rounded down, in a scoring test.
- [x] FR-BADGE-02: each step of every ladder in PLAN reaches its grade, and just below it the grade underneath, in a scoring test.
- [x] FR-BADGE-04: each decoration is awarded by its own rule, in a scoring test.
- [x] NFR-ALIGN-04: every pixel of the badges lands on whole screen pixels, in a render test.
- [x] FR-LANG-05: the listed shares and the `+[n] more` row add up to 100% within 0.1, in a scoring test.
- [x] FR-REPO-03: the pin card renders for a fixture repository, and a missing repository returns `repo_not_found`, in an API test.
- [x] FR-DASH-04: the dashboard renders without the portrait when the avatar request fails, in an API test.
- [x] FR-THEME-03: an `auto` card contains a `prefers-color-scheme: light` rule, in a render test.
- [x] FR-CACHE-01 and FR-CACHE-03: the headers are present, and a matching `If-None-Match` returns 304, in an API test.
- [x] FR-TOKEN-03 and FR-TOKEN-06: a rate-limited `PAT_1` falls through to `PAT_2`, and an all-limited pool returns `rate_limited`, in an API test.
- [x] FR-ERR-01 to FR-ERR-03: every error card is HTTP 200, with `X-Card-Error` and a 600 s cache, in an API test.
- [x] FR-HEALTH-01: `/health` answers without a GitHub request, in an API test.
- [x] NFR-ALIGN-01, NFR-ALIGN-02, NFR-SEC-01 to NFR-SEC-03, NFR-SIZE-01, and NFR-A11Y-01: their tests pass in the test suite.
- [ ] NFR-ALIGN-03, NFR-PERF-01, and NFR-PERF-02: measured on the preview deployment and recorded on the release pull request.
