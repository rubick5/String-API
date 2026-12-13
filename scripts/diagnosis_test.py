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
    """Apply each of change["edits"] in order: replace edit["old"] with edit["new"] in edit["file"].
    Each old text must occur exactly once in its file when its edit is applied."""
    for edit in change["edits"]:
        path = work / edit["file"]
        text = path.read_text()
        count = text.count(edit["old"])
        if count != 1:
            raise ValueError(f'{change["id"]}: old text found {count} times in {edit["file"]}, expected 1')
        path.write_text(text.replace(edit["old"], edit["new"]))


def changed_files(change):
    return sorted({edit["file"] for edit in change["edits"]})


def run_tests(work):
    """Run pytest in the work copy, write report.xml there, and return (passed, report_xml)."""
    report_path = work / "report.xml"
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--junitxml={report_path}"],
        cwd=work, capture_output=True, text=True,
    )
    return result.returncode == 0, report_path.read_text()


def input_tokens(usage):
    """Total input: uncached + written to cache + read from cache."""
    return sum(usage.get(k) or 0 for k in
               ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))


def write_results(results, json_path, md_path):
    """Rewrite both result files from scratch, so they are valid and complete after every change."""
    json_path.write_text(json.dumps(results, indent=2) + "\n")

    sections = [f"# Diagnosis run {json_path.stem.removeprefix('run-')}\n"]
    for r in results:
        sections.append(
            f"## {r['id']}\n\n"
            f"**Files:** {', '.join(r['files'])}  \n"
            f"**Function:** {r['function']}  \n"
            f"**Bug:** {r['note']}\n\n"
            f"### Diff (app/ only)\n\n```diff\n{r['diff'].rstrip() or '(empty: nothing changed in app/)'}\n```\n\n"
            f"### AI diagnosis\n\n{r['answer'].strip()}\n"
        )

    # usage table at the end of the report
    table = ["## Usage\n", "| Bug | Stop reason | Input tokens | Output tokens |", "|---|---|---:|---:|"]
    for r in results:
        table.append(f"| {r['id']} | {r['stop_reason']} | {r['total_input_tokens']:,} | {r['output_tokens']:,} |")
    total_in = sum(r["total_input_tokens"] for r in results)
    total_out = sum(r["output_tokens"] for r in results)
    table.append(f"| **Total** | | **{total_in:,}** | **{total_out:,}** |")
    sections.append("\n".join(table) + "\n")

    md_path.write_text("\n---\n\n".join(sections))


def main():
    changes = load_changes()

    # one pair of files per run, so runs can be compared later:
    # a readable .md report and an indented .json for scoring scripts
    RESULTS_DIR.mkdir(exist_ok=True)
    run_name = f"run-{datetime.now():%Y%m%d-%H%M%S}"
    json_path = RESULTS_DIR / f"{run_name}.json"
    md_path = RESULTS_DIR / f"{run_name}.md"
    results = []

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

            # get the git diff, limited to app/ like ai_pipeline.yaml
            diff = git("diff", "--", "app/", cwd=work)

            # run the tests to produce the report.xml
            passed, report = run_tests(work)
            if passed:
                print(f'{change["id"]}: tests still pass, so this change breaks nothing')
            else:
                print(f'{change["id"]}: tests fail, ready to diagnose')

                # diagnose the bugs, record metrics about ai's success
                prompt = ai_diagnose.build_prompt(report, diff)
                answer, stop_reason, usage = ai_diagnose.diagnose(prompt)

                # rewrite the files after every change, so a crash loses nothing
                results.append({
                    "id": change["id"],
                    "files": changed_files(change),
                    "function": change["function"],
                    "note": change["note"],
                    "diff": diff,
                    "answer": answer,
                    "stop_reason": stop_reason,
                    "total_input_tokens": input_tokens(usage),   # uncached + cache write + cache read
                    "output_tokens": usage.get("output_tokens") or 0,  # includes thinking
                    "usage": usage,                               # the raw usage dict from the API
                })
                write_results(results, json_path, md_path)

            # undo the change so the next one starts from the clean baseline
            git("reset", "-q", "--hard", cwd=work)
            (work / "report.xml").unlink(missing_ok=True)

    print(f"Results written to {md_path} and {json_path}")


if __name__ == "__main__":
    main()
