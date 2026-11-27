"""Parse a UI Automator window dump into nodes with sizes in dp."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

_BOUNDS = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")


@dataclass
class Node:
    index_path: str
    cls: str
    text: str
    content_desc: str
    hint: str
    resource_id: str
    clickable: bool
    focusable: bool
    password: bool
    enabled: bool
    bounds: tuple[int, int, int, int]
    children: list[Node] = field(default_factory=list)

    @property
    def width_px(self) -> int:
        return self.bounds[2] - self.bounds[0]

    @property
    def height_px(self) -> int:
        return self.bounds[3] - self.bounds[1]

    @property
    def short_class(self) -> str:
        return self.cls.rsplit(".", 1)[-1]

    @property
    def own_label(self) -> str:
        return (self.content_desc or self.text or self.hint).strip()

    def descendant_text(self) -> str:
        parts = [self.own_label] + [c.descendant_text() for c in self.children]
        return " ".join(p for p in parts if p).strip()

    def walk(self):
        yield self
        for child in self.children:
            yield from child.walk()


def _flag(element: ET.Element, name: str) -> bool:
    return element.get(name, "false") == "true"


def _node(element: ET.Element, path: str) -> Node:
    match = _BOUNDS.match(element.get("bounds", "[0,0][0,0]"))
    bounds = tuple(int(v) for v in match.groups()) if match else (0, 0, 0, 0)
    node = Node(
        index_path=path,
        cls=element.get("class", ""),
        text=element.get("text", ""),
        content_desc=element.get("content-desc", ""),
        hint=element.get("hint", ""),
        resource_id=element.get("resource-id", ""),
        clickable=_flag(element, "clickable") or _flag(element, "long-clickable"),
        focusable=_flag(element, "focusable"),
        password=_flag(element, "password"),
        enabled=element.get("enabled", "true") == "true",
        bounds=bounds,  # type: ignore[arg-type]
    )
    node.children = [
        _node(child, f"{path}/{i}") for i, child in enumerate(element) if child.tag == "node"
    ]
    return node


def parse_dump(xml_text: str) -> list[Node]:
    """Return the root nodes of every window in the dump."""
    root = ET.fromstring(xml_text)
    return [_node(el, str(i)) for i, el in enumerate(root) if el.tag == "node"]
