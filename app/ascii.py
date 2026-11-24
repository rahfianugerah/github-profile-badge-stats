"""The cell grid: styled spans measured in monospace cells, and the pieces every card is built from."""

import io
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class Span:
    text: str
    style: str = "t"
    color: str | None = None  # explicit fill, used for GitHub language colours
    under: str | None = None  # the lower pixel's paint when a "▀" cell holds two colours


Row = list[Span]

H, V = "─", "│"
ROUND = ("╭", "╮", "╰", "╯")
SQUARE = ("┌", "┐", "└", "┘")
EIGHTHS = " ▏▎▍▌▋▊▉"  # a partial cell, indexed by eighths
FULL, EMPTY = "█", "░"
RAMP = " .:-=+*#%@"


def char_cells(char: str) -> int:
    if unicodedata.combining(char):
        return 0
    return 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1


def cells(text: str) -> int:
    return sum(char_cells(char) for char in text)


def width_of(row: Row) -> int:
    return sum(cells(span.text) for span in row)


def clean(text: str) -> str:
    """NFC text with control and format characters dropped and whitespace collapsed to single spaces."""
    text = unicodedata.normalize("NFC", text)
    text = "".join(" " if unicodedata.category(char)[0] == "C" else char for char in text)
    return " ".join(text.split())


def fit(text: str, width: int) -> str:
    """Text cut to at most width cells, ending in ... when cut."""
    if cells(text) <= width:
        return text
    if width < 3:
        return "." * max(width, 0)
    out, used = "", 0
    for char in text:
        if used + char_cells(char) > width - 3:
            break
        out += char
        used += char_cells(char)
    return out.rstrip() + "..."


def pad(row: Row, width: int) -> Row:
    gap = width - width_of(row)
    if gap < 0:
        raise ValueError(f"row is {width_of(row)} cells, wider than {width}")
    return [*row, Span(" " * gap)] if gap else row


def leader(key: str, value: str, width: int) -> Row:
    """A `key: ..... value` row with the value against the right edge."""
    value = fit(value, width - cells(key) - 3)
    dots = width - cells(key) - cells(value) - 2
    return [Span(key, "k"), Span(" " + "." * dots + " ", "m"), Span(value, "v")]


def rule(title: str, width: int) -> Row:
    """A `- Title ------` section rule."""
    title = fit(title, width - 4)
    return [Span("- ", "m"), Span(title, "a"), Span(" " + H * (width - cells(title) - 3), "b")]


def box(title: str, body: list[Row], width: int, *, square: bool = False, label: Row | None = None) -> list[Row]:
    """Body rows inside a border, with the title, and an optional right-hand label, in the top edge."""
    top_left, top_right, bottom_left, bottom_right = SQUARE if square else ROUND
    label = label or []
    if label:
        title = fit(title, width - width_of(label) - 9)
        fill = width - cells(title) - width_of(label) - 8
        top = [Span(top_left + H + " ", "b"), Span(title, "k"), Span(" " + H * fill + " ", "b"), *label, Span(" " + H + top_right, "b")]
    else:
        title = fit(title, width - 6)
        fill = width - cells(title) - 5
        top = [Span(top_left + H + " ", "b"), Span(title, "a"), Span(" " + H * fill + top_right, "b")]
    inner = width - 4
    rows = [[Span(V + " ", "b"), *pad(row, inner), Span(" " + V, "b")] for row in body]
    return [top, *rows, [Span(bottom_left + H * (width - 2) + bottom_right, "b")]]


def bar(fraction: float, width: int, color: str | None = None, style: str = "a") -> Row:
    """A progress bar of width cells, filled to fraction at one-eighth-cell precision."""
    eighths = round(max(0.0, min(1.0, fraction)) * width * 8)
    full, part = divmod(eighths, 8)
    filled = FULL * full + (EIGHTHS[part] if part else "")
    return [Span(filled, style, color), Span(EMPTY * (width - cells(filled)), "m")]


def wrap(text: str, width: int, max_lines: int) -> list[str]:
    """Words wrapped to width cells, at most max_lines lines, the last ending in ... when text remains."""
    lines: list[str] = []
    line = ""
    for word in text.split():
        joined = f"{line} {word}" if line else word
        if cells(joined) <= width or not line:
            line = joined
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    lines = [fit(line, width) for line in lines]
    if len(lines) > max_lines:
        last = lines[max_lines - 1]
        while last and cells(last) + 3 > width:
            last = last[:-1]
        lines = [*lines[: max_lines - 1], last.rstrip() + "..."]
    return lines


Pixel = str | None  # a theme class such as "gold", a "#rrggbb" colour, or None for empty


def paint(text: str, pixel: str, under: str | None = None) -> Span:
    return Span(text, "a", pixel, under) if pixel.startswith("#") else Span(text, pixel, None, under)


def pixel_rows(pixels: list[list[Pixel]]) -> list[Row]:
    """A bitmap two pixels per cell tall, drawn with half blocks; a cell with two colours keeps both."""
    rows: list[Row] = []
    if len(pixels) % 2:
        pixels = [*pixels, [None] * len(pixels[0])]
    for top_row, bottom_row in zip(pixels[0::2], pixels[1::2]):
        cells: list[tuple[str, str, str | None]] = []  # glyph, paint, lower paint
        for top, bottom in zip(top_row, bottom_row):
            if top and bottom:
                cells.append(("█", top, None) if top == bottom else ("▀", top, bottom))
            elif top:
                cells.append(("▀", top, None))
            elif bottom:
                cells.append(("▄", bottom, None))
            else:
                cells.append((" ", "t", None))
        row: Row = []
        for glyph, pixel, under in cells:  # merge runs of one paint into one span
            last = row[-1] if row else None
            if last and (last.color or last.style) == pixel and last.under == under:
                row[-1] = Span(last.text + glyph, last.style, last.color, under)
            else:
                row.append(paint(glyph, pixel, under))
        rows.append(row)
    return rows


def bitmap(art: str, palette: dict[str, str]) -> list[list[Pixel]]:
    """Pixels from lines of characters, each mapped through palette; anything else is empty."""
    return [[palette.get(char) for char in line] for line in art.strip("\n").splitlines()]


def portrait(image: bytes, columns: int, rows: int, background: str, dark: bool) -> list[str] | None:
    """The image as rows of ramp characters, or None when it cannot be read."""
    from PIL import Image, ImageOps  # loaded only when a dashboard draws a portrait

    try:
        with Image.open(io.BytesIO(image)) as source:
            if source.width * source.height > 4096 * 4096:
                return None
            rgba = source.convert("RGBA")
    except (OSError, ValueError, Image.DecompressionBombError):
        return None
    canvas = Image.new("RGBA", rgba.size, background)
    canvas.alpha_composite(rgba)
    gray = ImageOps.autocontrast(canvas.convert("L").resize((columns, rows), Image.Resampling.LANCZOS))
    ramp = RAMP if dark else RAMP[::-1]
    pixels = gray.tobytes()
    step = len(ramp) - 1
    return ["".join(ramp[p * step // 255] for p in pixels[r * columns : (r + 1) * columns]) for r in range(rows)]
