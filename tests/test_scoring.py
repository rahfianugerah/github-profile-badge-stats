"""FR-STATS-03, FR-TROPHY-02, FR-TROPHY-04, FR-TROPHY-07, FR-LANG-05, FR-REPO-01, FR-STATS-07."""

from dataclasses import replace
from datetime import UTC, datetime

import pytest

from app import scoring
from app.scoring import Repo
from tests.fakes import NOW, profile

RANK_VECTORS = [
    ((0, 0, 0, 0, 0, 0), 1000, "C", 100.0),
    ((1000, 50, 25, 10, 50, 10), 1000, "B+", 46.09375),
    ((500, 100, 50, 20, 200, 40), 1000, "A-", 28.459917707275785),
    ((1000, 200, 100, 40, 800, 160), 1000, "A", 12.86765500610949),
    ((1300, 1500, 4500, 1000, 600000, 50000), 1000, "A+", 6.7732138726339315),
    ((125, 25, 10, 5, 25, 5), 250, "B-", 65.02918514848255),
    ((500, 100, 50, 20, 200, 40), 250, "A", 20.841471354166664),
    ((1300, 1500, 4500, 1000, 600000, 50000), 250, "S", 0.4578556547153667),
]


@pytest.mark.parametrize(("counts", "median", "level", "percentile"), RANK_VECTORS)
def test_rank_reproduces_the_reference_vectors(counts: tuple[int, ...], median: int, level: str, percentile: float) -> None:
    got_level, got_percentile = scoring.rank(*counts, commits_median=median)
    assert got_level == level
    assert got_percentile == pytest.approx(percentile, abs=1e-9)


@pytest.mark.parametrize("category", list(scoring.THRESHOLDS))
def test_each_threshold_reaches_its_tier_and_just_below_does_not(category: str) -> None:
    thresholds = scoring.THRESHOLDS[category]
    for i, needed in enumerate(thresholds):
        assert scoring.tier(needed, thresholds)[0] == scoring.TIERS[i]
        below = scoring.TIERS[i + 1] if i + 1 < len(scoring.TIERS) else "?"
        assert scoring.tier(needed - 0.01, thresholds)[0] == below


def test_progress_runs_from_the_current_threshold_to_the_next() -> None:
    stars = scoring.THRESHOLDS["Stars"]
    assert scoring.tier(150, stars) == ("AAA", 0.5)
    assert scoring.tier(5000, stars) == ("SSS", 1.0)
    assert scoring.tier(0, stars) == ("?", 0.0)


def test_categories_sort_by_tier_and_secrets_follow() -> None:
    items = scoring.trophies(profile(), NOW)
    categories = [t for t in items if t.tier != "SECRET"]
    order = [(*scoring.TIERS, "?").index(t.tier) for t in categories]
    assert len(categories) == 8 and order == sorted(order)
    assert [t.category for t in items if t.tier == "SECRET"] == ["MultiLanguage", "Organizations"]


def test_fixture_tiers() -> None:
    tiers = {t.category: t.tier for t in scoring.trophies(profile(), NOW)}
    assert tiers == {
        "Repositories": "SSS", "Commits": "SS", "Reviews": "SS", "Stars": "S", "PullRequest": "S",
        "Followers": "AAA", "Issues": "AAA", "Experience": "AAA", "MultiLanguage": "SECRET", "Organizations": "SECRET",
    }


@pytest.mark.parametrize(
    ("created", "earned"),
    [
        (datetime(2008, 5, 1, tzinfo=UTC), {"AncientUser", "OGUser", "LongTimeUser"}),
        (datetime(2010, 5, 1, tzinfo=UTC), {"AncientUser", "LongTimeUser"}),
        (datetime(2011, 5, 1, tzinfo=UTC), {"LongTimeUser"}),
        (datetime(2020, 5, 1, tzinfo=UTC), {"Joined2020"}),
    ],
)
def test_account_age_secrets(created: datetime, earned: set[str]) -> None:
    p = replace(profile(), created_at=created, organizations=0, repos=())
    assert {t.category for t in scoring.trophies(p, NOW) if t.tier == "SECRET"} == earned


def test_all_super_rank_needs_every_category_but_experience_at_s() -> None:
    big = Repo("big", "", False, False, 5000, 0, "", None, None)
    p = replace(profile(), followers=5000, issues=5000, pull_requests=5000, reviews=500, repositories=500, commits_total=9000, repos=(big,))
    assert "AllSuperRank" in {t.category for t in scoring.trophies(p, NOW)}
    assert "AllSuperRank" not in {t.category for t in scoring.trophies(replace(p, reviews=0), NOW)}


def test_language_shares_cover_every_byte_and_skip_forks() -> None:
    shares = scoring.languages(profile())
    assert sum(s.percent for s in shares) == pytest.approx(100)
    assert shares[0].name == "Jupyter Notebook"
    assert "C" not in {s.name for s in shares}
    python = next(s for s in shares if s.name == "Python")
    total = 412000 + 18000 + 2200 + 54000 + 31000 + 4000 + 380000 + 1200 + 220000 + 12000 + 8000 + 260000 + 30000 + 9000 + 900000 + 60000 + 45000 + 3000
    assert python.percent == pytest.approx(100 * (412000 + 4000 + 60000) / total)


def test_hide_and_exclude_remove_bytes_before_shares() -> None:
    shares = scoring.languages(profile(), hide=frozenset({"jupyter notebook"}), exclude_repo=frozenset({"terminal-kit"}))
    names = {s.name for s in shares}
    assert "Jupyter Notebook" not in names and "Makefile" not in names
    assert sum(s.percent for s in shares) == pytest.approx(100)


def test_top_repos_skip_forks_and_sort() -> None:
    assert [r.name for r in scoring.top_repos(profile(), 3)] == ["terminal-kit", "dotfiles", "pixel-forge"]
    assert [r.name for r in scoring.top_repos(profile(), 2, "pushed")] == ["web-hooks", "terminal-kit"]
    assert "forked-lib" not in {r.name for r in scoring.top_repos(profile(), 10)}


@pytest.mark.parametrize(
    ("number", "text"),
    [(0, "0"), (2116, "2,116"), (9999, "9,999"), (12345, "12.3k"), (999_949, "999.9k"), (999_950, "1.0M"), (1_234_567, "1.2M")],
)
def test_number_format(number: int, text: str) -> None:
    assert scoring.fmt(number) == text
