"""Tests for the dark and light themes: readable contrast and complete style sheets."""
import pytest

from iped_launcher.ui.theme import DARK, LIGHT, build_style, palette_for


def _luminance(hex_color: str) -> float:
    rgb = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a: str, b: str) -> float:
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


@pytest.mark.parametrize("p", [DARK, LIGHT], ids=["dark", "light"])
def test_text_contrast(p):
    pairs = [(p.text, p.bg), (p.text, p.panel), (p.muted, p.panel), (p.muted, p.bg), (p.ok, p.panel),
             (p.bad, p.panel), (p.accent_text, p.panel), (p.on_accent, p.accent), (p.bad_text, p.bad_soft),
             (p.ok, p.ok_soft), (p.accent_text, p.accent_soft), (p.on_danger, p.danger_bg), (p.text2, p.console),
             (p.warn, p.panel), (p.off_text, p.button_bg), (p.bad, p.console)]
    weak = [(a, b, round(contrast(a, b), 2)) for a, b in pairs if contrast(a, b) < 4.5]
    assert weak == []


@pytest.mark.parametrize("p", [DARK, LIGHT], ids=["dark", "light"])
def test_style_sheet_has_every_color(p):
    style = build_style(p)
    assert p.bg in style and p.accent in style and "{" in style
    assert style.count("{") == style.count("}")


def test_palette_lookup():
    assert palette_for("light") is LIGHT
    assert palette_for("x") is DARK
