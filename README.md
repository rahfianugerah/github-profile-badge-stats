# GitHub Profile Stats

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.165-009688?logo=fastapi&logoColor=white)
![pytest](https://img.shields.io/badge/pytest-9.2-0A9EDC?logo=pytest&logoColor=white)
![Vercel](https://img.shields.io/badge/Vercel-Functions-000000?logo=vercel&logoColor=white)
![Status](https://img.shields.io/badge/Status-WIP-D29922)
![License](https://img.shields.io/badge/License-MIT-750014)

Terminal-style ASCII cards for a GitHub profile README, served as SVG from one image link. **Pass a username and nothing else**: no token, no workflow file, no script to maintain.

It exists because a profile that reads like a terminal today means writing, scheduling, and feeding a token to a personal script whose numbers go stale between runs.

![The dashboard card](docs/examples/card.svg)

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

Every card is a Markdown image. Replace the host with your deployment and `YOUR-USERNAME` with a GitHub login.

```markdown
![GitHub stats](https://YOUR-DEPLOYMENT.vercel.app/api/stats?username=YOUR-USERNAME)
```

Every card route takes the same three parameters:

| Parameter | Default | Values |
| :- | :- | :- |
| `username` | Required | A GitHub login, 1 to 39 letters, digits, or single hyphens |
| `theme` | `dark` | `dark`, `light`, `auto`, `dracula`, `gruvbox`, `matrix` |
| `cache_seconds` | Per card | How long caches may keep the card, clamped to the card's range |

A parameter a card does not define, or a value outside its range, returns an error card that names it.

### Stats

![Stats card](docs/examples/stats.svg)

```markdown
![GitHub stats](https://YOUR-DEPLOYMENT.vercel.app/api/stats?username=YOUR-USERNAME)
```

| Parameter | Default | Values |
| :- | :- | :- |
| `hide` | None | Any of `stars`, `commits`, `prs`, `issues`, `contribs`, `followers`, `repos`, `rank`, comma-separated |

The rank is a percentile across commits, pull requests, issues, reviews, stars, and followers, from `S` down to `C`. Commits are counted per calendar year since the account was created.

### Trophies

![Trophies card](docs/examples/trophies.svg)

```markdown
![GitHub trophies](https://YOUR-DEPLOYMENT.vercel.app/api/trophies?username=YOUR-USERNAME&columns=4)
```

| Parameter | Default | Values |
| :- | :- | :- |
| `columns` | `4` | `1` to `8` tiles per row |
| `hide` | None | Category names, such as `reviews,experience` |

Eight categories rank from `C` to `SSS`: Stars, Commits, Followers, Issues, PullRequest, Repositories, Reviews, and Experience. Each tile's bar is the progress towards the next tier. Secret trophies appear after them, only once earned.

### Languages

![Languages card](docs/examples/top-langs.svg)

```markdown
![Top languages](https://YOUR-DEPLOYMENT.vercel.app/api/top-langs?username=YOUR-USERNAME)
```

| Parameter | Default | Values |
| :- | :- | :- |
| `langs_count` | `8` | `1` to `20` languages listed |
| `hide` | None | Language names to leave out, such as `html,jupyter notebook` |
| `exclude_repo` | None | Repository names whose code is not counted |

Each bar is that language's share of every byte in your own repositories, forks excluded. Languages past `langs_count` fold into a `+[n] more` row, so the rows always add up to 100%.

### Repositories

![Repositories card](docs/examples/top-repos.svg)

```markdown
![Top repositories](https://YOUR-DEPLOYMENT.vercel.app/api/top-repos?username=YOUR-USERNAME&count=4)
![One repository](https://YOUR-DEPLOYMENT.vercel.app/api/pin?username=YOUR-USERNAME&repo=REPOSITORY)
```

| Parameter | Card | Default | Values |
| :- | :- | :- | :- |
| `count` | `/api/top-repos` | `4` | `1` to `10` repositories |
| `sort` | `/api/top-repos` | `stars` | `stars`, or `pushed` for the latest activity |
| `repos` | `/api/top-repos` | None | Up to 10 repository names, shown in the given order |
| `repo` | `/api/pin` | Required | One repository name |

`*` marks the star count and `Y` the fork count.

### Dashboard

The image at the top of this page. It combines every card, with your avatar drawn as an ASCII portrait.

```markdown
![GitHub dashboard](https://YOUR-DEPLOYMENT.vercel.app/api/card?username=YOUR-USERNAME)
```

| Parameter | Default | Values |
| :- | :- | :- |
| `sections` | `stats,trophies,langs,repos` | Which sections, in which order |
| `avatar` | `true` | `false` removes the portrait |
| `hide`, `columns`, `langs_count`, `count` | As above | Passed to the stats, trophies, languages, and repositories sections |

### Themes

| `dark` | `light` | `dracula` |
| :- | :- | :- |
| ![dark](docs/examples/stats-dark.svg) | ![light](docs/examples/stats-light.svg) | ![dracula](docs/examples/stats-dracula.svg) |

| `gruvbox` | `matrix` | `auto` |
| :- | :- | :- |
| ![gruvbox](docs/examples/stats-gruvbox.svg) | ![matrix](docs/examples/stats-matrix.svg) | ![auto](docs/examples/stats-auto.svg) |

`auto` follows the viewer's system preference. To follow the theme chosen in GitHub's own settings instead, use a `<picture>` element, which GitHub matches against that setting:

```html
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://YOUR-DEPLOYMENT.vercel.app/api/stats?username=YOUR-USERNAME&theme=dark">
  <img alt="GitHub stats" src="https://YOUR-DEPLOYMENT.vercel.app/api/stats?username=YOUR-USERNAME&theme=light">
</picture>
```

### When Something Goes Wrong

![Error card](docs/examples/error.svg)

A failure still returns an image, because GitHub shows any other answer as a broken image. The card says what went wrong and what to do, and the `X-Card-Error` response header carries the cause: `invalid_param`, `user_not_found`, `repo_not_found`, `forbidden`, `rate_limited`, `upstream`, or `internal`. An error card is cached for 10 minutes, so a fixed problem clears on its own.

## Configuration

Every setting the service reads. Names only; real values live in `.env` locally and in the Vercel project settings when deployed.

| Variable | Required | Description |
| :- | :- | :- |
| `PAT_1` | Yes | A GitHub personal access token with no scopes |
| `PAT_2` to `PAT_n` | No | More tokens. Each request starts at the next token in turn and moves on when one is rate limited |
| `CACHE_SECONDS` | No | Replaces every cache lifetime, in seconds. `0` disables caching, for development |
| `ALLOWED_USERNAMES` | No | Comma-separated usernames this instance serves. Empty serves everyone |

The default cache lifetimes are 1 day for the stats, trophies, and dashboard cards, 6 days for languages, 2 days for repositories, and 10 days for a pinned repository.

## Data

The service reads public GitHub data for the username in the request and writes nothing. **Nothing it fetches is stored**, beyond the caches in front of it.

| Item | Location | Notes |
| :- | :- | :- |
| GitHub data | Fetched per request | Held up to 10 minutes in an instance's memory, then by the edge cache for the card's lifetime |
| Tokens | `.env`, Vercel settings | Gitignored. Never logged and never rendered |
| Font | `app/font/` | Committed. A subset of JetBrains Mono, built by `scripts/subset_font.py` |
| Example cards | `docs/examples/` | Committed. Rendered from the test fixtures by `scripts/render_examples.py` |
| Test fixtures | `tests/data/` | Committed. A fictional user, `user-0001` |

## Project Structure

```text
api/index.py               Vercel entrypoint
app/main.py                routes, parameter validation, response headers
app/github.py              GitHub client: token rotation, caching, avatar fetch
app/scoring.py             rank, trophy tiers, language shares, repository order
app/cards.py               the card layouts
app/ascii.py               the character grid: rows, boxes, bars, portrait
app/svg.py                 grid to SVG with the embedded font
app/themes.py              colour palettes
app/settings.py            settings from the environment
app/font/                  the subset font and its licence
scripts/                   font subsetting and example rendering
tests/                     scoring, render, and API tests with a fake GitHub
docs/                      PRD, SRS, technical plan, example cards
```

## Development

```bash
pytest                                  # every test, against a fake GitHub
mypy app api scripts                    # strict type check
python scripts/render_examples.py       # refresh docs/examples/ after a visual change
```

The product intent is in [docs/PRD.md](docs/PRD.md), the numbered requirements in [docs/SRS.md](docs/SRS.md), and the design in [docs/PLAN.md](docs/PLAN.md). How to send a change is in [CONTRIBUTING.md](CONTRIBUTING.md). Work branches from `dev`; `main` is what production runs.

## Known Limitations

- **Only the 100 most-starred public repositories are read.** Stars and languages from the rest are not counted. Reading more pages would slow every uncached card.
- **Reviews cover the last year only.** That is the only window GitHub's API reports for them.
- **Private work counts only if you show it.** Private contributions appear when your profile shows them, and GitHub reports them across every contribution type, not only commits.
- **Numbers lag by up to the cache lifetime**, one day for the stats card by default.
- **`auto` follows the viewer's system, not GitHub's theme setting**, and it draws the portrait for a dark background. The `<picture>` snippet above avoids both.
- **Stars and forks are marked `*` and `Y`.** The embedded font has no star or fork glyph, and a glyph from the viewer's own font would break the column alignment.
- **Each instance caches on its own.** There is no shared cache, so a busy public instance can still run out of token budget and serve `rate_limited` cards.
- **Text outside the font, such as CJK or emoji in a description, uses the viewer's fallback font.** It stays inside its own column but may look uneven.
- **Box alignment has been checked in a Chromium browser only.** Firefox and Safari are still to be checked on a deployed instance.

## License

MIT, see [LICENSE](LICENSE). The rank formula is adapted from [github-readme-stats](https://github.com/anuraghazra/github-readme-stats) and the trophy thresholds from [github-profile-trophy](https://github.com/ryo-ma/github-profile-trophy), both MIT, whose notices are in [LICENSE](LICENSE). The embedded font is [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono), under the SIL Open Font License 1.1 in [app/font/OFL.txt](app/font/OFL.txt).
