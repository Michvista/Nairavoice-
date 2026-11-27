"""Command line entry point.

    nv-audit dump screen.xml [--screenshot screen.png] --name "Bank A" --out report.html
    nv-audit crawl --package com.example.bank --name "Bank A" --out reports/bank_a

Results on real bank apps are for research only. Publish them only as
"Bank A" to "Bank E" unless legal advice says otherwise.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from nairavoice_auditor.checks import run_all
from nairavoice_auditor.contrast import check_contrast
from nairavoice_auditor.hierarchy import parse_dump
from nairavoice_auditor.report import ScreenResult, render


def audit_screen(name: str, xml: str, density: float, screenshot: Path | None) -> ScreenResult:
    roots = parse_dump(xml)
    issues = run_all(roots, density)
    if screenshot is not None:
        issues += check_contrast(roots, str(screenshot))
    return ScreenResult(name, issues, screenshot)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="nv-audit", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    dump = sub.add_parser("dump", help="audit saved UI Automator dumps")
    dump.add_argument("xml", nargs="+", type=Path)
    dump.add_argument("--screenshot", type=Path, action="append", default=[])
    dump.add_argument("--density", type=float, default=2.75, help="device pixels per dp")
    dump.add_argument("--name", default="Bank A")
    dump.add_argument("--out", type=Path, required=True)

    crawl_cmd = sub.add_parser("crawl", help="capture and audit a live app through Appium")
    crawl_cmd.add_argument("--package", required=True)
    crawl_cmd.add_argument("--activity")
    crawl_cmd.add_argument("--appium", default="http://127.0.0.1:4723")
    crawl_cmd.add_argument("--density", type=float, default=2.75)
    crawl_cmd.add_argument("--max_screens", type=int, default=8)
    crawl_cmd.add_argument("--name", default="Bank A")
    crawl_cmd.add_argument("--out", type=Path, required=True)

    args = parser.parse_args(argv)
    if args.command == "dump":
        shots = args.screenshot + [None] * (len(args.xml) - len(args.screenshot))
        screens = [
            audit_screen(path.stem, path.read_text(encoding="utf-8"), args.density, shot)
            for path, shot in zip(args.xml, shots, strict=False)
        ]
        out = args.out
    else:
        from nairavoice_auditor.crawl import crawl

        captures = crawl(args.package, args.appium, args.out, args.max_screens, args.activity)
        screens = [audit_screen(c.name, c.xml, args.density, c.screenshot) for c in captures]
        out = args.out / "report.html"

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(args.name, screens), encoding="utf-8")
    worst = min((s.score for s in screens), default=100)
    print(f"{len(screens)} screen(s), lowest score {worst}. Report: {out}")


if __name__ == "__main__":
    main()
