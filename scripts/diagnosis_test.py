import ai_diagnose
import json
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

"""
Metric ideas:
 - Finding the bugged function
 - Correcting the bug properly
 -
"""

REPO_ROOT = Path(__file__).resolve().parents[1]     # scripts/ → the repo root
CHANGES_FILE = REPO_ROOT / "scripts" / "breaking_changes.json"
RESULTS_DIR = REPO_ROOT / "results"
IGNORE = shutil.ignore_patterns(
    ".git", ".venv", "mutants", "__pycache__", ".pytest_cache", "*.pyc", "results"
)


def git(*args, cwd):
    result = subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)
    return result.stdout


def load_changes():
    with open(CHANGES_FILE) as f:
        return json.load(f)


def apply_change(work, change):
    """Replace change["old"] with change["new"] in change["file"]. The old text must occur exactly once."""
    path = work / change["file"]
    text = path.read_text()
    count = text.count(change["old"])
    if count != 1:
        raise ValueError(f'{change["id"]}: old text found {count} times in {change["file"]}, expected 1')
    path.write_text(text.replace(change["old"], change["new"]))


def run_tests(work):
    """Run pytest in the work copy, write report.xml there, and return (passed, report_xml)."""
    report_path = work / "report.xml"
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--junitxml={report_path}"],
        cwd=work, capture_output=True, text=True,
    )
    return result.returncode == 0, report_path.read_text()


def main():
    changes = load_changes()

    # one file per run, so runs can be compared later
    RESULTS_DIR.mkdir(exist_ok=True)
    results_path = RESULTS_DIR / f"results-{datetime.now():%Y%m%d-%H%M%S}.jsonl"

    # copy the repo out to a temporary folder
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "repo"
        shutil.copytree(REPO_ROOT, work, ignore=IGNORE)

        # fresh git repo in the copy, so each diff shows only the one bug-making change
        git("init", "-q", cwd=work)
        git("add", "-A", cwd=work)
        git("-c", "user.name=diagnosis", "-c", "user.email=diagnosis@localhost",
            "commit", "-q", "-m", "baseline", cwd=work)

        passed, _ = run_tests(work)
        if not passed:
            sys.exit("Tests fail before any change is applied; fix the baseline first.")

        for change in changes:
            # apply bug-making changes
            apply_change(work, change)

            # get the git diff
            diff = git("diff", cwd=work)

            # run the tests to produce the report.xml
            passed, report = run_tests(work)
            if passed:
                print(f'{change["id"]}: tests still pass, so this change breaks nothing')
            else:
                print(f'{change["id"]}: tests fail, ready to diagnose')

                # diagnose the bugs, record metrics about ai's success
                prompt = ai_diagnose.build_prompt(report, diff)
                answer = ai_diagnose.diagnose(prompt)

                # one JSON line per change, written straight away so a crash loses nothing
                record = {
                    "id": change["id"],
                    "file": change["file"],
                    "function": change["function"],
                    "note": change["note"],
                    "diff": diff,
                    "answer": answer,
                }
                with open(results_path, "a") as f:
                    f.write(json.dumps(record) + "\n")

            # undo the change so the next one starts from the clean baseline
            git("reset", "-q", "--hard", cwd=work)
            (work / "report.xml").unlink(missing_ok=True)

    print(f"Results written to {results_path}")


if __name__ == "__main__":
    main()
