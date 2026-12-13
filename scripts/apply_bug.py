"""Apply one bug from breaking_changes.json to your real working copy, to try a fix by hand.

    python scripts/apply_bug.py                      # list the bug ids
    python scripts/apply_bug.py rle-compact-format   # apply one

Undo it with:  git checkout -- app tests
"""

import subprocess
import sys

from diagnosis_test import REPO_ROOT, apply_change, load_changes


def main():
    changes = {change["id"]: change for change in load_changes()}

    if len(sys.argv) != 2 or sys.argv[1] not in changes:
        print("Bug ids:\n  " + "\n  ".join(changes))
        sys.exit(0 if len(sys.argv) == 1 else 1)

    # refuse to mix a bug into uncommitted work in app/ or tests/
    dirty = subprocess.run(["git", "status", "--porcelain", "--", "app", "tests"],
                           cwd=REPO_ROOT, capture_output=True, text=True).stdout
    if dirty:
        sys.exit("app/ or tests/ has uncommitted changes. Commit or undo them first:\n" + dirty)

    apply_change(REPO_ROOT, changes[sys.argv[1]])
    print(f"Applied {sys.argv[1]}. Undo with: git checkout -- app tests")


if __name__ == "__main__":
    main()
