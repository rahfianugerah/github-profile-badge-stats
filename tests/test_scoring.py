"""FR-STATS-03, FR-BADGE-01 to FR-BADGE-05, FR-LANG-05, FR-REPO-01, FR-STATS-07."""

from dataclasses import replace
from datetime import UTC, datetime

import pytest

from app import scoring
from app.scoring import Badge
from tests.fakes import NOW, profile


@pytest.mark.parametrize("key", list(scoring.LADDERS))
def test_each_ladder_step_reaches_its_grade_and_just_below_does_not(key: str) -> None:
    _, ladder = scoring.LADDERS[key]
    assert len(ladder) == 11 and list(ladder) == sorted(ladder)
    for g, needed in enumerate(ladder):
        assert scoring.grade(needed, ladder)[0] == g
        if g:
            assert scoring.grade(needed - 0.01, ladder)[0] == g - 1


def test_progress_runs_from_one_step_to_the_next() -> None:
    _, stars = scoring.LADDERS["stars"]
    assert scoring.grade(0, stars) == (0, 0.0)
    assert scoring.grade(75, stars) == (4, 0.5)
    assert scoring.grade(10000, stars) == (10, 1.0)
    assert scoring.grade(99999, stars) == (10, 1.0)


def test_fixture_badges_sort_by_grade_highest_first() -> None:
    earned = scoring.badges(profile(), NOW)
    assert [(b.key, b.grade) for b in earned] == [
        ("repos", 8), ("stars", 6), ("commits", 6), ("prs", 6), ("experience", 6), ("followers", 5), ("issues", 5), ("reviews", 5),
    ]


def test_overall_rank_is_the_average_grade_rounded_down() -> None:
    assert scoring.overall(profile(), NOW) == 5


def badge(key: str, grade: int, score: float = 1) -> Badge:
    return Badge(key, key, score, grade, 0.0)


def test_decorations_follow_their_own_rules() -> None:
    assert scoring.decorations(scoring.badges(profile(), NOW)) == ["service", "ribbon"]
    every_major = [badge(key, 3) for key in scoring.LADDERS]
    assert scoring.decorations(every_major) == ["service"]
    one_short = [*every_major[:-1], badge("experience", 2)]
    assert scoring.decorations(one_short) == []
    five_stars = [badge("stars", 10), *every_major[1:]]
    assert scoring.decorations(five_stars) == ["honor", "service"]
    veteran = [badge("experience", 5, score=5.0)]
    assert scoring.decorations(veteran) == ["service", "ribbon"]


def test_a_young_account_starts_as_second_lieutenant() -> None:
    young = replace(profile(), created_at=datetime(2026, 11, 1, tzinfo=UTC))
    experience = next(b for b in scoring.badges(young, NOW) if b.key == "experience")
    assert experience.grade == 0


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
