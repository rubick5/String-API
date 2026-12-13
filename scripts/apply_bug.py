"""Apply bugs from breaking_changes.json to your real working copy, to try fixes by hand.

    python scripts/apply_bug.py                      # list the bug ids
    python scripts/apply_bug.py rle-compact-format   # apply one
    python scripts/apply_bug.py all                  # apply every bug that doesn't clash with an earlier one

Undo it with:  git checkout -- app tests
"""

import subprocess
import sys

from diagnosis_test import REPO_ROOT, load_changes


def try_apply(change, files):
    """Apply all of a change's edits to the in-memory files, or none of them.
    Returns the updated files, or None if an edit's old text isn't found exactly once."""
    staged = dict(files)
    for edit in change["edits"]:
        path = edit["file"]
        text = staged.get(path, (REPO_ROOT / path).read_text())
        if text.count(edit["old"]) != 1:
            return None
        staged[path] = text.replace(edit["old"], edit["new"])
    return staged


def main():
    changes = {change["id"]: change for change in load_changes()}

    if len(sys.argv) != 2 or (sys.argv[1] != "all" and sys.argv[1] not in changes):
        print("Bug ids (or 'all'):\n  " + "\n  ".join(changes))
        sys.exit(0 if len(sys.argv) == 1 else 1)

    # refuse to mix bugs into uncommitted work in app/ or tests/
    dirty = subprocess.run(["git", "status", "--porcelain", "--", "app", "tests"],
                           cwd=REPO_ROOT, capture_output=True, text=True).stdout
    if dirty:
        sys.exit("app/ or tests/ has uncommitted changes. Commit or undo them first:\n" + dirty)

    wanted = list(changes) if sys.argv[1] == "all" else [sys.argv[1]]
    files, applied, skipped = {}, [], []
    for bug_id in wanted:
        result = try_apply(changes[bug_id], files)
        if result is None:
            skipped.append(bug_id)
        else:
            files = result
            applied.append(bug_id)

    for path, text in files.items():
        (REPO_ROOT / path).write_text(text)

    if applied:
        print("Applied:\n  " + "\n  ".join(applied))
    if skipped:
        print("Skipped (the code they change was already changed by an earlier bug, or isn't in the file):\n  "
              + "\n  ".join(skipped))
    if applied:
        print("Undo with: git checkout -- app tests")
    if not applied:
        sys.exit(1)


if __name__ == "__main__":
    main()
