"""NFR-ALIGN-01, NFR-ALIGN-02, NFR-ALIGN-04, NFR-SEC-01, NFR-SEC-03, NFR-SIZE-01, NFR-A11Y-01, FR-THEME-03, FR-BADGE."""

import base64
import hashlib
import math
import re
import string
import xml.etree.ElementTree as ET
from dataclasses import fields

import pytest
from fontTools.ttLib import TTFont

from app import ascii, cards, scoring, svg
from app.scoring import Badge
from app.themes import NAMES, Theme, palettes
from tests.fakes import NOW, avatar_png, profile

SVG = "{http://www.w3.org/2000/svg}"


def every_grade() -> list[Badge]:
    """One badge at each officer grade."""
    return [Badge("stars", "Stars", 5, g, 0.5) for g in range(11)]


def every_card() -> dict[str, cards.Card]:
    p = profile()
    repos = {r.name: r for r in p.repos}
    dark = palettes("dark")[0]
    earned = scoring.badges(p, NOW)
    return {
        "stats": cards.stats(p, frozenset()),
        "stats-hidden": cards.stats(p, frozenset({"rank", "stars", "commits"})),
        "badges": cards.badge_card(p.login, earned, scoring.decorations(earned), 3),
        "badges-one-column": cards.badge_card(p.login, earned, [], 1),
        "badges-every-grade": cards.badge_card(p.login, every_grade(), list(scoring.DECORATIONS), 4),
        "badges-none": cards.badge_card(p.login, [], [], 3),
        "languages": cards.language_card(p.login, scoring.languages(p), 8),
        "languages-empty": cards.language_card(p.login, [], 8),
        "languages-pie": cards.language_card(p.login, scoring.languages(p), 8, "pie"),
        "languages-pie-few": cards.language_card(p.login, scoring.languages(p)[:2], 8, "pie"),
        "languages-pie-empty": cards.language_card(p.login, [], 8, "pie"),
        "repos": cards.repo_card(p.login, scoring.top_repos(p, 4)),
        "pin-hostile": cards.pin_card(repos["hostile-demo"]),
        "pin-wide": cards.pin_card(repos["subtitle-tools"]),
        "pin-archived": cards.pin_card(repos["dashboard-ui"]),
        "dashboard": cards.dashboard(p, cards.DashboardOptions(), avatar_png(), dark),
        "dashboard-wide": cards.dashboard(p, cards.DashboardOptions(columns=8), None, dark),
        "dashboard-pie": cards.dashboard(p, cards.DashboardOptions(layout="pie"), avatar_png(), dark),
        "terminal": cards.terminal(cards.stats(p, frozenset()), p.login, "github-stats stats"),
        "error": cards.error('user "nobody" was not found', "check the spelling of the username"),
    }


def rendered(name: str, theme: str = "dark") -> str:
    card = every_card()[name]
    return svg.render(card.rows, *palettes(theme), card.title, card.description, card.window).svg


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


def test_every_pixel_lands_on_whole_screen_pixels() -> None:
    out = rendered("badges-every-grade")
    rects = re.findall(r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)" class="px', out)
    assert rects
    for x, y, width, height in rects:
        assert float(x).is_integer() and float(y).is_integer(), (x, y)
        assert float(height).is_integer()


def test_a_cell_with_two_colours_draws_both() -> None:
    rows = ascii.pixel_rows([["gold", "n"], ["silver", "n"]])
    assert [(s.text, s.style, s.under) for s in rows[0]] == [("▀", "gold", "silver"), ("█", "n", None)]
    out = svg.render(rows, *palettes("dark"), "t", "d").svg
    assert 'class="px gold"' in out and 'class="px silver"' in out


def test_hostile_text_is_escaped() -> None:
    out = rendered("pin-hostile")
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
    assert "@media (prefers-color-scheme: light)" in rendered("stats", "auto")
    assert "@media" not in rendered("stats", "dark")


def test_dashboard_stays_under_80_kb() -> None:
    assert len(rendered("dashboard", "auto").encode()) < 80_000


def test_a_short_last_row_of_badges_sits_in_the_middle() -> None:
    rows = every_card()["badges"].rows
    last_tile_top = next(row for row in reversed(rows) if "┌" in "".join(span.text for span in row))
    text = "".join(span.text for span in last_tile_top)
    assert text.count("┌") == 1, "the fixture's last row holds one tile"
    lead, trail = len(text) - len(text.lstrip()), len(text) - len(text.rstrip())
    assert lead > 0 and abs(lead - trail) <= 1


def test_languages_past_the_count_fold_into_a_labelled_row() -> None:
    text = "".join(span.text for row in every_card()["languages"].rows for span in row)
    assert "+5 more" in text


def test_theme_classes_name_real_palette_fields() -> None:
    assert set(svg.CLASSES.values()) <= {f.name for f in fields(Theme)}


def test_every_fixed_glyph_is_in_the_embedded_font() -> None:
    cmap = TTFont(svg.FONT_FILE).getBestCmap()
    fixed = set(string.printable.strip() + " ") | set(ascii.ROUND) | set(ascii.SQUARE) | {ascii.H, ascii.V}
    fixed |= set(ascii.EIGHTHS + ascii.FULL + ascii.EMPTY + ascii.RAMP + cards.STAR + cards.FORK + cards.DOT + "┌┐└┘─│▕▏▀▄")
    assert [c for c in sorted(fixed - set(svg.SHAPES)) if ord(c) not in cmap] == []


def test_blocks_and_missing_glyphs_are_drawn_as_shapes() -> None:
    out = svg.render([[ascii.Span("ab ██▀▄▍ ★⑂ cd", "k")]], *palettes("dark"), "t", "d").svg
    texts = "".join(re.findall(r"<text[^>]*>(.*?)</text>", out))
    assert not set(svg.DRAWN) & set(texts)
    assert out.count('class="px k"') == 4 and out.count("<path") == 2
    assert ">ab<" in out and ">cd<" in out


def test_terminal_card_has_a_title_bar() -> None:
    card = every_card()["terminal"]
    out = svg.render(card.rows, *palettes("dark"), card.title, card.description, card.window).svg
    assert "#ff5f56" in out and "user-0001@github: ~" in out


def test_dashboard_fits_three_badges_across() -> None:
    assert ascii.width_of(every_card()["dashboard"].rows[0]) == 3 * cards.BADGE + 2 + 4


def test_every_grade_has_its_official_title_and_insignia() -> None:
    names = [cards.rank_name(g) for g in range(11)]
    assert names[0] == "O-1 Second Lieutenant" and names[9] == "O-10 General" and names[10] == "General of the Army"
    assert all(len(name) <= cards.BADGE - 2 for name in names)
    assert [cards.metal(g) for g in range(6)] == ["gold", "silver", "silver", "gold", "silver", "silver"]
    for g in range(11):
        art = cards.insignia(g)
        assert len(art) <= cards.ART_HEIGHT and len(art[0]) <= cards.BADGE - 2


@pytest.mark.parametrize("key", list(scoring.DECORATIONS))
def test_every_decoration_is_symmetric_and_fits_its_tile(key: str) -> None:
    lines = cards.DECORATION_ART[key].strip("\n").splitlines()
    assert len(lines) <= cards.ART_HEIGHT and all(len(line) <= cards.BADGE - 2 for line in lines)
    assert len({len(line) for line in lines}) == 1
    shape = [line.replace("s", "#").replace("n", "#").replace("t", "#").replace("a", "#").replace("v", "#") for line in lines]
    assert all(line == line[::-1] for line in shape), "the outline is mirror-symmetric"


def test_every_insignia_is_mirror_symmetric_except_the_eagle() -> None:
    for g in (0, 1, 2, 6, 7, 8, 9, 10):
        art = cards.insignia(g)
        assert all(line == line[::-1] for line in art), g


def test_badge_description_names_the_abbreviation_and_pay_grade() -> None:
    card = cards.badge_card("user-0001", [Badge("stars", "Stars", 5, 4, 0.5)], [], 1)
    assert "Stars Lieutenant Colonel (LTC, O-5)" in card.description


def test_cell_and_line_constants_are_whole_pixels_that_hold_the_font() -> None:
    font = TTFont(svg.FONT_FILE)
    scale = svg.FONT_SIZE / font["head"].unitsPerEm
    hhea = font["hhea"]
    line = (hhea.ascent - hhea.descent) * scale
    assert svg.CELL_W == pytest.approx(font["hmtx"][font.getBestCmap()[32]][0] * scale)
    assert float(svg.CELL_W).is_integer() and float(svg.LINE_H).is_integer() and float(svg.LINE_H / 2).is_integer()
    assert svg.LINE_H == math.ceil(line)
    assert svg.ASCENT == pytest.approx(hhea.ascent * scale + (svg.LINE_H - line) / 2)
