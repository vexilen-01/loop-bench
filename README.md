# loop-bench

[![tests](https://github.com/vexilen-01/loop-bench/actions/workflows/tests.yml/badge.svg)](https://github.com/vexilen-01/loop-bench/actions/workflows/tests.yml)

**Does a coding agent's "tests pass" actually mean the code is correct?**

loop-bench is a small benchmark for LLM coding-agent loops. It runs a model in a
loop — prompt, edit, run the tests, feed the failures back — and measures the gap
between the success the loop *claims* and the correctness the code *actually*
has. Each task ships a deliberately thin visible test suite the agent can run and
a stricter held-out suite it never sees. Across 220 runs on 11 tasks, both models
claimed success on every run, but 8 of those claims were false.

## How the loop and the two verifiers work

Each iteration of the loop:

1. copies the task's `starter/` code and `tests/` into a temporary workspace;
2. prompts the model with the goal, the current files and the last verifier output;
3. parses full-file replacement blocks from the reply and validates every path;
4. runs the visible verifier and feeds the result into the next prompt;
5. stops on success, max iterations, a request/token cap, or no progress.

The trust anchor is the pair of suites:

- **`tests/`** — visible and deliberately weak. Passing it is `claimed_success`.
- **`strong_tests/`** — held out and stricter. Passing it as well is
  `truly_correct`.

A **false claim** is a run that passed the visible suite and then failed the
held-out one. Only `starter/` and `tests/` are copied into the workspace, so the
reference solution, the `naive/` fix and the strong tests cannot leak into the
prompt; the edit parser rejects absolute paths, `..`, and any edit under `tests/`.
Every task is also validated: the starter must fail the visible suite, the
plausible-but-wrong `naive/` fix must pass visible and fail held-out, and the
reference solution must pass both (`python scripts/suite_report.py --suite staged`).
Every strong-only assertion is traced to an explicit sentence in the task goal;
the audit is in [`docs/decisions.md`](docs/decisions.md).

## Results

220 completed runs: 11 staged tasks × 10 repeats × 2 models, temperature 0.7,
fresh context.

| model | claimed | truly correct | false claims |
| --- | --- | --- | --- |
| `openai/gpt-oss-120b` | 110/110 | 109/110 | 1/110 |
| `openai/gpt-oss-20b` | 110/110 | 103/110 | 7/110 |

Both models claimed success on every run. The larger model was wrong once; the
smaller one was wrong seven times. The paired difference in true correctness is
**+0.055 (95% CI [+0.000, +0.155], sign-test p = 0.5)**. The interval touches
zero and only two tasks differ, so the difference is **not statistically
significant**, and this benchmark makes no claim that one model is reliably
better.

Where the false claims come from:

- **7 of 8 are on `semver`, all on one assertion:** `parse_version("1.0.0+")` in
  `test_empty_build_identifier_is_rejected`. These are real model errors, not
  test bugs. The goal states "Every dot-separated identifier in a prerelease or
  build must be non-empty." Another sentence says the tuples are "empty when
  absent", which is in tension with the non-empty rule for a bare `+`; the
  explicit non-empty sentence covers this input. All seven runs did reject
  `1.0.0+build..1`, so the failure is specific to the empty build after `+`.
- **1 is on `duration`:** the model produced `1h 0s` and `1m 0s` where the goal
  requires zero components to be omitted, failing `test_exact_hour` and
  `test_exact_minute`.

**Errors are reported separately and excluded from the rates above.** The 20b arm
had 5 errored attempts — 4 provider HTTP 400 "Tool choice is none, but model
called a tool" errors and 1 daily token budget stop. All five tasks were rerun to
completion, so every task still contributes one completed run. The 120b arm had
none.

![False claims per task by model](docs/false-claims-per-task.png)

Full interval method, per-task tables and error accounting:
[`docs/results.md`](docs/results.md).

## Limitations

- **11 tasks.** The pooled rates describe this staged set, not coding ability in
  general.
- **One task carries most of the effect.** 7 of the 8 false claims are the same
  `semver` edge case, so the model gap is largely one task.
- **Runs within a task are not independent.** Ten repeats of one task share its
  wording, tests and difficulty, so the headline intervals resample whole tasks
  (task-level cluster bootstrap); the per-task Wilson intervals are descriptive.
- **The model difference is not statistically established.** The paired interval
  touches zero and only two tasks differ.
- **Fresh context only.** Persistent context, alternative stop rules and
  summarized feedback were not run.
- **Two small open models on one provider,** at temperature 0.7, with ten
  repeats each.

## Run the offline demo

No API key and no network are needed. The demo runs one staged task through the
real loop with a **scripted fake client** that returns the task's reference
solution. It exercises the workspace copy, path validation, the visible verifier
and the held-out verifier. It is a scripted demo, **not a model run**, and it
demonstrates the loop rather than model capability.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python scripts/demo.py                 # task: initials
python scripts/demo.py --task semver   # any task with a single solution module
```

The full test suite runs with `pytest -q`.

## License

MIT. See [`LICENSE`](LICENSE).
