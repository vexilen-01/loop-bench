# Phase 3 — loop-design comparison plan (draft)

Status: **proposal, not started.** No API calls or batch runs have been made for this phase.

## The question

Holding the tasks, the models and the two verifiers fixed, does the loop's design change:

1. how often it reaches a green visible suite (**claimed success**), and
2. what that costs (iterations, requests, tokens, wall time)?

It **cannot** change how often a claim is false. The loop stops the moment the visible
suite passes, so any design that still stops on visible success never sees the held-out
failure. Phase 3 is therefore a cost-and-reach study, not a verifier-quality study. The
Phase 4 result stays the project's headline.

## What the Phase 4 data implies for power

- 220 completed runs: **214 (97.3%) stopped after one iteration**, 6 after two.
- Every run claimed success.
- With almost no multi-iteration runs, context mode and feedback style have little room
  to act. Any correctness difference between arms will be small and hard to detect with
  11 tasks.

That is a ceiling effect, not a flaw in the arms. This plan is therefore a **pilot**: it
estimates cost and checks feasibility, and it pre-registers that a null correctness
result is the likely outcome.

## Arms

One factor at a time against the Phase 4 baseline, so each contrast has one
interpretation.

| arm | context | feedback | max iterations | no-progress stop | new runs |
| --- | --- | --- | ---: | --- | ---: |
| baseline | fresh | raw | 5 | 2 | 0 (reuse Phase 4) |
| persistent | persistent | raw | 5 | 2 | 110 |
| summary | fresh | summarized | 5 | 2 | 110 |
| long | fresh | raw | 10 | off | 110 |

- **Baseline** = the 220 Phase 4 runs (10 repeats per task per model). Reusing them costs
  nothing and anchors every contrast.
- **summary** replaces the raw pytest output with a compact digest: failing test names,
  the first assertion line per failure, and pass/fail counts, capped at about 1,200
  characters.
- **long** removes the no-progress stop and doubles the iteration ceiling, to test
  whether the baseline stops too early. Phase 4 never hit the iteration ceiling, so this
  arm checks that assumption rather than assuming it.

## Sample size and budget

- 11 staged tasks × 5 repeats × 2 models = 110 runs per new arm.
- 3 new arms = 330 runs.
- Phase 4 throughput was roughly 110 runs per provider-day (both models together) under
  the 900 requests/day and 180,000 tokens/day caps, so this is about 3 provider-days,
  resumable.
- Cheaper fallback: 3 repeats → 198 runs, about 2 days.
- Batch ids: `p3-<arm>-<model>-r<i>`, five repeats per day, resumed by re-running the
  same id.

## Metrics

**Primary:** claimed success, iterations, prompt/completion/total tokens, requests,
wall time.

**Secondary:** truly correct and false claims (expected to stay at the Phase 4 level).

Report per arm and per task, with task-level cluster bootstrap intervals for rates and
medians/quantiles for cost.

## Code changes (all offline, testable with fakes)

1. `RunConfig.feedback: "raw" | "summary"`, plus the summarizer in `src/loop.py`.
2. Batch flags: `--feedback`, `--no-progress-limit`, `--token-cap`, `--max-requests`
   (the batch CLI currently exposes none of these).
3. `scripts/phase3_plan.py`: emit `p3-*` commands for a named arm and verify each arm
   independently.
4. A sibling analysis script, or an arm-grouping mode in `scripts/analyze_phase3.py`,
   that pools `v2-*` as the baseline and compares `p3-*` arms against it.
5. Tests: summarizer, flag plumbing, arm discovery, and stop-rule behaviour.

## Risks and mitigations

- **Ceiling effect** — documented above; the study is descriptive, not a powered test.
- **Provider variance** — same provider, models and pacing as Phase 4; retries logged
  separately.
- **Budget** — daily caps unchanged; resume across days; no new arm starts until the
  previous day's batch is complete.
- **Confounding** — one factor per arm, baseline reused, no mid-phase changes to tasks or
  tests.

## Decision needed

- **A. Run the pilot** — 198–330 runs, 2–3 days. Expected result: "correctness tied,
  cost differs". Recommended if a loop-design section is wanted.
- **B. Skip Phase 3** and add verifier-quality tasks instead — more power for the
  project's actual contribution.
- **C. Change the task set** to force 3–5 iterations, then run a fully powered design
  comparison — a larger project.

No arm starts until one of these is chosen.
