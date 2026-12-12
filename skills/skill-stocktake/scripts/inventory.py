#!/usr/bin/env python3
"""Inventory explicit current-host skill roots; no home/cache discovery or writes."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path


def _scalar(first: str, tail: list[str]) -> str:
    """Read the flat descriptive scalars used by SKILL.md, without executing YAML."""
    block = first in {">", ">-", ">+", "|", "|-", "|+"}
    parts = [] if block else [first]
    for line in tail:
        if line and not line[0].isspace():
            break
        if not block and line.lstrip().startswith("#"):
            continue
        parts.append(line.strip())
    if block and first.startswith("|"):
        return "\n".join(parts).strip()

    # A wrapped plain value starts on the key line. Fold its continuation
    # like a > block. Empty lines delimit paragraphs, sibling keys end it.
    if not block and not first.startswith(("'", '"')):
        parts = [re.split(r"\s+#", part, maxsplit=1)[0] for part in parts]
    value = re.sub(r"\n+", lambda m: " " if len(m[0]) == 1 else m[0][1:],
                   "\n".join(parts)).strip()
    if not block and len(value) >= 2 and value[0] == value[-1]:
        if value[0] == "'":
            return value[1:-1].replace("''", "'")
        if value[0] == '"':
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                return value[1:-1]
    return value


def metadata(text: str) -> dict[str, str]:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if not text.startswith("---\n"):
        return {}
    front = text.split("\n---", 1)[0].splitlines()[1:]
    result: dict[str, str] = {}
    for index, line in enumerate(front):
        match = re.match(r"^(name|description):\s*(.*)$", line)
        if match:
            key, first = match.groups()
            result[key] = _scalar(first.strip(), front[index + 1:])
    return result


def resource_manifest(root: Path, skill_file: Path) -> dict[str, str]:
    result = {}
    for path in sorted(root.rglob("*")):
        if path == skill_file or any(part in {"__pycache__", ".pytest_cache", ".DS_Store"}
                                     for part in path.relative_to(root).parts):
            continue
        if path.is_symlink():
            digest = hashlib.sha256(b"symlink:" + os.fsencode(os.readlink(path)))
        elif path.is_file():
            digest = hashlib.sha256()
            with path.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(chunk)
        else:
            continue
        result[str(path.relative_to(root))] = digest.hexdigest()
    return result


def inventory(roots: list[Path], files: list[Path]) -> dict:
    selected: set[Path] = set()
    scope = []
    for original in roots:
        root = original.expanduser().resolve(strict=True)
        if not root.is_dir():
            raise ValueError(f"Not a skill directory: {original}")
        # Plugin cache roots would include inactive versions; require exact files.
        if "cache" in root.parts and "plugins" in root.parts:
            raise ValueError("For plugin caches pass exact active SKILL.md files via --file")
        found = {p.resolve() for p in root.rglob("SKILL.md") if p.is_file()}
        selected.update(found)
        scope.append({"requested": str(original), "resolved": str(root), "copies": len(found)})
    for original in files:
        file = original.expanduser().resolve(strict=True)
        if not file.is_file() or file.name != "SKILL.md":
            raise ValueError(f"Not a SKILL.md file: {original}")
        selected.add(file)
    items = []
    groups: dict[str, list[str]] = {}
    packages: dict[str, list[str]] = {}
    for file in sorted(selected):
        raw = file.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        text = raw.decode("utf-8")
        info = metadata(text)
        resources = resource_manifest(file.parent, file)
        package_sha = hashlib.sha256(json.dumps({"body": sha, "resources": resources},
                                               sort_keys=True).encode()).hexdigest()
        items.append({"path": str(file), **info, "sha256": sha, "bytes": len(raw),
                      "lines": len(text.splitlines()), "resources": sorted(resources),
                      "resource_sha256": resources, "package_sha256": package_sha,
                      "enabled": "unknown", "usage": "unknown"})
        groups.setdefault(sha, []).append(str(file))
        packages.setdefault(package_sha, []).append(str(file))
    return {"schema_version": 1, "evaluated_at": datetime.now(timezone.utc).isoformat(),
            "coverage": "static-inventory", "roots": scope,
            "copies": len(items), "distinct_bodies": len(groups),
            "distinct_packages": len(packages), "skills": items,
            "duplicates": [paths for paths in groups.values() if len(paths) > 1]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", action="append", type=Path, default=[])
    parser.add_argument("--file", action="append", type=Path, default=[])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not args.root and not args.file:
        parser.error("Select at least one explicit current root or file")
    try:
        result = inventory(args.root, args.file)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
