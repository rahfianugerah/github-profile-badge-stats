# Contributing to GitHub Profile Stats

Thank you for helping. This page covers how to set up, what a change must keep true, and how to describe it. **The one rule that matters most: every row of a card must have the same cell width**, because that is what keeps the borders straight in every reader's browser.

## Table of Contents

1. [Before You Start](#before-you-start)
2. [Setup](#setup)
3. [Layout Rules](#layout-rules)
4. [Tests](#tests)
5. [Commit Messages](#commit-messages)
6. [AI Assistance Is Welcome and Credited](#ai-assistance-is-welcome-and-credited)
7. [Pull Requests](#pull-requests)
8. [Code of Conduct](#code-of-conduct)

## Before You Start

- Read [docs/PRD.md](docs/PRD.md) for what the project is for, and its What Is Not Built section for what it deliberately leaves out.
- Find the requirement your change serves in [docs/SRS.md](docs/SRS.md). A new behaviour needs a new requirement row first, in the same pull request.
- Open an issue before a large change, so the direction is agreed before the work is done.
- Report a security problem privately, never in an issue, as [SECURITY.md](SECURITY.md) describes.

## Setup

The local setup is in the README's [Setup](README.md#setup), step 3. Use a `.venv` on Python 3.13, and use a token of your own in `.env`, never a shared one.

## Layout Rules

- **Every row of a card has the same cell count.** Build rows from the helpers in `app/ascii.py` and pad them; `tests/test_render.py` fails when a row is wider or narrower than the rest.
- **Draw only glyphs the embedded font has.** The font is a subset; a glyph outside it falls back to the reader's font and breaks the alignment. To add one, add its code point to `CHARSET` in `scripts/subset_font.py`, rebuild the font from the upstream JetBrains Mono file, and commit both.
- **Measure in cells, not characters.** Use `cells()` and `fit()`; a CJK character takes two cells and a combining mark none.
- **Never build markup by hand from GitHub data.** Text reaches the SVG only through `app/svg.py`, which escapes it.
- **Refresh the examples after a visual change** with `python scripts/render_examples.py`, and commit the changed files in `docs/example/`. They are the README's images, so a stale one shows the wrong card to every reader.
- **Never log or render a token.** Log the setting's name, such as `PAT_2`, and nothing else.

## Tests

```bash
pytest
mypy app api scripts
```

- Tests are plain `pytest` functions. GitHub is faked in `tests/fakes.py` through `httpx.MockTransport`; no test calls the real API.
- Fixture data lives in `tests/data/` under the fictional user `user-0001`. Never put a real person's profile in a fixture.
- A bug fix comes with the test that would have caught it.

## Commit Messages

Commits follow [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/), written in English, with every change explained in a list.

```text
fix(render): centre the last row of badges when it has fewer tiles

- Indent a short last row of the badge grid by half the missing width, so it sits in the middle,
  for FR-BADGE-05
```

- **Type:** `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, or `revert`, lowercase.
- **Scope:** optional, one lowercase noun naming the area: `api`, `render`, `github`, `scoring`, `cards`, `deploy`.
- **Description:** imperative, lowercase, no trailing period, about 72 characters.
- **Body:** required, a flat `-` list with one item per change, each saying what changed and why.
- **Requirement codes:** name the SRS codes the change satisfies, such as `FR-LANG-04`.
- **No emoji anywhere**, and no secret, token, or personal data.
- **One concern per commit.** A fix and a refactor are two commits.

## AI Assistance Is Welcome and Credited

You may use AI coding assistants. When one helped write a change, credit it with a `Co-Authored-By` trailer after the body:

```text
Co-Authored-By: <assistant name> <address>
```

**You remain accountable for every line**, exactly as for code you typed yourself: read it, test it, and be ready to explain it in review. A change nobody on the pull request can explain is not merged, whoever or whatever wrote it.

## Pull Requests

- Branch from `dev`, as `<type>/<description>` in kebab-case, such as `fix/badge-row-centring`, and open the pull request into `dev`. `dev` is promoted to `staging` and then `main`, which is production.
- Keep one concern per pull request.
- Describe it with three sections: **Summary** (what and why), **Changes** (one line per change), and **Test Plan** (the commands run and the requirement codes covered, as `- [x]` items).
- For a visual change, attach before and after renders of the affected cards.

## Code of Conduct

Everyone taking part follows the [Code of Conduct](CODE_OF_CONDUCT.md).
