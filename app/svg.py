"""Grid to SVG: one embedded subset font, every span at its absolute cell, every value escaped."""

import base64
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

from app.ascii import Row, cells
from app.themes import Theme

FONT_FILE = Path(__file__).parent / "font" / "JetBrainsMono-Subset.woff2"
FONT_FAMILY = "GPS Mono"
FONT_SIZE = 14
# Printed by scripts/subset_font.py and asserted against the font file in tests/test_render.py
CELL_W = 8.4
LINE_H = 18.48
ASCENT = 14.28
PAD = 16

FONT_DATA = base64.b64encode(FONT_FILE.read_bytes()).decode("ascii")
XML_INVALID = re.compile("[^\t\n\r\x20-퟿-�\U00010000-\U0010ffff]")
RUN = re.compile(r"\S+(?: \S+)*")  # text between runs of two or more spaces
COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
CLASSES = {
    "t": "text", "k": "key", "v": "value", "m": "muted", "a": "accent", "b": "border", "p": "positive",
    "n": "negative", "s1": "tier_s", "s2": "tier_a", "s3": "tier_b", "s4": "tier_c", "s5": "secret",
}


@dataclass(frozen=True)
class Rendered:
    svg: str
    style_hash: str  # base64 SHA-256 of the style block, for the CSP header


def esc(text: str) -> str:
    return escape(XML_INVALID.sub("", text), {'"': "&quot;", "'": "&apos;"})


def num(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")


def colours(theme: Theme) -> str:
    rules = "".join(f".{name}{{fill:{getattr(theme, field)}}}" for name, field in CLASSES.items())
    return rules + f".bg{{fill:{theme.background}}}"


def style(theme: Theme, light: Theme | None) -> str:
    css = (
        f'@font-face{{font-family:"{FONT_FAMILY}";src:url(data:font/woff2;base64,{FONT_DATA}) format("woff2")}}'
        f'text{{font-family:"{FONT_FAMILY}",ui-monospace,monospace;font-size:{FONT_SIZE}px;white-space:pre}}'
        + colours(theme)
    )
    if light:
        css += f"@media (prefers-color-scheme: light){{{colours(light)}}}"
    return css


def render_row(row: Row, y: float) -> str:
    spans: list[str] = []
    column = 0
    for span in row:
        for run in RUN.finditer(span.text):
            x = PAD + (column + cells(span.text[: run.start()])) * CELL_W
            paint = f'fill="{span.color}"' if span.color and COLOR.match(span.color) else f'class="{span.style}"'
            spans.append(f'<tspan x="{num(x)}" {paint}>{esc(run.group())}</tspan>')
        column += cells(span.text)
    return f'<text y="{num(y)}">{"".join(spans)}</text>' if spans else ""


def render(rows: list[Row], theme: Theme, light: Theme | None, title: str, description: str) -> Rendered:
    columns = max((sum(cells(span.text) for span in row) for row in rows), default=0)
    width, height = PAD * 2 + columns * CELL_W, PAD * 2 + len(rows) * LINE_H
    css = style(theme, light)
    body = "".join(render_row(row, PAD + i * LINE_H + ASCENT) for i, row in enumerate(rows))
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{num(width)}" height="{num(height)}" '
        f'viewBox="0 0 {num(width)} {num(height)}" role="img" aria-labelledby="title desc">'
        f'<title id="title">{esc(title)}</title><desc id="desc">{esc(description)}</desc>'
        f"<style>{css}</style>"
        f'<rect class="bg" width="{num(width)}" height="{num(height)}" rx="6"/>'
        f"{body}</svg>"
    )
    digest = base64.b64encode(hashlib.sha256(css.encode()).digest()).decode("ascii")
    return Rendered(svg, digest)
