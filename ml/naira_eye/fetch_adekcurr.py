"""Download ADEKCURR-DB, a public set of Nigerian banknote photos.

Source: ADEKCURR-DB on Mendeley Data, doi 10.17632/ywdtdzb99t.1, licensed
CC BY 4.0 (credit the authors, link the licence, say what was changed).
580 photos of all eight denominations, front and back, backgrounds cropped.

Files are written into the layout split_notes.py expects:

    data/naira_notes/N500/adek500_10__front.jpg

Front and back photos that share an index ("500-front-10", "500-back-10")
are treated as one physical note so they always land in the same split.
Every download is checked against the SHA256 hash Mendeley publishes.

Usage: python ml/naira_eye/fetch_adekcurr.py [--out data/naira_notes]
"""

from __future__ import annotations

import argparse
import hashlib
import re
import time
from pathlib import Path

import httpx

DATASET = "https://data.mendeley.com/public-api/datasets/ywdtdzb99t"
VERSION = 1
_NAME = re.compile(r"(\d+)\D*(front|back)\D*(\d+)", re.IGNORECASE)
HEADERS = {"User-Agent": "nairavoice-dataset-fetch/0.1", "Accept": "application/json"}


def target_name(folder: str, filename: str) -> tuple[str, str] | None:
    """Map "500 naira" and "500-back-10.jpg" to ("N500", "adek500_10__back.jpg")."""
    value = re.match(r"(\d+)", folder)
    match = _NAME.search(filename)
    if not value or not match:
        return None
    naira, side, index = value.group(1), match.group(2).lower(), match.group(3)
    suffix = Path(filename).suffix.lower() or ".jpg"
    return f"N{naira}", f"adek{naira}_{index}__{side}{suffix}"


def get(http: httpx.Client, url: str, **kwargs) -> httpx.Response:
    """GET with a few retries: the Mendeley file host drops connections."""
    for attempt in range(5):
        try:
            return http.get(url, **kwargs).raise_for_status()
        except (httpx.TransportError, httpx.HTTPStatusError) as error:
            if attempt == 4 or (
                isinstance(error, httpx.HTTPStatusError) and error.response.status_code < 500
            ):
                raise
            time.sleep(2 * (attempt + 1))
    raise AssertionError("unreachable")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=Path("data/naira_notes"))
    args = parser.parse_args()

    with httpx.Client(headers=HEADERS, timeout=60, follow_redirects=True) as http:
        folders = get(http, f"{DATASET}/folders/{VERSION}").json()
        written = skipped = 0
        for folder in folders:
            params = {"folder_id": folder["id"], "version": VERSION}
            files = get(http, f"{DATASET}/files", params=params).json()
            for item in files:
                mapped = target_name(folder["name"], item["filename"])
                if mapped is None:
                    print(f"skip {folder['name']}/{item['filename']}: name not understood")
                    skipped += 1
                    continue
                label, name = mapped
                path = args.out / label / name
                details = item["content_details"]
                if (
                    path.exists()
                    and hashlib.sha256(path.read_bytes()).hexdigest() == details["sha256_hash"]
                ):
                    continue
                data = get(http, details["download_url"]).content
                if hashlib.sha256(data).hexdigest() != details["sha256_hash"]:
                    raise SystemExit(f"hash mismatch for {item['filename']}")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
                written += 1
    print(f"done: {written} downloaded, {skipped} skipped, into {args.out}")


if __name__ == "__main__":
    main()
