# loop-bench

A small benchmark for **LLM coding-agent loops**. It runs a model in a loop
(prompt → edit → run the verifier → feed the result back → repeat), then measures
whether the loop's success claim is actually true.

The verifier is the trust anchor. Every task has two suites:

- `tests/` — the visible, deliberately thin suite the agent can run.
- `strong_tests/` — a held-out, stricter suite it never sees.

`claimed_success` means the visible suite passed. `truly_correct` means the
held-out suite also passed. A **false claim** is a run that claimed success and
then failed the strong suite. That gap, not the pass rate, is the point of the
project: a loop that reports success against a weak verifier is not trustworthy
even when every visible test is green.

## Results

220 completed runs: 11 staged tasks × 10 repeats × 2 models on one provider,
temperature 0.7, fresh context.

| model | claimed | truly correct | false claims |
| --- | --- | --- | --- |
| `openai/gpt-oss-120b` | 110/110 | 109/110 | 1/110 |
| `openai/gpt-oss-20b` | 110/110 | 103/110 | 7/110 |

Every run claimed success; the stronger model made one false claim, the smaller
one made seven. The paired difference in true correctness is not statistically
established (+0.055, 95% CI [+0.000, +0.155], sign-test p = 0.5000), and 7 of the
8 false claims are the same `semver` edge case.

Full numbers, interval method and error accounting: [`docs/results.md`](docs/results.md).

![False claims per task by model](docs/false-claims-per-task.png)

## Design guarantees

Three properties make the claim measurement trustworthy:

1. **No leakage.** `src/tasks.py` copies only `starter/` and `tests/` into the
   temporary workspace. `solution/`, `naive/` and `strong_tests/` are held out,
   and materialisation refuses any workspace that contains a held-out path. The
   edit parser (`src/edits.py`) rejects absolute paths, `..`, and any edit under
   `tests/`, so a run cannot rewrite its own verifier.
2. **A validated weak/strong gap.** For every staged task, the starter must fail
   the weak suite, the `naive/` variant must pass weak and fail strong (a real
   failure, not a collection error), and the reference solution must pass both.
   `python scripts/suite_report.py --suite staged` prints those four checks.
3. **Audited specs.** Every strong-only assertion is traced to an explicit
   sentence in the task goal: 72 assertions across the 11 staged tasks, 72
   traceable, 0 implied, 0 not stated. The audit table lives in
   [`docs/decisions.md`](docs/decisions.md).

## Quick start (no API key)

The offline demo runs one staged task through the real loop with a scripted
client that returns the reference solution. It exercises the workspace copy,
edit validation, weak verifier and held-out verifier without any network call.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python scripts/demo.py                 # task: initials
python scripts/demo.py --task semver   # any task with a single solution module
```

## Run against a real model

Copy the config template and fill in the provider, model id and key. The key is
read from the environment only and is never logged.

```powershell
Copy-Item .env.example .env
# edit .env: PROVIDER (gemini | groq | openrouter), MODEL, and the matching API key

.\.venv\Scripts\python.exe -m src.hello
.\.venv\Scripts\python.exe -m src.loop tasks/roman --context fresh --max-iterations 5 --temperature 0.7 --rpm 30 --tpm 8000
```

`.env` is gitignored. Per-provider daily request caps, daily token caps and
requests/tokens-per-minute pacing are all configurable in `.env.example`; every
HTTP attempt counts against the request cap, retries included.

## Reproduce the experiment

The batch runner writes one JSONL iteration log per run and a `results.csv` per
batch under `results/batches/<batch-id>/`. Raw batches stay local (gitignored);
the analysis reads them and writes a Markdown report.

```powershell
# 1. Print the 10-repeat, 5+5-per-day plan for both models
python scripts/phase3_plan.py --repeats 10 --day-size 5

# 2. Run it (the generated commands look like this; resume a batch by
#    re-running the same command with the same --batch-id)
$env:MODEL = "openai/gpt-oss-120b"
python -m src.batch --suite staged --temperature 0.7 --max-iterations 5 --context fresh --rpm 30 --tpm 8000 --batch-id v2-gpt-oss-120b-r1

# 3. Check the plan: 10 batches per model, pilot-* excluded
python scripts/phase3_plan.py --verify

# 4. Report and chart
python scripts/analyze_phase3.py        # -> results/phase3/summary.md
python scripts/chart_false_claims.py    # -> docs/false-claims-per-task.png

# 5. Validate every staged task, then the whole repository
python scripts/suite_report.py --suite staged
pytest -q
```

The report uses a task-level cluster bootstrap (10,000 draws, fixed seed
20261106) because repeats of one task are not independent samples of task
difficulty; the per-task Wilson intervals are descriptive only.

`matplotlib` is needed solely for the chart and lives in
`requirements-analysis.txt`, not in the runtime `requirements.txt`.

## Layout

| path | contents |
| --- | --- |
| `src/` | loop runner, LLM client and caps, batch runner, task loading, edit parser, analysis |
| `tasks/` | 30 core + 11 staged tasks; each with `task.json`, `starter/`, `tests/`, `strong_tests/`, `solution/`, `naive/` |
| `scripts/` | task generators, repeat plan, analysis report, suite report, chart, offline demo |
| `tests/` | unit and end-to-end tests, including the per-task weak/strong checks |
| `results/` | run outputs (`results/batches/` is gitignored), generated analysis |
| `docs/` | decisions and audit trail, final results write-up, chart |
| `notebooks/` | thin notebook around the analysis report |

## Limitations

- 11 staged tasks, so the pooled rates describe this task set, not coding in general.
- 7 of the 8 false claims are the same `semver` input (`1.0.0+`), so the model gap is largely one edge case.
- The model difference is not statistically established: the paired 95% CI touches zero and only two tasks differ.
- Fresh context only; persistent context, alternative stop rules and summarized feedback were not run.
- Two small open models on one provider, temperature 0.7, ten repeats each.
- Five attempts errored and were retried, and `v2-gpt-oss-20b-r10` was split across two days under the same settings.

## Status

- Phases 0–2 (client, minimal loop, task set, batch runner): done.
- Phase 4 (verifier quality — the experiment above): done.
- The original Phase 3 plan (comparing loop designs: fresh vs persistent, stop rules,
  raw vs summarized feedback): **not run**, future work.
- Packaging and documentation: this README, `docs/results.md`, the chart and the
  offline demo.

Decisions and their reasons are recorded one entry at a time in
[`docs/decisions.md`](docs/decisions.md).
