#!/usr/bin/env python3
"""Tool to comment out or remove `pi_cl_team_barrier();` calls in source files.

Searches under XpulpV2/32bit and XpulpV2/64bit for files matching
`pulp_nn_*.c` and either comments out or removes lines containing
`pi_cl_team_barrier();`.

Usage:
  ./scripts/remove_pi_cl_barrier.py [--root PATH] [--apply] [--remove] [--no-backup]

Options:
  --root PATH    Root folder to search (default: repository root / current dir)
  --apply        Actually modify files. Without this flag the script will do a dry-run and show changes.
  --remove       Remove matching lines instead of commenting them out.
  --no-backup    Do not create .bak backups before modifying files.

The default behavior is to create a backup file and comment out the
matching lines, preserving indentation and formatting.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path
import shutil
import sys

PATTERN = "pulp_nn_*.c"
MATCH_RE = re.compile(r"^(?P<indent>\s*)(?P<body>pi_cl_team_barrier\s*\(\s*\)\s*;\s*)$")


def find_files(root: Path):
    files = []
    for bitdir in (root / "XpulpV2").glob("*/src"):
        # recursively search inside the src/ tree
        files.extend(bitdir.rglob(PATTERN))
    return sorted(files)


def process_file(path: Path, do_remove: bool, do_apply: bool, backup: bool) -> tuple[int, list[tuple[int, str]]]:
    """Return (number_of_matches, list_of_(lineno, old_line))"""
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()

    matches: list[tuple[int, str]] = []
    for i, line in enumerate(lines):
        if MATCH_RE.match(line):
            matches.append((i + 1, line))

    if not matches:
        return 0, []

    if not do_apply:
        return len(matches), matches

    # create backup
    if backup:
        bak = path.with_suffix(path.suffix + ".bak")
        shutil.copy2(path, bak)

    # produce new lines
    new_lines = []
    for i, line in enumerate(lines):
        m = MATCH_RE.match(line)
        if m:
            if do_remove:
                # skip this line entirely
                continue
            else:
                indent = m.group("indent")
                body = m.group("body").rstrip()
                commented = indent + "// " + body
                new_lines.append(commented)
        else:
            new_lines.append(line)

    path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    return len(matches), matches


def main(argv=None):
    p = argparse.ArgumentParser(description="Comment out or remove pi_cl_team_barrier() in pulp_nn_*.c files")
    p.add_argument("--root", default=".", help="Root path to repository (default: current dir)")
    p.add_argument("--apply", action="store_true", help="Apply changes. Otherwise perform dry-run")
    p.add_argument("--remove", action="store_true", help="Remove matching lines instead of commenting them out")
    p.add_argument("--no-backup", action="store_true", help="Do not create .bak backup files")
    args = p.parse_args(argv)

    root = Path(args.root)
    if not (root / "XpulpV2").exists():
        print(f"Error: {root / 'XpulpV2'} does not exist", file=sys.stderr)
        return 2

    files = find_files(root)
    if not files:
        print("No matching files found.")
        return 0

    total_matches = 0
    changed_files = []

    for f in files:
        n, matches = process_file(f, do_remove=args.remove, do_apply=args.apply, backup=not args.no_backup)
        if n:
            total_matches += n
            if args.apply:
                changed_files.append((f, n))
                print(f"Modified: {f} ({n} change{'s' if n!=1 else ''})")
            else:
                print(f"Would change: {f} ({n} match{'es' if n!=1 else ''})")
                for lineno, line in matches:
                    print(f"  line {lineno}: {line.strip()}")

    print("\nSummary:")
    if args.apply:
        print(f"  Files modified: {len(changed_files)}")
        print(f"  Total matches changed: {total_matches}")
    else:
        print(f"  Files that would be changed: {sum(1 for f in files if process_file(f, do_remove=args.remove, do_apply=False, backup=True)[0])}")
        print(f"  Total matches: {total_matches}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
