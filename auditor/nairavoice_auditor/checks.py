"""Accessibility checks, modelled on the Android Accessibility Test Framework.

Each issue has a severity, the element it concerns, and a fix written for a
developer. Severity reflects what a blind customer experiences: "high" means
a task cannot be completed with TalkBack at all.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

from nairavoice_auditor.hierarchy import Node

MIN_TOUCH_DP = 48
_SECRET_ID = re.compile(r"otp|pin|token|passcode|password|cvv", re.IGNORECASE)
_EDITABLE = ("EditText", "AutoCompleteTextView", "TextInputEditText")
_IMAGE = ("ImageView", "ImageButton")


class Severity(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


PENALTY = {Severity.HIGH: 15, Severity.MEDIUM: 8, Severity.LOW: 3}


@dataclass(frozen=True)
class Issue:
    code: str
    severity: Severity
    element: str
    bounds: tuple[int, int, int, int]
    message: str
    fix: str


def _describe(node: Node) -> str:
    rid = node.resource_id.rsplit("/", 1)[-1]
    return f"{node.short_class}" + (f" #{rid}" if rid else "") + f" at {node.bounds}"


def _px_to_dp(px: int, density: float) -> float:
    return px / density


def check_missing_labels(nodes: list[Node]) -> list[Issue]:
    issues = []
    for node in nodes:
        actionable = node.clickable and node.enabled
        if not actionable or node.short_class in _EDITABLE:
            continue
        if node.descendant_text():
            continue
        issues.append(
            Issue(
                "missing_label",
                Severity.HIGH,
                _describe(node),
                node.bounds,
                'TalkBack reads this control as "button" or "unlabelled".',
                "Set contentDescription (Views) or Modifier.semantics { contentDescription } "
                "(Compose) to what the control does, for example 'Send money'.",
            )
        )
    return issues


def check_inputs(nodes: list[Node]) -> list[Issue]:
    issues = []
    for node in nodes:
        if node.short_class not in _EDITABLE:
            continue
        if node.content_desc or node.hint:
            continue
        secret = node.password or bool(_SECRET_ID.search(node.resource_id))
        issues.append(
            Issue(
                "unlabelled_otp_field" if secret else "unlabelled_input",
                Severity.HIGH if secret else Severity.MEDIUM,
                _describe(node),
                node.bounds,
                "A screen reader user cannot tell what to type here"
                + (" and cannot complete sign in or payment." if secret else "."),
                "Give the field a visible label linked with labelFor, or a hint, for example "
                "'One time password, 6 digits'. Never rely on placeholder images.",
            )
        )
    return issues


def check_touch_targets(nodes: list[Node], density: float) -> list[Issue]:
    issues = []
    for node in nodes:
        if not node.clickable or not node.enabled:
            continue
        w, h = _px_to_dp(node.width_px, density), _px_to_dp(node.height_px, density)
        if w >= MIN_TOUCH_DP and h >= MIN_TOUCH_DP:
            continue
        issues.append(
            Issue(
                "small_touch_target",
                Severity.MEDIUM,
                _describe(node),
                node.bounds,
                f"Touch target is {w:.0f} by {h:.0f} dp; the minimum is {MIN_TOUCH_DP} by "
                f"{MIN_TOUCH_DP}.",
                "Increase the padding or use minimumInteractiveComponentSize so the tappable "
                "area is at least 48 by 48 dp.",
            )
        )
    return issues


def check_unreachable(nodes: list[Node]) -> list[Issue]:
    issues = []
    for node in nodes:
        if node.clickable and node.enabled and not node.focusable:
            issues.append(
                Issue(
                    "unreachable_control",
                    Severity.HIGH,
                    _describe(node),
                    node.bounds,
                    "TalkBack cannot move focus to this control, so it can never be activated.",
                    "Make the control focusable (focusable=true or a clickable Modifier) and "
                    "avoid handling raw touch events without an accessibility action.",
                )
            )
    return issues


def check_images(nodes: list[Node], density: float) -> list[Issue]:
    issues = []
    for node in nodes:
        if node.short_class not in _IMAGE or node.content_desc or node.clickable:
            continue
        if min(_px_to_dp(node.width_px, density), _px_to_dp(node.height_px, density)) < 32:
            continue  # small decorative icons
        issues.append(
            Issue(
                "image_without_text",
                Severity.LOW,
                _describe(node),
                node.bounds,
                "A large image has no description. If it shows an amount, balance or code, "
                "screen reader users miss it.",
                "Render amounts and codes as text. Mark purely decorative images with "
                "importantForAccessibility=no.",
            )
        )
    return issues


def run_all(roots: list[Node], density: float) -> list[Issue]:
    nodes = [n for root in roots for n in root.walk()]
    return [
        *check_missing_labels(nodes),
        *check_inputs(nodes),
        *check_unreachable(nodes),
        *check_touch_targets(nodes, density),
        *check_images(nodes, density),
    ]


def score(issues: list[Issue]) -> int:
    """100 minus a penalty per issue, never below zero."""
    return max(0, 100 - sum(PENALTY[i.severity] for i in issues))
