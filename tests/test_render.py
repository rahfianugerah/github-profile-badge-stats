"""NFR-ALIGN-01, NFR-ALIGN-02, NFR-SEC-01, NFR-SEC-03, NFR-SIZE-01, NFR-A11Y-01, FR-THEME-03, FR-LANG-04."""

import base64
import hashlib
import re
import string
import xml.etree.ElementTree as ET
from dataclasses import fields

import pytest
from fontTools.ttLib import TTFont

from app import ascii, cards, scoring, svg
from app.themes import NAMES, Theme, palettes
from tests.fakes import NOW, avatar_png, profile

SVG = "{http://www.w3.org/2000/svg}"


def every_card() -> dict[str, cards.Card]:
    p = profile()
    repos = {r.name: r for r in p.repos}
    dark = palettes("dark")[0]
    return {
        "stats": cards.stats(p, frozenset()),
        "stats-hidden": cards.stats(p, frozenset({"rank", "stars", "commits"})),
        "trophies": cards.trophy_card(p.login, scoring.trophies(p, NOW), 4),
        "trophies-one-column": cards.trophy_card(p.login, scoring.trophies(p, NOW), 1),
        "languages": cards.language_card(p.login, scoring.languages(p), 8),
        "languages-empty": cards.language_card(p.login, [], 8),
        "repos": cards.repo_card(p.login, scoring.top_repos(p, 4)),
        "pin-hostile": cards.pin_card(repos["hostile-demo"]),
        "pin-wide": cards.pin_card(repos["subtitle-tools"]),
        "pin-archived": cards.pin_card(repos["dashboard-ui"]),
        "dashboard": cards.dashboard(p, cards.DashboardOptions(), avatar_png(), dark),
        "dashboard-wide": cards.dashboard(p, cards.DashboardOptions(columns=8), None, dark),
        "error": cards.error('user "nobody" was not found', "check the spelling of the username"),
    }


@pytest.mark.parametrize(("name", "card"), every_card().items())
def test_every_row_has_the_same_cell_count(name: str, card: cards.Card) -> None:
    widths = {ascii.width_of(row) for row in card.rows}
    assert len(widths) == 1, f"{name} has rows of widths {sorted(widths)}"


@pytest.mark.parametrize("theme", NAMES)
@pytest.mark.parametrize(("name", "card"), every_card().items())
def test_every_card_parses_as_an_accessible_svg(name: str, card: cards.Card, theme: str) -> None:
    out = svg.render(card.rows, *palettes(theme), card.title, card.description)
    root = ET.fromstring(out.svg)
    assert root.get("role") == "img"
    assert root.find(f"{SVG}title") is not None and root.find(f"{SVG}title").text
    assert root.find(f"{SVG}desc") is not None and root.find(f"{SVG}desc").text


def test_hostile_text_is_escaped() -> None:
    card = every_card()["pin-hostile"]
    out = svg.render(card.rows, *palettes("dark"), card.title, card.description).svg
    assert "<script" not in out
    assert "&lt;script&gt;" in out and "&quot;x&quot;" in out and "&apos;quotes&apos;" in out


def test_wide_characters_take_two_cells() -> None:
    assert ascii.cells("字幕") == 4
    assert ascii.cells(ascii.fit("字幕ファイルを変換する", 9)) <= 9


def test_style_hash_matches_the_style_block() -> None:
    card = every_card()["stats"]
    out = svg.render(card.rows, *palettes("auto"), card.title, card.description)
    style = re.search(r"<style>(.*)</style>", out.svg, re.S)
    assert style is not None
    assert out.style_hash == base64.b64encode(hashlib.sha256(style.group(1).encode()).digest()).decode()


def test_auto_carries_the_light_palette() -> None:
    card = every_card()["stats"]
    out = svg.render(card.rows, *palettes("auto"), card.title, card.description).svg
    assert "@media (prefers-color-scheme: light)" in out
    assert "@media" not in svg.render(card.rows, *palettes("dark"), card.title, card.description).svg


def test_dashboard_stays_under_80_kb() -> None:
    card = every_card()["dashboard"]
    assert len(svg.render(card.rows, *palettes("auto"), card.title, card.description).svg.encode()) < 80_000


def test_languages_past_the_count_fold_into_a_labelled_row() -> None:
    card = every_card()["languages"]
    text = "".join(span.text for row in card.rows for span in row)
    assert "+5 more" in text


def test_theme_classes_name_real_palette_fields() -> None:
    assert set(svg.CLASSES.values()) <= {f.name for f in fields(Theme)}


def test_every_fixed_glyph_is_in_the_embedded_font() -> None:
    cmap = TTFont(svg.FONT_FILE).getBestCmap()
    fixed = set(string.printable.strip() + " ") | set(ascii.ROUND) | set(ascii.SQUARE) | {ascii.H, ascii.V}
    fixed |= set(ascii.EIGHTHS + ascii.FULL + ascii.EMPTY + ascii.RAMP + cards.STAR + cards.FORK + cards.DOT + "┌┐└┘─│▕▏")
    assert [c for c in sorted(fixed) if ord(c) not in cmap] == []


def test_cell_and_line_constants_match_the_font() -> None:
    font = TTFont(svg.FONT_FILE)
    scale = svg.FONT_SIZE / font["head"].unitsPerEm
    hhea = font["hhea"]
    assert svg.CELL_W == pytest.approx(font["hmtx"][font.getBestCmap()[32]][0] * scale)
    assert svg.LINE_H == pytest.approx((hhea.ascent - hhea.descent) * scale)
    assert svg.ASCENT == pytest.approx(hhea.ascent * scale)
