# String operations API, and an AI that diagnoses failing tests

This started as a small FastAPI service that does string operations (reverse, rot13, pig latin and so on). It became a testbed for one question:

> **When CI tests fail, can an AI work out why and propose the right fix?**

The repo now has three parts:

1. **The app**: [app/operations.py](app/operations.py) (the string operations) and [app/main.py](app/main.py) (the HTTP layer), with tests in [tests/](tests/).
2. **A CI pipeline that asks Claude to diagnose failing tests**: [.github/workflows/ai_pipeline.yaml](.github/workflows/ai_pipeline.yaml) and [scripts/ai_diagnose.py](scripts/ai_diagnose.py).
3. **A benchmark for that diagnosis**: [scripts/diagnosis_test.py](scripts/diagnosis_test.py) breaks the code in known ways, one bug at a time, asks the AI to diagnose each one, and records the results.

## Running it

```bash
pip install -r requirements-dev.txt
pytest                                   # the app's tests
uvicorn app.main:app --reload            # the API, docs at http://127.0.0.1:8000/docs
python scripts/diagnosis_test.py         # the benchmark (needs ANTHROPIC_API_KEY, makes ~19 API calls)
```

The benchmark writes two files per run to `results/` (which git ignores):
- `run-<timestamp>.md`: a readable report. For each bug it gives the bug's description, the diff the AI was shown, and the AI's answer. A usage table at the end lists the stop reason and the tokens used per bug.
- `run-<timestamp>.json`: the same data as indented JSON, for scoring scripts.

## Repository layout

| Path | What it is |
|---|---|
| `app/operations.py` | 22 string operations. Each registers itself with `@operation`, so the API and tests find them automatically. |
| `app/main.py` | FastAPI wrapper: `/health`, `/operations`, `/transform`. |
| `tests/` | Unit tests for the operations and the API. |
| `scripts/ai_diagnose.py` | Sends the failing tests and a git diff to Claude Haiku 5.5, and returns its diagnosis. |
| `scripts/breaking_changes.json` | 19 bugs. Each is an exact find-and-replace edit (or several), plus the function the bug is in and a note on what it is. |
| `scripts/diagnosis_test.py` | The benchmark: applies each bug to a temporary copy of the repo, runs the tests, asks the AI, and records the answer. |
| `.github/workflows/pipeline.yaml` | Basic CI: runs the tests and uploads the report (run by hand). |
| `.github/workflows/ai_pipeline.yaml` | CI on every push. If tests fail, it diffs against the last green commit and puts Claude's diagnosis in the step summary. |
| `.github/workflows/diagnosis_test.yaml` | Runs the benchmark on GitHub (run by hand, to save tokens) and uploads the results. |

---

## How the project got here

### Stage 1: a basic CI pipeline (12 Dec, morning)

The project started as a small string-operations API with tests, plus a GitHub Actions workflow to run them. The first hour of commits is the usual process of getting CI working: installing dependencies, switching to `actions/checkout`, adding `ls` to see what the runner had, adding `setup-python`, fixing its version, and fixing the `pip` command.

Then came the pieces that make a failure useful to read:
- **Step summaries.** A green or red message on the run page, with the test report when tests fail.
- **A JUnit XML report** (`pytest --junitxml=report.xml`) uploaded as an artifact.

Finally, `uppercase` was **broken on purpose** (`8b70d5c`) to see what a failing pipeline looks like. That broken operation stayed broken until `d487413`, and it became the first thing the AI was asked to diagnose.

### Stage 2: an AI step for failing tests (12 Dec, midday)

The idea: when tests fail, CI already has the two things a person would look at, **the test report** and **what changed**. Hand both to an LLM and put its answer in the step summary.

- **First attempt: GitHub Models** (`ef8320d`). This used `gpt-4o-mini` through GitHub's own model endpoint, with the workflow's built-in `GITHUB_TOKEN` for authentication, so no API key was needed. It didn't work. The next commits show the debugging: printing the raw HTTP response (`d7c139c`), then a separate `curl` step that probed the endpoint directly (`12f7c2e`).
- **Switch to Claude Haiku** (`4f0d951`). The script moved to the Anthropic SDK, with an `ANTHROPIC_API_KEY` repository secret. A few fixes to the API call, the prompt and the response handling followed.

### Stage 3: which diff should the AI see? (12 Dec, afternoon)

The diff matters as much as the report, because it's how the AI knows what changed. It went through three versions:

1. **`git diff` with no arguments.** On a fresh CI checkout this is empty, because nothing has changed locally.
2. **Diff against the previous push** (`github.event.before`, `957fc3f`). This needed a `git fetch` of that commit first (`3e7f48b`), because the checkout is shallow. But if several pushes in a row are red, the previous push is already broken, so it isn't a useful baseline.
3. **Diff against the last green commit** (`13f5edf`). `gh run list` finds the newest successful run on `main`, and the diff is taken against that commit, limited to `app/`. This is the change that is most likely to contain the bug. It's still what the pipeline does today.

The prompt changed too. It went from asking for JSON to asking for **a readable answer** (`c949f4f`), because people read it in the step summary, not code. Then it was asked to **show the current snippet before the fixed one** (`af35716`).

### Stage 4: measuring how good the diagnosis is (12–13 Dec)

One broken `uppercase` says little about how well this works in general. So:

- `ai_diagnose.py` was made importable (`d61f43c`), so other scripts can call `build_prompt` and `diagnose`.
- **[scripts/breaking_changes.json](scripts/breaking_changes.json)** lists bugs as exact find-and-replace edits. Each edit must match exactly once, so a bug can't silently land in the wrong place. Each entry also records the function the bug is in and a short description, which makes it possible to check whether the AI found the right spot.
- **[scripts/diagnosis_test.py](scripts/diagnosis_test.py)** copies the repo to a temp folder and commits the copy as a fresh git baseline. Then for each bug it:
  - applies the bug,
  - takes the diff,
  - runs the tests to get the report,
  - asks the AI,
  - resets the copy with `git reset --hard`.

  Your real working copy is never touched.

The first set had 15 bugs:
- **Obvious ones**, like `capitalize()` instead of `upper()`.
- **Subtle ones.** For example, an off-by-one slice that only shows on even-length input, and `% 25` in rot13's capital-letter branch, which only shows on the "applying it twice gives the original" test.
- **Three where the test itself is wrong.** These check whether the AI blames the code too quickly.

Results were first written as JSONL. That was hard to read, so each run now produces a Markdown report plus a JSON file. A workflow runs the benchmark on GitHub (run by hand, since every run costs tokens) and uploads the results as an artifact (`b5f2199`).

**First result: 15 out of 15.** Right function and right fix every time, including all three broken tests.

### Stage 5: a perfect score means the test is too easy (13 Dec)

A perfect score suggested the benchmark was too easy, not that the approach was good. The reason is the diff: it shows exactly the line that changed, so finding the bug is close to free.

The real pipeline gets the diff since the last green commit, and that's realistic, so the diff stays. The harder case is a change that **looks sensible in the diff, but breaks code the diff doesn't show**. The codebase was too flat for that, so the operations were reworked to depend on each other (`63f4064`):

- **`_words()`**: a shared word-splitting helper, now used by four operations.
- **`run_length_decode`**: a decoder, plus a test that encoding then decoding gives back the original.
- **`slugify`**: built on top of `snake_case`.

That made room for four "hidden dependency" bugs:

| Bug | What the diff shows | What actually breaks (not in the diff) |
|---|---|---|
| `vowels-add-y` | `y` added to `VOWELS` ("y is sometimes a vowel") | `pig_latin` on "rhythm" |
| `words-helper-split` | `_words()` changed to `split()` to "ignore extra whitespace" | `title_case` loses double spaces |
| `rle-compact-format` | the encoder leaves out counts of 1, and its tests are updated to match | the decoder, so the encode-then-decode test fails |
| `snake-case-split-camel` | `snake_case` learns to split camelCase, with a new test | `slugify` turns "iPhone" into "i-phone" |

Two more changes made the benchmark match the real pipeline:
- **The diff is limited to `app/`**, like `ai_pipeline.yaml`. Bugs that only change a test now come with an **empty diff**.
- **The report only includes failing tests.** The full JUnit XML is mostly passing tests. Removing them cut the prompt from about 21 KB to 1–7 KB, without losing the totals.

Each run now also records the stop reason and token usage (`2daf1e8`).

### Stage 6: what the API-only approach can't do (13 Dec)

With all 19 bugs (run `20261213-133306`):

- **The cause was found for all 19**, including the four hidden-dependency bugs.
- **About 16 of the fixes are correct and could be applied as written.** The misses all have the same cause: the code the AI needed wasn't in its prompt.
  - **`rle-compact-format`:** it chose a valid fix (teach the decoder the new format), but it had to **guess** what the decoder looks like. Its snippet doesn't match the real code.
  - **`snake-case-split-camel`:** it correctly guessed that `slugify` uses `snake_case`, and said it was guessing. But its replacement `slugify` leaves out the punctuation stripping, so it would break `slugify`'s other test.
  - **`test-operation-count-wrong`:** with an empty diff, it couldn't tell whether an operation had gone missing or the test was wrong, so it suggested both.
- **Cost:** 23,400 input and 13,600 output tokens for all 19 bugs. That's under one cent on Haiku 5.5.

**Conclusion:** a single API call is cheap and very good at finding the cause. It falls short when the fix depends on code that isn't in the prompt.

The obvious workaround is to send whole source files, but that doesn't scale:
- Large prompts cost more. On Haiku 5.5 the price rises past 100K tokens.
- Answers get worse when the relevant code is buried in unrelated code.
- Sending just the changed files doesn't help, because what breaks is the code that *uses* the change, and that lives in other files.

The AI needs to **find its own context**: search for `run_length_decode`, open it, and read it. That's what an agent does.

## Next: an agent

The plan is to replace the single API call with **Claude Code**, a coding agent that can read, search, edit files, and run commands, and that can also run without a person (`claude -p "..."`):

1. **Try it by hand on one bug**, to see how it works.
2. **Add an agent mode to the benchmark.** The agent works in the temp copy, allowed only to read and edit files and run `pytest`, with a cap on the number of turns. Scoring then becomes automatic:
   - Do the tests pass afterwards?
   - Did it edit the right side: `app/` for a code bug, `tests/` only when the test was wrong?
   - How many turns and tokens did it take?
3. **Have the pipeline open a pull request.** The agent edits the code and writes an explanation. The workflow, not the agent, creates a branch like `ai-fix/<sha>`, pushes it, and opens the PR with that explanation as its description. That keeps the agent's permissions small.
