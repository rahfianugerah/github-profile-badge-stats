# PRD: GitHub Profile Stats

![Status](https://img.shields.io/badge/Status-WIP-D29922)

GitHub Profile Stats draws a GitHub user's activity as terminal-style ASCII cards that drop into a profile README as one image link. It exists because a README that reads like a terminal today means writing, scheduling, and maintaining a personal script with a personal token. **Here the only input is a username.**

| Field | Value |
| :- | :- |
| Owner | rahfianugerah |
| Date | 19 November 2026 |
| Status | <code style="color: yellow">Draft</code> |
| Goal | Anyone can show their GitHub activity as terminal-style ASCII cards in a profile README, with nothing but their username |

## Table of Contents

1. [Problem](#problem)
2. [Users](#users)
3. [What Is Built](#what-is-built)
4. [What Is Not Built](#what-is-not-built)
5. [Success Measure](#success-measure)
6. [Constraints](#constraints)
7. [Data](#data)
8. [Open Questions](#open-questions)

## Problem

A profile README is the first thing a visitor to a GitHub profile sees. Developers who want it to read like a terminal session, in the style of a `neofetch` printout, have two options today, and neither works well.

- **Graphical stat card services do not match a terminal layout.** They render proportional fonts, icons, and rank rings, so a card sits beside monospace text like a screenshot from a different program.
- **Terminal-style profiles are personal scripts.** Each owner writes or forks a generator, schedules it in GitHub Actions, gives it a token, and commits a regenerated image. That costs an afternoon to set up, breaks when the script's dependencies move, and shows stale numbers between scheduled runs.
- **Shared public instances run out of API budget.** A popular card service serves thousands of READMEs from a small pool of tokens, so when GitHub's rate limit is reached, cards fail across every profile at once.

Nobody offers terminal-style cards as a service that needs only a username.

## Users

| Group | Who | How they use it |
| :- | :- | :- |
| Profile owners | GitHub users who maintain a profile README | Paste one Markdown image link per card and change the username. They know Markdown and GitHub, not this service |
| Self-hosters | People who deploy their own copy with their own tokens | Run a private instance for reliability, or restrict it to their own username |
| Contributors | Developers who send pull requests | Fix bugs, add themes, and improve layouts |

The owner, rahfianugerah, is the first daily user. The owner's own profile README is where every card is checked first.

## What Is Built

| # | Capability | What a user can do |
| :- | :- | :- |
| 1 | Stats card | Show their name, an overall rank, and the core counts: stars earned, commits this year and in total, pull requests, issues, repositories contributed to, followers, and repositories |
| 2 | Rank badges | Show each of stars, commits, followers, issues, pull requests, repositories, reviews, and account age as the U.S. Army officer rank it reaches, from Second Lieutenant to General of the Army, with that rank's insignia and progress to the next, plus decorations for three milestones |
| 3 | Languages card | Show their language share across their own repositories as progress bars or a pie chart, with exact percentages |
| 4 | Repositories card | Show their top repositories, or ones they name, each with its description, main language, stars, and forks, and pin a single repository as its own card |
| 5 | Dashboard card | Show all of the above in one terminal layout, with their avatar drawn as an ASCII portrait they can turn off |
| 6 | Themes | Pick a dark default, a light theme, an automatic theme that follows the viewer's light or dark preference, or one of a few terminal palettes |
| 7 | Self-hosting | Deploy their own copy in one step with their own tokens, optionally limited to the usernames they choose |
| 8 | Cards that stay up | Keep their cards showing under public load, because repeated requests are served from cache and the work is spread across several tokens |
| 9 | Two styles | Show any card as ASCII text, or inside a terminal window |

## What Is Not Built

| Left out | Why |
| :- | :- |
| Graphical cards in the manner of other card services | This project's cards are its own design, in text and pixels. Icons, layouts, trophies, and formulas from other card services are not used |
| A web page or a card builder | The product is the image link. A builder is a second product to maintain, and the README documents every option instead |
| Lines-of-code statistics | Counting lines needs every commit of every repository, which takes minutes and thousands of API calls per user. A card must answer in seconds |
| WakaTime, gist, and organization cards | Each is another data source and another card to maintain, and nobody has asked for them yet |
| A database or a shared cache | Nothing has to persist. The hosting cache absorbs repeated requests, and a store is one more thing to run and pay for |
| Large banner lettering | A one-line terminal prompt carries the name. Banner fonts widen a card past what a README displays |
| Animation | A terminal printout is static, and motion adds accessibility work for no information |
| Per-colour overrides | Themes cover the looks. Free colour input is one more thing to validate on every request |
| Languages other than English | The labels are short technical terms. Translation can follow when a contributor asks for it |
| PNG or other image formats | GitHub renders SVG directly, and SVG stays sharp at every size |
| A GitHub Action that writes cards into a repository | The hosted service exists to remove per-user automation. An Action mode can follow if self-hosters ask for one |

## Success Measure

- A first-time user embeds a working card by copying one snippet from the README and changing only the username, with no token and no workflow file.
- On github.com, every box border on every card lines up in current Chrome, Firefox, and Edge, and in Safari when a device is available.
- The owner's profile README shows no rate-limit error card over 30 consecutive days after launch.
- Response times meet the performance requirements in [SRS.md](SRS.md).

## Constraints

- **GitHub's API is the only data source, and it has a budget.** Each token gets 5,000 GraphQL points per hour plus secondary limits on bursts, and every uncached card spends from it.
- **GitHub shows README images through its own image proxy.** The proxy displays only images returned with HTTP 200, caches them on its own schedule, and an image it displays cannot load an external font or run a script. Everything a card needs has to be inside the image.
- **Hosting is Vercel serverless functions, chosen by the owner.** Every request is short-lived, nothing persists between requests, and the free tier limits function duration and invocations.
- **The repository is public and MIT-licensed.** Nothing private may enter it.

## Data

- **Read:** public GitHub data for the requested username. That is the login, display name, avatar image, account creation date, follower, organization, pull request, issue, and review counts, contribution counts per year, and the user's own repositories with their names, descriptions, stars, forks, and language byte counts.
- **Written:** nothing. The service keeps no database and writes no files.
- **Held temporarily:** responses in the hosting cache and in the memory of a running instance, from minutes to days, then dropped.
- **Personal data:** the display name and avatar are personal data the user published on GitHub. They are drawn only into the card requested for that username and never written to a log.
- **Tokens:** the GitHub tokens belong to whoever deploys an instance, and live only in that deployment's environment settings.

## Open Questions

| Question | Who decides |
| :- | :- |
| The contact address for Code of Conduct enforcement | rahfianugerah |
| The production domain of the public instance | rahfianugerah |
| Whether to read past each user's first 100 repositories, at the cost of slower uncached cards | rahfianugerah, after launch data |
