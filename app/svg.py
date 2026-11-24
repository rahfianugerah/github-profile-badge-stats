"""Grid to SVG: one embedded subset font, every span at its absolute cell, every value escaped."""

import base64
import hashlib
import math
import re
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

from app.ascii import Row, Span, cells
from app.themes import Theme

FONT_FILE = Path(__file__).parent / "font" / "JetBrainsMono-Subset.woff2"
FONT_FAMILY = "GPS Mono"
FONT_SIZE = 15
# Whole pixels, so every pixel of a badge lands on the screen's grid: the font's advance at 15 px is exactly 9,
# and a 20 px line holds its 19.8 px of ascent and descent; tests/test_render.py checks both against the font
CELL_W = 9
LINE_H = 20
ASCENT = 15.4
PAD = 16
BAR = 30  # terminal title bar height

FONT_DATA = base64.b64encode(FONT_FILE.read_bytes()).decode("ascii")
XML_INVALID = re.compile("[^\t\n\r\x20-퟿-�\U00010000-\U0010ffff]")
COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
CLASSES = {
    "t": "text", "k": "key", "v": "value", "m": "muted", "a": "accent", "b": "border", "p": "positive",
    "n": "negative", "gold": "gold", "silver": "silver",
}
# Drawn as shapes, not glyphs: blocks so neighbours join without seams, and two glyphs the font lacks
BLOCKS = {"█": (0.0, 1.0), "▀": (0.0, 0.5), "▄": (0.5, 1.0)}
EIGHTHS = "▏▎▍▌▋▊▉"
SHAPES = "★⑂"
DRAWN = "".join(BLOCKS) + EIGHTHS + SHAPES
TOKEN = re.compile(rf"(█+|▀+|▄+|[{EIGHTHS}{SHAPES}])|([^\s{DRAWN}]+(?: [^\s{DRAWN}]+)*)")
# A fork in a 16 by 16 box: two branches joining into one stem, each end a round node
FORK_PATH = (
    "M2 3a2 2 0 1 0 4 0a2 2 0 1 0-4 0zM10 3a2 2 0 1 0 4 0a2 2 0 1 0-4 0zM6 13a2 2 0 1 0 4 0a2 2 0 1 0-4 0z"
    "M3.25 5h1.5v1.6L8 9.1l3.25-2.5V5h1.5v2.3l-4 3.1v.6h-1.5v-.6l-4-3.1z"
)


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
    return rules + f".bg{{fill:{theme.background}}}.bar{{fill:{theme.border}}}"


def style_hash(css: str) -> str:
    return base64.b64encode(hashlib.sha256(css.encode()).digest()).decode("ascii")


def title_bar(width: float, title: str) -> str:
    """A terminal window's title bar: three buttons and the title in the middle."""
    buttons = "".join(
        f'<circle cx="{18 + 20 * i}" cy="{BAR / 2}" r="6" fill="{color}"/>'
        for i, color in enumerate(("#ff5f56", "#ffbd2e", "#27c93f"))
    )
    return (
        f'<path class="bar" d="M0 6a6 6 0 0 1 6-6h{num(width - 12)}a6 6 0 0 1 6 6v{BAR - 6}h-{num(width)}z"/>{buttons}'
        f'<text x="{num(width / 2)}" y="{BAR / 2 + 5}" text-anchor="middle" class="m">{esc(title)}</text>'
    )


def style(theme: Theme, light: Theme | None) -> str:
    css = (
        f'@font-face{{font-family:"{FONT_FAMILY}";src:url(data:font/woff2;base64,{FONT_DATA}) format("woff2")}}'
        f'text{{font-family:"{FONT_FAMILY}",ui-monospace,monospace;font-size:{FONT_SIZE}px;white-space:pre}}'
        ".px{shape-rendering:crispEdges}"
        + colours(theme)
    )
    if light:
        css += f"@media (prefers-color-scheme: light){{{colours(light)}}}"
    return css


def paint(span: Span, extra: str = "", pixel: str | None = None) -> str:
    """The fill of a span, or of one of its pixels: a #rrggbb colour or a theme class."""
    color = pixel if pixel is not None else span.color
    if color and COLOR.match(color):
        return (f'class="{extra}" ' if extra else "") + f'fill="{color}"'
    name = pixel if pixel and not pixel.startswith("#") else span.style
    return f'class="{extra} {name}"' if extra else f'class="{name}"'


def rect(left: float, top: float, width: float, height: float, attributes: str) -> str:
    return f'<rect x="{num(left)}" y="{num(top)}" width="{num(width)}" height="{num(height)}" {attributes}/>'


def star_path(cx: float, cy: float, radius: float) -> str:
    points = []
    for i in range(10):
        r = radius if i % 2 == 0 else radius * 0.42
        angle = math.pi / 5 * i - math.pi / 2
        points.append(f"{num(cx + r * math.cos(angle))} {num(cy + r * math.sin(angle))}")
    return "M" + "L".join(points) + "z"


def render_row(row: Row, top: float) -> str:
    """One row: block characters and missing glyphs as shapes at their cells, then the text in one element."""
    shapes: list[str] = []
    spans: list[str] = []
    column = 0
    for span in row:
        for token in TOKEN.finditer(span.text):
            left = PAD + (column + cells(span.text[: token.start()])) * CELL_W
            drawn, words = token.group(1), token.group(2)
            if words:
                spans.append(f'<tspan x="{num(left)}" {paint(span)}>{esc(words)}</tspan>')
            elif drawn[0] in BLOCKS:
                y0, y1 = BLOCKS[drawn[0]]
                width = len(drawn) * CELL_W
                shapes.append(rect(left, top + y0 * LINE_H, width, (y1 - y0) * LINE_H, paint(span, "px")))
                if drawn[0] == "▀" and span.under:
                    shapes.append(rect(left, top + LINE_H / 2, width, LINE_H / 2, paint(span, "px", span.under)))
            elif drawn in EIGHTHS:
                part = (EIGHTHS.index(drawn) + 1) / 8 * CELL_W
                shapes.append(rect(left, top, part, LINE_H, paint(span, "px")))
            elif drawn == "★":
                shapes.append(f'<path {paint(span)} d="{star_path(left + CELL_W / 2, top + LINE_H * 0.55, CELL_W * 0.62)}"/>')
            else:
                size = CELL_W * 1.25
                shapes.append(
                    f'<path {paint(span)} d="{FORK_PATH}" '
                    f'transform="translate({num(left + (CELL_W - size) / 2)} {num(top + (LINE_H - size) / 2 + 1)}) scale({size / 16:.4f})"/>'
                )
        column += cells(span.text)
    text = f'<text y="{num(top + ASCENT)}">{"".join(spans)}</text>' if spans else ""
    return "".join(shapes) + text


def render(
    rows: list[Row], theme: Theme, light: Theme | None, title: str, description: str, window: str | None = None
) -> Rendered:
    """The grid as an SVG, under a terminal title bar when window names one."""
    columns = max((sum(cells(span.text) for span in row) for row in rows), default=0)
    top = BAR if window else 0
    width, height = PAD * 2 + columns * CELL_W, top + PAD * 2 + len(rows) * LINE_H
    css = style(theme, light)
    body = "".join(render_row(row, top + PAD + i * LINE_H) for i, row in enumerate(rows))
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{num(width)}" height="{num(height)}" '
        f'viewBox="0 0 {num(width)} {num(height)}" role="img" aria-labelledby="title desc">'
        f'<title id="title">{esc(title)}</title><desc id="desc">{esc(description)}</desc>'
        f"<style>{css}</style>"
        f'<rect class="bg" width="{num(width)}" height="{num(height)}" rx="6"/>'
        f"{title_bar(width, window) if window else ''}{body}</svg>"
    )
    return Rendered(svg, style_hash(css))
