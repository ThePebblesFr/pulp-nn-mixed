#!/usr/bin/env python3
"""Restore `pi_cl_team_barrier();` calls previously commented out by
`scripts/remove_pi_cl_barrier.py`.

Behaviors:
- Dry-run (default): lists files that would be restored and how.
- --apply: actually performs restoration.
- By default it prefers restoring the original `.bak` file (created by the
  remove script). If no `.bak` is available and `--uncomment-if-no-bak` is set,
  it will attempt to uncomment lines of the form `// pi_cl_team_barrier();`.
- Creates a rollback backup for each file it modifies: original filename with
  suffix `.restored.bak` (so you can undo the restore if needed).

Examples:
  python3 scripts/restore_pi_cl_barrier.py           # dry-run
  python3 scripts/restore_pi_cl_barrier.py --apply   # perform restore using .bak files
  python3 scripts/restore_pi_cl_barrier.py --apply --uncomment-if-no-bak  # also uncomment when no .bak exists
"""

from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path
import sys

COMMENT_RE = re.compile(r"^(?P<indent>\s*)//\s*(?P<body>pi_cl_team_barrier\s*\(\s*\)\s*;\s*)$")
BAK_SUFFIX = ".c.bak"  # matches how the other script created backups (via with_suffix)


def find_candidate_files(root: Path):
    """Return a list of files that either have commented barriers or .bak available."""
    root = Path(root)
    candidates = []
    xpulp = root / "XpulpV2"
    if not xpulp.exists():
        return []

    for bitdir in (xpulp / "32bit", xpulp / "64bit"):
        src = bitdir / "src"
        if not src.exists():
            continue
        for f in src.rglob("pulp_nn_*.c"):
            # check if file either has commented barrier or .bak exists
            text = f.read_text(encoding="utf-8", errors="replace")
            has_commented = bool(COMMENT_RE.search(text))
            bak = f.with_suffix(f.suffix + ".bak")
            has_bak = bak.exists()
            if has_commented or has_bak:
                candidates.append((f, has_commented, has_bak))
    return sorted(candidates, key=lambda x: str(x[0]))


def restore_from_bak(path: Path, rollback: bool = True):
    bak = path.with_suffix(path.suffix + ".bak")
    if not bak.exists():
        raise FileNotFoundError(f"Backup {bak} not found")
    if rollback:
        rb = path.with_suffix(path.suffix + ".restored.bak")
        shutil.copy2(path, rb)
    shutil.copy2(bak, path)


def uncomment_barriers(path: Path, rollback: bool = True) -> int:
    """Uncomment barrier lines. Returns number of replacements made."""
    text = path.read_text(encoding="utf-8", errors="replace")
    matches = list(COMMENT_RE.finditer(text))
    if not matches:
        return 0
    if rollback:
        rb = path.with_suffix(path.suffix + ".restored.bak")
        shutil.copy2(path, rb)
    def repl(m: re.Match) -> str:
        return f"{m.group('indent')}{m.group('body')}"
    new_text = COMMENT_RE.sub(repl, text)
    path.write_text(new_text, encoding="utf-8")
    return len(matches)


def main(argv=None):
    p = argparse.ArgumentParser(description="Restore pi_cl_team_barrier() lines")
    p.add_argument("--root", default=".", help="Repository root (default: current dir)")
    p.add_argument("--apply", action="store_true", help="Apply changes; otherwise run a dry-run")
    p.add_argument("--uncomment-if-no-bak", action="store_true", help="Uncomment commented barriers when no .bak exists")
    p.add_argument("--no-rollback", action="store_true", help="Do not create rollback .restored.bak backups before modifying files")
    p.add_argument("--files", nargs="*", help="Optional list of specific files to operate on (relative to root). If omitted, operate on all candidates")
    args = p.parse_args(argv)

    root = Path(args.root)
    candidates = find_candidate_files(root)

    # If user provided specific files, filter candidates accordingly
    if args.files:
        wanted = set(str((root / Path(f)).resolve()) for f in args.files)
        candidates = [c for c in candidates if str(c[0].resolve()) in wanted]

    if not candidates:
        print("No candidate files found to restore.")
        return 0

    total = 0
    modified = []

    for f, has_commented, has_bak in candidates:
        action = None
        if has_bak:
            action = "restore-from-bak"
        elif has_commented and args.uncomment_if_no_bak:
            action = "uncomment"
        else:
            action = "skip"

        if not args.apply:
            if action == "restore-from-bak":
                print(f"Would restore from bak: {f}")
            elif action == "uncomment":
                print(f"Would uncomment barriers in: {f}")
            else:
                print(f"Would skip (no .bak and --uncomment-if-no-bak not set): {f}")
            continue

        # APPLY MODE
        try:
            if action == "restore-from-bak":
                restore_from_bak(f, rollback=not args.no_rollback)
                modified.append((f, "restored-from-bak"))
                total += 1
            elif action == "uncomment":
                n = uncomment_barriers(f, rollback=not args.no_rollback)
                if n:
                    modified.append((f, f"uncommented ({n})"))
                    total += n
            else:
                # nothing to do
                pass
        except Exception as e:
            print(f"ERROR processing {f}: {e}")

    # summary
    if not args.apply:
        print(f"\nDry-run summary: {len(candidates)} candidate files found.")
    else:
        print(f"\nApplied changes. Files affected: {len(modified)}. Total replacements/restores: {total}")
        if not args.no_rollback:
            print("Rollback backups (.restored.bak) created for modified files.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
