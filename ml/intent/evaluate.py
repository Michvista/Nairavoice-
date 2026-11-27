"""Score the intent parser on the phrase sets in data/intents.

Reports accuracy per language and per intent, and lists every miss, so the
numbers in the documentation come straight from this script.

Usage: python ml/intent/evaluate.py [--split test] [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from nairavoice.intent import parse  # noqa: E402
from split_phrases import assign  # noqa: E402


def load(split: str | None) -> list[tuple[str, str, str]]:
    rows = []
    for path in sorted((ROOT / "data" / "intents").glob("*.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        lang = data["language"]
        for intent, phrases in (data.get("examples") or {}).items():
            for phrase in phrases:
                if split is None or assign(lang, phrase) == split:
                    rows.append((lang, intent, phrase))
    return rows


def evaluate(rows: list[tuple[str, str, str]]) -> dict:
    by_lang: dict[str, Counter] = defaultdict(Counter)
    by_intent: dict[str, Counter] = defaultdict(Counter)
    misses = []
    for lang, expected, phrase in rows:
        got = parse(phrase, lang).intent.value
        ok = got == expected
        by_lang[lang]["total"] += 1
        by_lang[lang]["correct"] += ok
        by_intent[expected]["total"] += 1
        by_intent[expected]["correct"] += ok
        if not ok:
            misses.append({"language": lang, "phrase": phrase, "expected": expected, "got": got})

    def rate(c: Counter) -> float:
        return round(c["correct"] / c["total"], 3) if c["total"] else 0.0

    return {
        "phrases": len(rows),
        "accuracy_by_language": {k: rate(v) for k, v in sorted(by_lang.items())},
        "accuracy_by_intent": {k: rate(v) for k, v in sorted(by_intent.items())},
        "misses": misses,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["train", "test"], default=None)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    report = evaluate(load(args.split))
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.json:
        args.json.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
