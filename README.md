# Can an AI fix failing CI tests by itself?

This repo is a small FastAPI service with string operations (reverse, rot13, pig latin and so on). It's used as a testbed for one question:

> **When CI tests fail, can an AI find out why and fix it?**

## The finding: an agent beats a single API call

Two approaches were tried, **using the same model, Claude Haiku 5.5**:

1. **A single API call.** CI sends the failing tests and the diff since the last passing commit, and gets back a written diagnosis with a suggested fix.
2. **An agent (Claude Code).** It gets the same failing tests and diff, but it can also open files, search the code, edit, and run `pytest`. The workflow then commits its fix and opens a pull request.

The single call is cheap and very good at naming the cause. But its fixes break down whenever the code it needs isn't in the prompt: it has to guess what that code looks like. The agent doesn't have that problem, because it opens the code and reads it.

| | Single API call | Agent |
|---|---|---|
| **A change that breaks code the diff doesn't show** (`rle-compact-format`: the encoder changed, the decoder broke) | Named the cause correctly, but **guessed** what the decoder looks like. Its suggested code doesn't match the real decoder, so it can't be applied. | Opened the real decoder, changed one token (`count or 0` → `count or 1`) and ran the tests: all 187 pass. Fixed by hand in 31 s, and again in CI ([PR #2](https://github.com/rubick5/String-API/pull/2), merged). |
| **19 bugs, one at a time** | Found the cause of all 19. About 16 of the fixes could be applied as written; the 3 misses all needed code that wasn't in the prompt. | Not run yet (see [What's next](#whats-next)). |
| **17 bugs at once, 29 failing tests** | Not run | Fixed everything, including spotting that 3 of the failures were broken tests (and fixing those in the tests, not the code). 188 passed. [PR #3](https://github.com/rubick5/String-API/pull/3), merged. |
| **14 bugs at once, 27 failing tests, one commit per fix** | Not run | 14 commits, one per cause, with the test fixes kept separate. Approved, `approval-tests` passed, merged. [PR #5](https://github.com/rubick5/String-API/pull/5). |
| **What you get** | Text in the CI step summary | A pull request with the fix and an explanation |

**How solid is this?** It's strong evidence, not a controlled experiment:
- **The two approaches haven't been run on the same test set.** The API call was measured on single bugs, and the agent mostly on many bugs at once. The hand run and PR #2 are the one direct match, on the same bug. Adding an agent mode to the benchmark is the next step.
- **The agent could see the answer key.** The bug definitions (`scripts/breaking_changes.json`) and this README are in the repo the agent works in. In PR #4, the agent said outright that it used `breaking_changes.json` as a reference. Whether earlier runs looked at it is unknown, because those runs didn't save a trace. Future runs need to hide it.
- **It's one small codebase and a handful of runs.**

The rest of this README covers how to run it, and the project's history stage by stage, including the dead ends.

## Running it

```bash
pip install -r requirements-dev.txt
pytest                                       # the app's tests
uvicorn app.main:app --reload                # the API, docs at http://127.0.0.1:8000/docs
python scripts/diagnosis_test.py             # the API-call benchmark (needs ANTHROPIC_API_KEY, ~19 API calls)
python scripts/apply_bug.py                  # list the bugs
python scripts/apply_bug.py <bug id | all>   # put bugs into your working copy; undo with: git checkout -- app tests
```

`diagnosis_test.py` writes two files per run to `results/`, which git ignores:
- **`run-<timestamp>.md`:** a readable report. For each bug: its description, the diff the AI saw, and the AI's answer. It ends with a table of stop reasons and tokens.
- **`run-<timestamp>.json`:** the same data, plus raw token usage, for scoring scripts.

To see the agent in action, push a commit that breaks a test (for example, apply a bug with `apply_bug.py` and commit it). `agent_pipeline.yaml` runs, and a PR from `github-actions[bot]` appears a few minutes later.

## Repository layout

| Path | What it is |
|---|---|
| `app/operations.py` | 22 string operations. Each registers itself with `@operation`, so the API and the tests find it automatically. Some build on others (`_words()`, `slugify` on `snake_case`, the run-length encoder and decoder) on purpose. |
| `app/main.py` | FastAPI wrapper: `/health`, `/operations`, `/transform`. |
| `tests/` | Unit tests for the operations and the API. |
| `scripts/ai_diagnose.py` | The single-API-call approach: sends the failing tests and a diff to Claude Haiku 5.5, and returns its diagnosis. |
| `scripts/breaking_changes.json` | 19 bugs. Each is one or more exact find-and-replace edits, plus the function it's in and a short description. The two RLE bugs no longer apply, because the compact RLE format is now part of `main`. |
| `scripts/diagnosis_test.py` | The benchmark: applies each bug to a temporary copy of the repo, runs the tests, asks the API, and records the answer. |
| `scripts/apply_bug.py` | Applies one bug, or `all` that don't clash, to your working copy. |
| `.github/workflows/agent_pipeline.yaml` | **CI on every push.** If tests fail, Claude Code fixes them on an `ai-fix/<sha>` branch and the workflow opens a PR. |
| `.github/workflows/approval_tests.yaml` | Runs `pytest` when a PR is approved. A ruleset on `main` requires an approval and this check to pass before merging. |
| `.github/workflows/ai_pipeline.yaml` | The single-API-call diagnosis in CI (now run by hand). |
| `.github/workflows/diagnosis_test.yaml` | Runs the benchmark on GitHub (by hand) and uploads the results. |
| `.github/workflows/pipeline.yaml` | Basic CI: runs the tests and uploads the report (by hand). |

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


### Stage 7: trying Claude Code by hand (13 Dec)

Before automating anything, Claude Code was run by hand in a terminal on the bug the API call couldn't fix properly, `rle-compact-format`. It was set to Haiku 5.5, the same model as the API call. It was told only that the tests were failing, to fix them, and to change the tests only if a test itself was wrong.

In 31 seconds it:
1. ran `pytest`,
2. looked at what had changed,
3. **opened `run_length_decode`** (the code the API call never saw),
4. found `int(count or 0)`, changed it to `or 1`, and reran the tests: 187 passed.

It also had an idea about digits in the input, **tested whether it actually helped, found it didn't, and undid it**. It reported the digit problem as an existing limitation rather than slipping in an unrelated change. Its write-up was already good enough for a pull request description.

### Stage 8: the agent in CI, opening pull requests (13 Dec)

`agent_pipeline.yaml` (`a0f247f`) runs on every push, replacing the API diagnosis, which became run-by-hand. When tests fail, it:

1. installs Claude Code (`npm install -g @anthropic-ai/claude-code`);
2. builds a prompt from the failing tests (pytest's `-q` output, which shows only failures in detail, saved with `tee`) and the diff since the last green commit;
3. pipes the prompt into `claude -p --model claude-haiku-5-5`. The agent may only read, edit and run `pytest`, and later also `git add` and `git commit`;
4. pushes the branch and opens the PR **itself**, with the agent's final message as the PR description. The agent never gets to push or open PRs. That keeps the part that can do damage in a few lines of YAML that can be reviewed.

The problems hit along the way, mostly about GitHub rather than AI:
- **The heredoc never ended** (`5011550`). The prompt's closing `EOF` was indented, so the shell never saw it.
- **"No permission to run pytest."** `--allowedTools "Bash(pytest:*)"` only allows commands that *start with* `pytest`. The agent tried `python -m pytest` and piped the output into other commands, which were refused. Telling it exactly how to run the tests fixed it (`8a304f7`).
- **"GitHub Actions is not permitted to create pull requests."** `permissions: pull-requests: write` isn't enough. A repo setting also has to allow Actions to create PRs.
- **Reruns collided** with the branch left by the failed first attempt.

[PR #1](https://github.com/rubick5/String-API/pull/1) was the first PR the agent opened (closed). [PR #2](https://github.com/rubick5/String-API/pull/2) fixed the same bug and was merged.

**Reviews gate the merge** (`84d7bfe`). PRs created with the workflow's own token deliberately don't trigger other workflows, so the agent's PR gets no CI run by itself. `approval_tests.yaml` runs `pytest` when someone **approves** the PR instead. That works because an approval is a person's action. A ruleset on `main` then requires an approval and a passing `approval-tests` check before merging, with the repo owner allowed to bypass it for their own pushes.

### Stage 9: harder tests, and one commit per fix (13 Dec)

`apply_bug.py all` (`69413b1`) applies every bug that doesn't clash with another one. Stacking bugs is a much harder test than one at a time: some interact (`title_case` broke in two ways at once), and some failing tests are actually correct while others are wrong.

- **17 bugs, 29 failing tests → [PR #3](https://github.com/rubick5/String-API/pull/3).** It fixed all 14 code bugs and correctly fixed the 3 wrong tests in the tests, not the code. It also **kept the changes that were intentional**: the new compact RLE format, and camelCase splitting in `snake_case`. To fix `slugify` without undoing the `snake_case` feature, it lower-cases the text inside `slugify`, and it explained why that's the only place where both behaviours can be kept.
- **One commit per fix** (`e15bdac`). The agent was now also allowed `git add` and `git commit`, but still not `git push`. A safety step after the agent commits anything it left uncommitted.
  - **[PR #4](https://github.com/rubick5/String-API/pull/4) (closed):** the runner had no git identity, so `git commit` failed. The agent **refused to work around the block**, staged its changes, and explained the problem in the PR. Setting the commit author with environment variables fixed it (`8b296f4`).
  - **[PR #5](https://github.com/rubick5/String-API/pull/5) (merged):** 14 bugs, 27 failing tests, fixed in **14 commits, one per cause**, with conventional messages like `fix(rot13): wrap upper-case letters modulo 26`. The 3 test fixes are separate commits. It was approved, `approval-tests` passed, and it was merged.

## Known gaps in the current pipeline

- **The answer key is visible.** `scripts/breaking_changes.json` and this README describe every bug, and the agent can read both (PR #4 says it did). They need to be removed from the agent's copy, or denied to it, before results can be trusted as blind.
- **The "last green commit" is looked up in the wrong workflow.** The diff step looks up green runs of `pipeline.yaml`, which now only runs by hand. Its last green run is old, so the diffs reach back much further than the real change. PR #3 described days-old features as part of "the commit under test".
- **The "no green commit" fallback writes to the wrong place.** It writes `diff.diff` into the repo folder instead of `$RUNNER_TEMP`.
- **The note about uncommitted changes never reaches the PR.** It's written to `pr_body.md`, but the PR description comes from `agent_output.md`.
- **The agent step can reach a GitHub token.** That step has `GH_TOKEN`, and the checkout leaves credentials in `.git/config`. Because the agent can run `pytest`, and pytest runs whatever Python is in the test files, it could in principle push. The token should only be given to the PR step, and the checkout should use `persist-credentials: false`.
- **No record of what the agent did.** Its output is plain text, so there's no record of its steps, turns or cost. `--output-format stream-json --verbose` would provide one.

## What's next

1. **Hide the answer key** from the agent in CI and in the benchmark.
2. **Add an agent mode to `diagnosis_test.py`.** Run the same bugs with the same inputs as the pipeline, with each bug committed in the temporary copy (as it would be in CI), and score automatically:
   - do the tests pass afterwards;
   - did it change the right side: `app/` for code bugs, `tests/` only when a test was wrong;
   - turns, time and cost.

   This gives the like-for-like comparison with the API call that's still missing.
3. **Save the agent's trace.** Add its steps to the PR as a collapsed list, with a line for turns and cost.
4. **Fix the gaps above,** especially the last-green lookup and keeping the token out of the agent step.
