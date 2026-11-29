#!/usr/bin/env python3
"""[designed: T262] Verify the redesigned manual's images, provenance and chapter references."""

import csv
import hashlib
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
COLUMNS = ["screen", "image", "route", "reached", "png_sha256"]


def main():
    chapters = "\n".join(path.read_text(encoding="utf-8") for path in HERE.glob("*.md"))
    links = set(re.findall(r"\]\((images/[\w-]+\.png)\)", chapters))
    images = {path.relative_to(HERE).as_posix() for path in (HERE / "images").glob("*.png")}
    seen = set()
    with (HERE / "image-provenance.tsv").open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        if reader.fieldnames != COLUMNS:
            raise SystemExit("Unexpected provenance columns")
        for row in reader:
            image = row["image"]
            if image != f"images/{row['screen']}.png" or image in seen:
                raise SystemExit(f"Invalid or duplicate capture row for {image}")
            if not row["reached"] or row["route"] not in {"python/windows", "python/offscreen"}:
                raise SystemExit(f"Missing capture platform or action for {image}")
            path = HERE / image
            if image not in images or hashlib.sha256(path.read_bytes()).hexdigest() != row["png_sha256"]:
                raise SystemExit(f"Missing image or incorrect hash for {image}")
            seen.add(image)
    if not seen or seen != images or seen != links:
        raise SystemExit(f"Images and references differ: missing {sorted(images - links)}, "
                         f"dangling {sorted(links - images)}, provenance mismatch {sorted(images ^ seen)}")
    print(f"{len(seen)} redesigned captures present, hashed and referenced.")


if __name__ == "__main__":
    main()
