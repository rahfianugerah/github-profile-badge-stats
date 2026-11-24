# GitHub Profile Stats

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.165-009688?logo=fastapi&logoColor=white)
![pytest](https://img.shields.io/badge/pytest-9.2-0A9EDC?logo=pytest&logoColor=white)
![Vercel](https://img.shields.io/badge/Vercel-Functions-000000?logo=vercel&logoColor=white)
![Status](https://img.shields.io/badge/Status-WIP-D29922)
![License](https://img.shields.io/badge/License-MIT-750014)

Terminal-style ASCII cards for a GitHub profile README, served as SVG from one image link, with your activity ranked as U.S. Army officer insignia. **Pass a username and nothing else**: no token, no workflow file, no script to maintain.

It exists because a profile that reads like a terminal today means writing, scheduling, and feeding a token to a personal script whose numbers go stale between runs.

![The dashboard card](docs/example/dashboard.svg)

## Table of Contents

1. [Setup](#setup)
2. [Usage](#usage)
3. [Configuration](#configuration)
4. [Data](#data)
5. [Project Structure](#project-structure)
6. [Development](#development)
7. [Known Limitations](#known-limitations)
8. [License](#license)

## Setup

**To put cards on a profile, go straight to [Usage](#usage).** Nothing is installed on the reader's side. This section is for running an instance of your own, on Vercel or on your machine. The address of the public instance is <code style="color: yellow">Needs Confirmation</code>; the snippets below use `YOUR-DEPLOYMENT.vercel.app` in its place.

**1. Token.** Create a GitHub personal access token with no scopes: GitHub Settings > Developer settings > Personal access tokens. Every field the cards read is public, so the token needs no permission at all. More tokens, from other accounts, raise how many uncached cards an instance can serve per hour.

**2. Deploy to Vercel.** Import the repository as a new Vercel project, add the token as a Sensitive environment variable named `PAT_1`, and deploy. Vercel reads `vercel.json`, `.python-version`, `pyproject.toml`, and `uv.lock`, so there is no build setting to fill in. From the Vercel CLI:

```bash
vercel link
vercel env add PAT_1 production
vercel --prod
```

The one-click Deploy button needs the public repository URL, which is <code style="color: yellow">Needs Confirmation</code>.

**3. Run it locally.** A `.venv` on Python 3.13.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env               # then set PAT_1 by hand
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/api/stats?username=octocat` to see a card.

**The app refuses to start without a token.** It stops with `RuntimeError: No GitHub token configured: set PAT_1` when `PAT_1` is missing or still holds the `__fill__` placeholder from `.env.example`. That is deliberate: an instance with no token could only ever serve error cards.

## Usage

**Every card is one Markdown image: copy a snippet into your profile README, then replace `YOUR-DEPLOYMENT` with your Vercel domain and `YOUR-USERNAME` with your GitHub login.** Every image below is this app's own output, rendered for the fictional user `user-0001` by `scripts/render_examples.py`.

Every card comes in two styles, chosen with `style`: `ascii`, the default, or `terminal`, which draws the card inside a terminal window. Every card also takes `theme`. The parameter tables are at the end of this section.

### Dashboard

Every card in one, with your avatar drawn as an ASCII portrait. It is the card at the top of this page.

```markdown
![GitHub dashboard](https://YOUR-DEPLOYMENT.vercel.app/api/card?username=YOUR-USERNAME)
```

**With a pixel pie for languages:**

```markdown
![GitHub dashboard](https://YOUR-DEPLOYMENT.vercel.app/api/card?username=YOUR-USERNAME&layout=pie)
```

![Dashboard with a pixel pie](docs/example/dashboard-pie.svg)

**In a terminal window, with only the stats and languages:**

```markdown
![GitHub dashboard](https://YOUR-DEPLOYMENT.vercel.app/api/card?username=YOUR-USERNAME&style=terminal&sections=stats,langs)
```

![Terminal dashboard](docs/example/dashboard-terminal.svg)

### Stats

Your counts, and your overall rank: the officer rank of your average badge.

```markdown
![GitHub stats](https://YOUR-DEPLOYMENT.vercel.app/api/stats?username=YOUR-USERNAME)
```

![Stats card](docs/example/stats.svg)

**In a terminal window:**

```markdown
![GitHub stats](https://YOUR-DEPLOYMENT.vercel.app/api/stats?username=YOUR-USERNAME&style=terminal)
```

![Terminal stats card](docs/example/stats-terminal.svg)

### Rank Badges

Eight categories, each shown as the U.S. Army commissioned officer rank its score reaches, with the official insignia: Stars, Commits, Followers, Issues, Pull Requests, Repositories, Reviews, and Experience. Decorations you have earned follow the ranks.

```markdown
![GitHub rank badges](https://YOUR-DEPLOYMENT.vercel.app/api/badges?username=YOUR-USERNAME)
```

![Rank badges](docs/example/badges.svg)

**In a terminal window, with a few categories hidden:**

```markdown
![GitHub rank badges](https://YOUR-DEPLOYMENT.vercel.app/api/badges?username=YOUR-USERNAME&style=terminal&hide=followers,issues,reviews,repos,service)
```

![Terminal rank badges](docs/example/badges-terminal.svg)

**Every rank, with the Stars count that reaches it, and every decoration:**

![Every rank and decoration](docs/example/ranks.svg)

| Rank | Insignia | Stars | Commits | Followers | Issues, Pull Requests | Repositories | Reviews | Experience |
| :- | :- | :- | :- | :- | :- | :- | :- | :- |
| O-1 Second Lieutenant | One gold bar | 0 | 0 | 0 | 0 | 0 | 0 | 0 years |
| O-2 First Lieutenant | One silver bar | 1 | 10 | 1 | 1 | 1 | 1 | 1 |
| O-3 Captain | Two silver bars, joined | 10 | 50 | 10 | 10 | 5 | 5 | 2 |
| O-4 Major | A gold oak leaf | 25 | 100 | 25 | 25 | 10 | 10 | 3 |
| O-5 Lieutenant Colonel | A silver oak leaf | 50 | 250 | 50 | 50 | 20 | 25 | 4 |
| O-6 Colonel | A silver eagle | 100 | 500 | 100 | 100 | 30 | 50 | 5 |
| O-7 Brigadier General | One silver star | 250 | 1,000 | 250 | 250 | 40 | 100 | 7 |
| O-8 Major General | Two silver stars | 500 | 2,500 | 500 | 500 | 50 | 200 | 10 |
| O-9 Lieutenant General | Three silver stars | 1,000 | 5,000 | 1,000 | 1,000 | 75 | 300 | 12 |
| O-10 General | Four silver stars | 2,500 | 10,000 | 2,500 | 2,500 | 100 | 500 | 15 |
| General of the Army | Five silver stars in a pentagon | 10,000 | 25,000 | 10,000 | 5,000 | 200 | 1,000 | 18 |

Reviews count the last year only. Every other category counts all time.

| Decoration | Awarded for |
| :- | :- |
| Medal of Honor | Any category reaching General of the Army |
| Distinguished Service Medal | Every category at Major or above |
| Service Ribbon | An account five years old or more |

### Languages

Each language's share of every byte in your own repositories, forks excluded. Languages past `langs_count` fold into a `+[n] more` row, so the rows always add up to 100%.

```markdown
![Top languages](https://YOUR-DEPLOYMENT.vercel.app/api/top-langs?username=YOUR-USERNAME)
```

![Languages card](docs/example/langs.svg)

**As a pixel pie:**

```markdown
![Top languages](https://YOUR-DEPLOYMENT.vercel.app/api/top-langs?username=YOUR-USERNAME&layout=pie)
```

![Languages pixel pie](docs/example/langs-pie.svg)

### Repositories

Your top repositories by stars, or the ones you name.

```markdown
![Top repositories](https://YOUR-DEPLOYMENT.vercel.app/api/top-repos?username=YOUR-USERNAME&count=2)
```

![Repositories card](docs/example/repos.svg)

**One repository, pinned.** Replace `REPOSITORY` with its name.

```markdown
![Pinned repository](https://YOUR-DEPLOYMENT.vercel.app/api/pin?username=YOUR-USERNAME&repo=REPOSITORY)
```

![Pinned repository](docs/example/pin.svg)

### Themes

Add `theme` to any card, in either style. Swap `dark` for the theme you want:

```markdown
![GitHub stats](https://YOUR-DEPLOYMENT.vercel.app/api/stats?username=YOUR-USERNAME&theme=dark)
```

| `dark` | `light` |
| :- | :- |
| ![dark](docs/example/theme-dark.svg) | ![light](docs/example/theme-light.svg) |

| `dracula` | `gruvbox` |
| :- | :- |
| ![dracula](docs/example/theme-dracula.svg) | ![gruvbox](docs/example/theme-gruvbox.svg) |

| `matrix` | `auto` |
| :- | :- |
| ![matrix](docs/example/theme-matrix.svg) | ![auto](docs/example/theme-auto.svg) |

`auto` follows the viewer's system preference. To follow the theme chosen in GitHub's own settings instead, use a `<picture>` element, which GitHub matches against that setting:

```html
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://YOUR-DEPLOYMENT.vercel.app/api/stats?username=YOUR-USERNAME&theme=dark">
  <img alt="GitHub stats" src="https://YOUR-DEPLOYMENT.vercel.app/api/stats?username=YOUR-USERNAME&theme=light">
</picture>
```

### When Something Goes Wrong

A failure still returns an image, because GitHub shows any other answer as a broken image. The card says what went wrong and what to do, and the `X-Card-Error` response header carries the cause: `invalid_param`, `user_not_found`, `repo_not_found`, `forbidden`, `rate_limited`, `upstream`, or `internal`. An error card is cached for 10 minutes, so a fixed problem clears on its own.

![Error card](docs/example/error.svg)

### Every Parameter

Every card takes these:

| Parameter | Default | Values |
| :- | :- | :- |
| `username` | Required | A GitHub login, 1 to 39 letters, digits, or single hyphens |
| `style` | `ascii` | `ascii`, or `terminal` |
| `theme` | `dark` | `dark`, `light`, `auto`, `dracula`, `gruvbox`, `matrix` |
| `cache_seconds` | Per card | How long caches may keep the card, clamped to the card's range |

Each card adds its own:

| Card | Parameter | Default | Values |
| :- | :- | :- | :- |
| `/api/stats` | `hide` | None | Any of `stars`, `commits`, `prs`, `issues`, `contribs`, `followers`, `repos`, `rank` |
| `/api/badges` | `columns` | `3` | `1` to `8` badges per row |
| `/api/badges` | `hide` | None | Any of `stars`, `commits`, `followers`, `issues`, `prs`, `repos`, `reviews`, `experience`, and the decorations `honor`, `service`, `ribbon` |
| `/api/top-langs` | `layout` | `bars` | `bars`, or `pie` |
| `/api/top-langs` | `langs_count` | `8` | `1` to `20` languages listed |
| `/api/top-langs` | `hide` | None | Language names to leave out, such as `html,jupyter notebook` |
| `/api/top-langs` | `exclude_repo` | None | Repository names whose code is not counted |
| `/api/top-repos` | `count` | `4` | `1` to `10` repositories |
| `/api/top-repos` | `sort` | `stars` | `stars`, or `pushed` for the latest activity |
| `/api/top-repos` | `repos` | None | Up to 10 repository names, shown in the given order |
| `/api/pin` | `repo` | Required | One repository name |
| `/api/card` | `sections` | `stats,badges,langs,repos` | Which sections, in which order |
| `/api/card` | `avatar` | `true` | `false` removes the portrait |
| `/api/card` | `layout` | `bars` | As on the languages card |
| `/api/card` | `hide`, `columns`, `langs_count`, `count` | As above | Passed to the stats, badges, languages, and repositories sections |

Lists are comma-separated. A parameter a card does not define, or a value outside its range, returns an error card that names it.

## Configuration

Every setting the service reads. Names only; real values live in `.env` locally and in the Vercel project settings when deployed.

| Variable | Required | Description |
| :- | :- | :- |
| `PAT_1` | Yes | A GitHub personal access token with no scopes |
| `PAT_2` to `PAT_n` | No | More tokens. Each request starts at the next token in turn and moves on when one is rate limited |
| `CACHE_SECONDS` | No | Replaces every cache lifetime, in seconds. `0` disables caching, for development |
| `ALLOWED_USERNAMES` | No | Comma-separated usernames this instance serves. Empty serves everyone |

The default cache lifetimes are 1 day for the stats, badges, and dashboard cards, 6 days for languages, 2 days for repositories, and 10 days for a pinned repository.

## Data

The service reads public GitHub data for the username in the request and writes nothing. **Nothing it fetches is stored**, beyond the caches in front of it.

| Item | Location | Notes |
| :- | :- | :- |
| GitHub data | Fetched per request | Held up to 10 minutes in an instance's memory, then by the edge cache for the card's lifetime |
| Tokens | `.env`, Vercel settings | Gitignored. Never logged and never rendered |
| Font | `app/font/` | Committed. A subset of JetBrains Mono, built by `scripts/subset_font.py` |
| Example cards | `docs/example/` | Committed. This app's own cards, rendered from the test fixtures by `scripts/render_examples.py` |
| Test fixtures | `tests/data/` | Committed. A fictional user, `user-0001` |

## Project Structure

```text
api/index.py               Vercel entrypoint
app/main.py                routes, parameter validation, response headers
app/github.py              GitHub client: token rotation, caching, avatar fetch
app/scoring.py             officer grades, decorations, language shares, repository order
app/cards.py               the card layouts, the officer insignia, and the decorations
app/ascii.py               the character grid: rows, boxes, bars, pixels, portrait
app/svg.py                 grid to SVG with the embedded font
app/themes.py              colour palettes
app/settings.py            settings from the environment
app/font/                  the subset font and its licence
scripts/subset_font.py     builds the subset font
scripts/render_examples.py renders docs/example/ from the test fixtures
tests/                     scoring, render, and API tests with a fake GitHub
docs/                      PRD, SRS, technical plan
docs/example/              the example cards this README shows
```

## Development

```bash
pytest                                  # every test, against a fake GitHub
mypy app api scripts                    # strict type check
python scripts/render_examples.py       # refresh docs/example/ after a visual change
```

The product intent is in [docs/PRD.md](docs/PRD.md), the numbered requirements in [docs/SRS.md](docs/SRS.md), and the design in [docs/PLAN.md](docs/PLAN.md). How to send a change is in [CONTRIBUTING.md](CONTRIBUTING.md). Work branches from `dev`; `main` is what production runs.

## Known Limitations

- **Only the 100 most-starred public repositories are read.** Stars and languages from the rest are not counted. Reading more pages would slow every uncached card.
- **Reviews cover the last year only.** That is the only window GitHub's API reports for them.
- **Private work counts only if you show it.** Private contributions appear when your profile shows them, and GitHub reports them across every contribution type, not only commits.
- **Numbers lag by up to the cache lifetime**, one day for the stats card by default.
- **`auto` follows the viewer's system, not GitHub's theme setting**, and it draws the portrait for a dark background. The `<picture>` snippet above avoids both.
- **The two highest ranks are rare on purpose.** General and General of the Army need the top two steps of each ladder, such as 2,500 and 10,000 stars.
- **Each instance caches on its own.** There is no shared cache, so a busy public instance can still run out of token budget and serve `rate_limited` cards.
- **Text outside the font, such as CJK or emoji in a description, uses the viewer's fallback font.** It stays inside its own column but may look uneven.
- **Box alignment has been checked in a Chromium browser only.** Firefox and Safari are still to be checked on a deployed instance.

## License

MIT, see [LICENSE](LICENSE). The embedded font is [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono), under the SIL Open Font License 1.1 in [app/font/OFL.txt](app/font/OFL.txt).
