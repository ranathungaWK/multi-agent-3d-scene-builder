"""Prints the licence of every installed package that the program needs, for LICENCES.md."""

from __future__ import annotations

import re
from importlib import metadata


def needed(name: str, seen: dict[str, metadata.Distribution]) -> None:
    key = re.sub(r"[-_.]+", "-", name).lower()
    if key in seen:
        return
    try:
        seen[key] = metadata.distribution(name)
    except metadata.PackageNotFoundError:
        return
    for line in seen[key].requires or []:
        if "extra ==" not in line:
            needed(re.split(r"[ ;<>=!~\[(]", line, maxsplit=1)[0], seen)


def licence(package: metadata.Distribution) -> str:
    info = package.metadata
    short = info.get("License-Expression") or ""
    kinds = [c.split(" :: ")[-1] for c in info.get_all("Classifier") or [] if c.startswith("License ::")]
    text = (info.get("License") or "").strip().splitlines()
    return short or ", ".join(kinds) or (text[0][:60] if text else "see package")


def main() -> None:
    found: dict[str, metadata.Distribution] = {}
    needed("scene-builder", found)
    found.pop("scene-builder", None)
    for key in sorted(found):
        print(f"| {found[key].metadata['Name']} | {found[key].version} | {licence(found[key])} |")


if __name__ == "__main__":
    main()
