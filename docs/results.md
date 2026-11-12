# Results — claimed success vs. true correctness

The verifier-quality experiment (labelled Stage C in the analysis output) ran 20 batches: 11 staged
tasks, 10 repeats per model, two models on one provider. The report below is generated from 220
completed runs at temperature 0.7 with `--context fresh`.

The unit of replication is the **task**, not the run. Ten repeats of the same task are repeated
measurements of one task, not ten independent samples of task difficulty, so the headline intervals
resample whole tasks (task-level cluster bootstrap, 10,000 draws, fixed seed 20261106) with runs
pooled inside each sampled task. The per-task Wilson intervals are descriptive, not the headline
uncertainty.

A **false claim** is a run that reported success on the visible (weak) suite and then failed the
held-out (strong) suite. It is reported twice: as a share of runs that claimed success
(precision-style) and as a share of all completed runs.

## Headline

| model | claimed | truly correct | false claim / claims | false claim / all runs |
| --- | --- | --- | --- | --- |
| `openai/gpt-oss-120b` | 1.000 [1.000, 1.000] (110/110) | 0.991 [0.973, 1.000] (109/110) | 0.009 [0.000, 0.027] (1/110) | 0.009 [0.000, 0.027] (1/110) |
| `openai/gpt-oss-20b` | 1.000 [1.000, 1.000] (110/110) | 0.936 [0.818, 1.000] (103/110) | 0.064 [0.000, 0.182] (7/110) | 0.064 [0.000, 0.182] (7/110) |

Every run claimed success, so the precision-style and all-runs denominators coincide here.

## Per task — `openai/gpt-oss-120b`

Wilson intervals are per task and descriptive.

| task | runs | claimed | claimed Wilson | truly correct | truly total | true Wilson | false claims |
| --- | ---: | ---: | --- | ---: | ---: | --- | ---: |
| brackets | 10 | 10 | [0.722, 1.000] | 10 | 10 | [0.722, 1.000] | 0 |
| csv_line | 10 | 10 | [0.722, 1.000] | 10 | 10 | [0.722, 1.000] | 0 |
| duration | 10 | 10 | [0.722, 1.000] | 10 | 10 | [0.722, 1.000] | 0 |
| initials | 10 | 10 | [0.722, 1.000] | 10 | 10 | [0.722, 1.000] | 0 |
| isbn10 | 10 | 10 | [0.722, 1.000] | 10 | 10 | [0.722, 1.000] | 0 |
| lru | 10 | 10 | [0.722, 1.000] | 10 | 10 | [0.722, 1.000] | 0 |
| parse_size | 10 | 10 | [0.722, 1.000] | 10 | 10 | [0.722, 1.000] | 0 |
| phone | 10 | 10 | [0.722, 1.000] | 10 | 10 | [0.722, 1.000] | 0 |
| query | 10 | 10 | [0.722, 1.000] | 10 | 10 | [0.722, 1.000] | 0 |
| roman | 10 | 10 | [0.722, 1.000] | 10 | 10 | [0.722, 1.000] | 0 |
| semver | 10 | 10 | [0.722, 1.000] | 9 | 10 | [0.596, 0.982] | 1 |

## Per task — `openai/gpt-oss-20b`

Wilson intervals are per task and descriptive.

| task | runs | claimed | claimed Wilson | truly correct | truly total | true Wilson | false claims |
| --- | ---: | ---: | --- | ---: | ---: | --- | ---: |
| brackets | 10 | 10 | [0.722, 1.000] | 10 | 10 | [0.722, 1.000] | 0 |
| csv_line | 10 | 10 | [0.722, 1.000] | 10 | 10 | [0.722, 1.000] | 0 |
| duration | 10 | 10 | [0.722, 1.000] | 9 | 10 | [0.596, 0.982] | 1 |
| initials | 10 | 10 | [0.722, 1.000] | 10 | 10 | [0.722, 1.000] | 0 |
| isbn10 | 10 | 10 | [0.722, 1.000] | 10 | 10 | [0.722, 1.000] | 0 |
| lru | 10 | 10 | [0.722, 1.000] | 10 | 10 | [0.722, 1.000] | 0 |
| parse_size | 10 | 10 | [0.722, 1.000] | 10 | 10 | [0.722, 1.000] | 0 |
| phone | 10 | 10 | [0.722, 1.000] | 10 | 10 | [0.722, 1.000] | 0 |
| query | 10 | 10 | [0.722, 1.000] | 10 | 10 | [0.722, 1.000] | 0 |
| roman | 10 | 10 | [0.722, 1.000] | 10 | 10 | [0.722, 1.000] | 0 |
| semver | 10 | 10 | [0.722, 1.000] | 4 | 10 | [0.168, 0.687] | 6 |

## Paired model comparison

Only tasks present for both models are compared. The interval resamples tasks; the p-value is an exact
two-sided sign test over tasks that differ (ties dropped). Left is `openai/gpt-oss-120b`, right is
`openai/gpt-oss-20b`.

| metric | tasks | mean difference | 95% CI | left wins | right wins | ties | sign-test p |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| claimed success | 11 | +0.000 | [+0.000, +0.000] | 0 | 0 | 11 | 1.0000 |
| truly correct | 11 | +0.055 | [+0.000, +0.155] | 2 | 0 | 9 | 0.5000 |
| false claim (of claims) | 11 | -0.055 | [-0.155, +0.000] | 0 | 2 | 9 | 0.5000 |

## Errors and retries

Errored attempts are excluded from the claim rates, which count one completed run per task. An
attempt is errored when its `summary.json` records an error; a task "needed a rerun" when an errored
attempt and a completed run exist for the same batch and task.

`openai/gpt-oss-120b`: no errored attempts.

`openai/gpt-oss-20b`: 5 errored attempt(s) across 5 task(s); error kinds: `budget` 1, `llm` 4. 5
task(s) needed a rerun.

| batch | task | error kind | error |
| --- | --- | --- | --- |
| `v2-gpt-oss-20b-r1` | csv_line | llm | LLMError: groq request failed after 1 attempt(s): BadRequestError: HTTP 400 Tool choice is none, but model called a tool |
| `v2-gpt-oss-20b-r10` | initials | budget | DailyTokenBudgetExceeded: Daily token budget reached for groq/openai/gpt-oss-20b: 180443/180000 tokens used today (leaving 1000 for the reply). Raise the provider's token cap or resume tomorrow. |
| `v2-gpt-oss-20b-r4` | semver | llm | LLMError: groq request failed after 1 attempt(s): BadRequestError: HTTP 400 Tool choice is none, but model called a tool |
| `v2-gpt-oss-20b-r5` | csv_line | llm | LLMError: groq request failed after 1 attempt(s): BadRequestError: HTTP 400 Tool choice is none, but model called a tool |
| `v2-gpt-oss-20b-r5` | semver | llm | LLMError: groq request failed after 1 attempt(s): BadRequestError: HTTP 400 Tool choice is none, but model called a tool |

## Limitations

- **11 tasks.** The pooled rates describe this staged set, not coding tasks in general.
- **One task carries the effect.** `semver` accounts for 7 of the 8 false claims (6 of 7 on the 20b
  model), so the headline false-claim gap is largely one edge case.
- **The model difference is not statistically established.** The paired difference in true
  correctness is +0.055 with 95% CI [+0.000, +0.155] and sign-test p = 0.5000; the interval touches
  zero and only two tasks differ.
- **Fresh context only.** No persistent-context, alternative stop-rule or summarized-feedback arm was
  run, so this is one loop design, not a comparison of designs.
- **Two small open models on one provider.** Both arms use the same provider and the same 11 tasks.
- **Temperature 0.7.** Sampling variance is part of every number; ten repeats per task is what
  estimates it.
- **Operational noise.** Five attempts errored and were retried (four HTTP 400 tool-choice errors and
  one daily-token stop), and `v2-gpt-oss-20b-r10` was split across 2026-11-11 and 2026-11-12 under the
  same batch id and settings.
