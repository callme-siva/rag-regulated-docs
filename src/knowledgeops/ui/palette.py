"""Regulated console visual palette and WCAG contrast computation."""

PALETTE: dict[str, dict[str, str]] = {
    "light": {
        "bg": "#F8F9FA",
        "surface": "#FFFFFF",
        "text": "#1A202C",
        "muted": "#4A5568",
        "accent": "#1E40AF",
        "ok": "#166534",
        "warn": "#854D0E",
        "danger": "#991B1B",
    },
    "dark": {
        "bg": "#0F172A",
        "surface": "#1E293B",
        "text": "#F1F5F9",
        "muted": "#CBD5E1",
        "accent": "#60A5FA",
        "ok": "#4ADE80",
        "warn": "#FBBF24",
        "danger": "#F87171",
    },
}


def hex_to_rgb(hex_code: str) -> tuple[float, float, float]:
    """Convert hex string '#RRGGBB' to normalized RGB floats 0..1."""
    hex_clean = hex_code.lstrip("#")
    r = int(hex_clean[0:2], 16) / 255.0
    g = int(hex_clean[2:4], 16) / 255.0
    b = int(hex_clean[4:6], 16) / 255.0
    return r, g, b


def relative_luminance(rgb: tuple[float, float, float]) -> float:
    """Calculate WCAG 2.1 relative luminance."""

    def channel_lum(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (channel_lum(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(color_hex_1: str, color_hex_2: str) -> float:
    """Calculate WCAG contrast ratio between two hex colors."""
    l1 = relative_luminance(hex_to_rgb(color_hex_1))
    l2 = relative_luminance(hex_to_rgb(color_hex_2))
    lighter = max(l1, l2)
    darker = min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def get_theme_colors(theme_type: str = "light") -> dict[str, str]:
    """Return palette dictionary for requested theme."""
    return PALETTE.get(theme_type, PALETTE["light"])
