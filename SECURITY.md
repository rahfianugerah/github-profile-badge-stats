# Security Policy

How to report a vulnerability in GitHub Profile Stats, and how the service holds the GitHub tokens it runs on. **Report privately; never open a public issue for a security problem**, because an issue is readable by everyone before a fix exists.

## Table of Contents

1. [Supported Versions](#supported-versions)
2. [Reporting a Vulnerability](#reporting-a-vulnerability)
3. [What Is in Scope](#what-is-in-scope)
4. [How Tokens Are Held](#how-tokens-are-held)
5. [Controls Already in Place](#controls-already-in-place)

## Supported Versions

| Version | Supported |
| :- | :- |
| The latest commit on `main` | <code style="color: green">Supported</code> |
| Any older commit or fork | <code style="color: red">Not Supported</code> |

## Reporting a Vulnerability

Use GitHub's private vulnerability reporting: open the repository's **Security** tab and choose **Report a vulnerability**. The report stays private between you and the maintainers until a fix is published.

Include:

- The affected route and the exact request URL, with any token removed
- What happens, and what you expected
- The smallest steps that reproduce it
- The impact as you understand it

Please give the maintainers a reasonable chance to release a fix before disclosing anything publicly. You will be credited in the advisory unless you ask not to be.

## What Is in Scope

- The code in this repository: the card routes, parameter validation, the SVG renderer, the GitHub client, and the token handling
- Anything that lets a request inject markup or script into a card, read a token, reach a host other than GitHub's API and avatar host, or exhaust an instance's tokens far faster than its cache allows

Out of scope:

- A self-hosted instance's own Vercel or GitHub account configuration
- Rate limiting by GitHub itself
- Reports from automated scanners with no demonstrated impact

## How Tokens Are Held

- **Tokens live only in environment settings**: a gitignored `.env` locally, and Sensitive environment variables in the Vercel project. None is ever committed; `.env.example` holds only placeholders.
- **A token is never logged and never rendered.** Logs name the setting, such as `PAT_2`, and the test suite checks that no token appears in any response or log line.
- **A token is only ever sent to `api.github.com`.** The avatar is fetched from `avatars.githubusercontent.com` without one.
- **A token needs no scopes.** Every field the cards read is public, so a token with no permissions limits the damage if one ever leaks. The repository queries also ask for public repositories only, so a token that does carry scopes still cannot surface private ones.
- **A leaked token must be revoked**, in GitHub's settings, then replaced in the deployment. Deleting it from a file or a commit does not make it safe again.

## Controls Already in Place

- Every query parameter is validated against a pattern, range, or fixed list, and an unknown parameter is rejected.
- Every value from GitHub or the request is XML-escaped before it reaches a card.
- Card responses carry a `Content-Security-Policy` with a hash of the card's style block and no `unsafe-inline`, plus `X-Content-Type-Options: nosniff` and `Referrer-Policy: no-referrer`.
- Every outbound request has a timeout, and the avatar download stops past 1 MB.
- Optional `ALLOWED_USERNAMES` restricts a self-hosted instance to chosen users, so strangers cannot spend its tokens.
- Dependencies are audited with `pip-audit` on every pull request.
