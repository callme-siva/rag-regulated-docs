"""Unit tests for UI palette contrast ratios."""

import pytest

from knowledgeops.ui.palette import PALETTE, contrast_ratio


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_palette_contrast_ratios(theme: str) -> None:
    colors = PALETTE[theme]
    surface = colors["surface"]

    text_roles = ["text", "muted", "accent", "ok", "warn", "danger"]
    for role in text_roles:
        color = colors[role]
        ratio = contrast_ratio(color, surface)
        msg = f"Contrast for {theme}.{role} ({color}) against surface ({surface}) is {ratio:.2f}"
        assert ratio >= 4.5, msg
