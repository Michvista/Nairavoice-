"""Text contrast from a screenshot, using the WCAG 2.1 contrast ratio."""

from __future__ import annotations

from nairavoice_auditor.checks import Issue, Severity
from nairavoice_auditor.hierarchy import Node

MIN_RATIO = 4.5


def _luminance(rgb: tuple[int, int, int]) -> float:
    def channel(value: int) -> float:
        c = value / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def region_ratio(image, bounds: tuple[int, int, int, int]) -> float | None:
    """Estimate text against background as the two most common colours."""
    x1, y1, x2, y2 = bounds
    if x2 - x1 < 4 or y2 - y1 < 4:
        return None
    crop = image.crop((x1, y1, x2, y2)).convert("RGB").quantize(colors=4).convert("RGB")
    colours = sorted(crop.getcolors(maxcolors=16) or [], reverse=True)
    if len(colours) < 2:
        return None
    return ratio(colours[0][1], colours[1][1])


def check_contrast(roots: list[Node], screenshot_path: str) -> list[Issue]:
    from PIL import Image

    issues = []
    with Image.open(screenshot_path) as image:
        for node in (n for root in roots for n in root.walk()):
            if not node.text.strip():
                continue
            value = region_ratio(image, node.bounds)
            if value is not None and value < MIN_RATIO:
                issues.append(
                    Issue(
                        "low_contrast",
                        Severity.MEDIUM,
                        f"{node.short_class} '{node.text[:30]}' at {node.bounds}",
                        node.bounds,
                        f"Text contrast is about {value:.1f}:1; low vision users need at least "
                        f"{MIN_RATIO}:1.",
                        "Darken the text or lighten the background until the ratio is at least "
                        "4.5:1 (3:1 for text 18pt and larger).",
                    )
                )
    return issues
