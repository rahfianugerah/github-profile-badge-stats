"""The fixed colour palettes a card can be drawn in."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Theme:
    background: str
    border: str
    text: str
    key: str
    value: str
    muted: str
    accent: str
    positive: str
    negative: str
    tier_s: str
    tier_a: str
    tier_b: str
    tier_c: str
    secret: str
    dark: bool


THEMES = {
    "dark": Theme(
        "#161b22", "#30363d", "#c9d1d9", "#ffa657", "#a5d6ff", "#616e7f", "#79c0ff", "#3fb950", "#f85149",
        "#e3b341", "#c9d1d9", "#db6d28", "#616e7f", "#d2a8ff", dark=True,
    ),
    "light": Theme(
        "#ffffff", "#d0d7de", "#1f2328", "#953800", "#0a3069", "#6e7781", "#0969da", "#1a7f37", "#cf222e",
        "#9a6700", "#57606a", "#bc4c00", "#6e7781", "#8250df", dark=False,
    ),
    "dracula": Theme(
        "#282a36", "#44475a", "#f8f8f2", "#ffb86c", "#8be9fd", "#6272a4", "#bd93f9", "#50fa7b", "#ff5555",
        "#f1fa8c", "#f8f8f2", "#ffb86c", "#6272a4", "#ff79c6", dark=True,
    ),
    "gruvbox": Theme(
        "#282828", "#504945", "#ebdbb2", "#fe8019", "#83a598", "#928374", "#fabd2f", "#b8bb26", "#fb4934",
        "#fabd2f", "#ebdbb2", "#d65d0e", "#928374", "#d3869b", dark=True,
    ),
    "matrix": Theme(
        "#0d0208", "#003b00", "#00ff41", "#00ff41", "#d6ffd6", "#008f11", "#39ff14", "#00ff41", "#ff3131",
        "#39ff14", "#00ff41", "#00b82e", "#008f11", "#d6ffd6", dark=True,
    ),
}

NAMES = ("dark", "light", "auto", "dracula", "gruvbox", "matrix")


def palettes(name: str) -> tuple[Theme, Theme | None]:
    """The base palette, and for auto the light palette applied under prefers-color-scheme: light."""
    if name == "auto":
        return THEMES["dark"], THEMES["light"]
    return THEMES[name], None
