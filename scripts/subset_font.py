"""Subset JetBrains Mono to the glyphs cards draw, write it as WOFF2, and print the metrics app/svg.py uses.

Usage:
    python scripts/subset_font.py path/to/JetBrainsMono-Regular.ttf
"""

import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "app" / "font" / "JetBrainsMono-Subset.woff2"
FONT_SIZE = 14

# Printable ASCII, box drawing, block elements, and the bullet before a language name
CHARSET = [*range(0x20, 0x7F), *range(0x2500, 0x2580), *range(0x2580, 0x25A0), 0x25CF]


def main(source: str) -> None:
    font = TTFont(source)
    cmap = font.getBestCmap()
    missing = [f"U+{cp:04X}" for cp in CHARSET if cp not in cmap]
    if missing:
        sys.exit(f"The font lacks {', '.join(missing)}; pick another glyph in app/cards.py first")

    options = subset.Options()
    options.flavor = "woff2"
    options.layout_features = []
    options.hinting = False
    options.desubroutinize = True
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=CHARSET)
    subsetter.subset(font)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    font.flavor = "woff2"
    font.save(OUT)

    scale = FONT_SIZE / font["head"].unitsPerEm
    hhea = font["hhea"]
    advance = font["hmtx"][cmap[ord(" ")]][0]
    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size} bytes)")
    print(f"CELL_W = {advance * scale:g}")
    print(f"LINE_H = {(hhea.ascent - hhea.descent) * scale:g}")
    print(f"ASCENT = {hhea.ascent * scale:g}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
