"""Turn screen results into a one page HTML report a bank manager can read."""

from __future__ import annotations

import base64
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from jinja2 import Environment, PackageLoader, select_autoescape

from nairavoice_auditor.checks import Issue, Severity, score


@dataclass
class ScreenResult:
    name: str
    issues: list[Issue]
    screenshot: Path | None = None
    score: int = field(init=False)

    def __post_init__(self) -> None:
        self.score = score(self.issues)

    @property
    def screenshot_data(self) -> str | None:
        if self.screenshot is None or not self.screenshot.exists():
            return None
        return base64.b64encode(self.screenshot.read_bytes()).decode()


def summary(screens: list[ScreenResult]) -> dict:
    issues = [i for s in screens for i in s.issues]
    by_code = Counter(i.code for i in issues)
    overall = round(sum(s.score for s in screens) / len(screens)) if screens else 100
    blocking = sum(1 for i in issues if i.severity == Severity.HIGH)
    return {
        "overall": overall,
        "screens": len(screens),
        "issues": len(issues),
        "blocking": blocking,
        "top": by_code.most_common(3),
    }


def render(app_name: str, screens: list[ScreenResult]) -> str:
    env = Environment(
        loader=PackageLoader("nairavoice_auditor", "templates"),
        autoescape=select_autoescape(["html"]),
    )
    return env.get_template("report.html").render(
        app_name=app_name, screens=screens, summary=summary(screens)
    )
