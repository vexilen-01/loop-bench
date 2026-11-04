# Decisions

One short entry per non-obvious choice: **decision / reason / alternative considered**.
Newest sections at the bottom.

## Provider access

**Provider table instead of scattered URLs.** `src/config.py` maps `PROVIDER` to a base URL and
a key variable name (`gemini` → `GEMINI_API_KEY`, `groq` → `GROQ_API_KEY`, `openrouter` →
`OPENROUTER_API_KEY`). / Keeps `llm.py` provider-agnostic and makes a new provider a one-line
change. / Alternative: read a `BASE_URL` variable directly, which pushes provider knowledge into
every deployment's `.env`.

**`MODEL` is required, no hidden default.** / A silently chosen model would make Phase 3 results
depend on an unrecorded variable. / Alternative: per-provider default model names.

**`ChatBackend` seam around the SDK.** `LLMClient` owns retries, accounting and the cap; a backend
owns the HTTP call. / Retry logic is testable with zero network, and a native SDK can be added
without touching the loop. / Alternative: call `openai.OpenAI` directly everywhere.

**Gemini via its OpenAI-compatible endpoint.** / One SDK covers all three targets. / Alternative:
`google-genai` for Gemini only, at the cost of a second code path. This path was exercised live:
the key was accepted (429/503 responses, never 401/403), so a fallback backend was not needed.

## Rate limits and accounting

**Token budgets are per provider and per day too, defaulting to 200,000 tokens.** Requests and
tokens share one persisted file (`.cache/requests.json`) with a `{requests, prompt_tokens,
completion_tokens}` record per provider *and model*; `<PROVIDER>_DAILY_TOKEN_CAP` >
`DAILY_TOKEN_CAP` > default,
and `0` disables it. The token check runs *before* a request is counted, and only successful
responses add tokens, so a retry storm burns requests rather than imaginary tokens. / A batch can run
for weeks across many days and must pause cleanly on whichever budget runs out first; the file also
accepts the old bare-integer schema so an existing cache keeps working. / Alternative: cap tokens per
run only (already existed), which says nothing about the provider's daily allowance.

**No retry is ever attempted once a daily budget is spent.** `ensure_token_budget` and
`reserve_request` raise `BudgetExceeded` before the HTTP call; the loop records `error_kind=budget` so
the batch runner can pause instead of marking a task as failed. / A budget stop is not a task result.
/ Alternative: let the run fail as a normal model error, which would poison per-task statistics.

**Client-side pacing is derived from a per-minute limit and persisted per provider.** Setting
`<PROVIDER>_REQUESTS_PER_MINUTE` (or `REQUESTS_PER_MINUTE`) leaves `60 / rpm` seconds between HTTP
attempts; the timestamp of the last counted attempt lives in the same usage file, so the gap holds
across separate processes, not just inside one Python run. Off by default and `0` disables it. /
Free tiers limit bursts as well as days, and a 30-task batch would otherwise hit an RPM 429 that
retry/backoff itself cannot avoid; persisting the timestamp means ten separate `python -m src.loop`
invocations are paced as one workload. / Alternative: sleep a fixed delay inside the batch process,
which does nothing when the user runs tasks one at a time and resets on every process start.

**A separate tokens-per-minute limiter, on by default for provider defaults.** Free tiers cap prompt
*and* completion tokens per rolling minute (Groq 8,000; Gemini 250,000; OpenRouter off because its
free models differ too much to guess). The client estimates the next request's prompt plus its reply
(head-and-tail: chars/4, plus `--max-tokens` or `reply_token_reserve`), compares that with the
persisted window, and sleeps until the window expires rather than earning a 429. The window starts at
the first recorded token and is persisted per provider/model, so it also holds across processes. /
The request-rate limiter cannot see a long prompt or a reasoning-heavy reply, and reasoning tokens
bill against the same TPM window; waiting a few seconds is cheaper than a retry that still 429s. /
Alternative: react to TPM 429s only, which spends the retry budget and can loop.

**Daily request and token counters are keyed by provider *and* model.** The usage file stores
`providers -> models -> {requests, prompt_tokens, completion_tokens, ...}`; `usage(provider)` without
a model aggregates, while budgets, caps and "daily quota exhausted" marks apply to the model that
spent them. / Gemini's free tier is per model per day, so switching models must not inherit another
model's spend, and a model-specific daily 429 must not block a different model. / Alternative: key by
provider only, which made a model switch silently look over-budget (or hid real remaining quota).

**`reply_token_reserve` (default 1,000) is held back from the daily token budget.** The pre-request
check is `used + reserve >= cap`, not `used >= cap`. / The cap counts the response as well, so
stopping only once it is reached guarantees the final reply overshoots it; the reserve makes the
budget honest enough to resume from the next day. / Alternative: predict the prompt's exact token
count, which needs a tokenizer dependency and still cannot know reasoning length.

**Count every HTTP attempt, including retries.** / Retries are what actually consume free-tier
quota, so counting logical calls would flatter the results. The count only matches reality because
SDK-level retries are disabled (see below). / Alternative: count completed requests only.

**Never retry a daily-quota 429.** A 429 whose body reports an exhausted per-day allowance cannot
recover inside a run; retrying multiplied one call into five requests and burned Gemini's 20/day
free tier. The provider is then remembered as *blocked for today* in the persisted counter, so
later runs fail fast without a network call. / Alternative: treat all 429s the same and rely on
`Retry-After`, which does not help a per-day limit.

**Per-provider caps: gemini 20, groq 200, openrouter 200 by default.** Precedence is
`<PROVIDER>_DAILY_REQUEST_CAP` > `DAILY_REQUEST_CAP` > the provider default, and counts are keyed
per provider in one file so switching `PROVIDER` never inherits another provider's usage. / Free
tiers differ by an order of magnitude, so a single global cap is either unsafe or needlessly tight.
/ Alternative: one global cap, which forced the Gemini limit onto Groq and vice versa.

**`max_retries=0` on the SDK client.** The OpenAI SDK retries 429/5xx twice by default, so a single
call from our client could become three HTTP requests that the persisted counter never saw. This is
why our counter read 17 while Gemini reported its 20/day limit as reached: we counted logical
attempts, Google counted HTTP requests. / One retry policy, one number. / Alternative: keep the SDK
retries and multiply our count by a guessed factor.

**Token cap defaults to 50,000 per run, configurable via `--token-cap`; `0` disables it.** /
Caps the cost of a runaway loop without limiting normal runs; checked after each iteration, so a
single iteration may overshoot. / Alternative: check before each call by predicting token cost,
which would need a tokenizer dependency.

## Edit format and safety

**Full-file replacement blocks (`=== FILE: path ===` … `=== END FILE ===`).** / Small free models
copy whole files far more reliably than they produce valid diffs, and a whole-file write is atomic.
/ Alternative: unified diffs (fragile with free models) or JSON edit lists (easy to truncate).

**Reject a block with no `=== END FILE ===`; accept one implicitly closed by the next `=== FILE:`.**
/ A missing terminator usually means the reply was cut off, and applying half a file is worse than
retrying. / Alternative: accept anything and hope the content is complete.

**`tests/` is read-only and all paths are resolved inside the workspace.** Absolute paths, `..`,
and drive letters are rejected before any write. / The verifier is the only trust anchor in the
project, so the model must not be able to weaken it. / Alternative: allow test edits and diff the
suite afterwards, which makes "success" meaningless.

**Reference solutions live in `tasks/<name>/solution/`, outside the copied workspace.** /
`materialize()` only copies `starter/` and `tests/`, so the answer cannot leak into a prompt, and
the tests can assert every task is solvable. / Alternative: keep solutions in the test file as
string literals.

**Verify commands are argv lists in `task.json` with a `{python}` placeholder.** / No shell
quoting differences on Windows, and the venv interpreter is used explicitly. / Alternative: a
single string run through `shell=True`.

## Loop behaviour

**Baseline verify before iteration 1.** / Costs one subprocess and gives the model the real failure
text immediately; also stops a run instantly if the task is already green. / Alternative: ask the
model to edit before ever showing it a failure.

**Stop precedence: success → max iterations → no progress → token cap → request cap.** Implemented
as the pure function `decide_stop`. / One testable place for the rules, with the most informative
reason reported. / Alternative: checks scattered through the loop body.

**No progress = the same verifier output twice in a row, compared after normalising it.** /
Directly from AGENTS.md; also catches models that reply without any valid edit block, since the
output then repeats. Normalisation strips ANSI codes and pytest's `in 0.04s` timing, without which
two identical failures never compare equal and the loop keeps spinning. / Alternative: compare file
hashes, which misses "edited but still broken".

**`fresh` context is the default; `persistent` keeps one growing conversation.** / `fresh` is
bounded and is the fair baseline for later comparisons. / Alternative: persistent-by-default,
which grows without limit and inflates token use.

**Keep the workspace only when a run fails (or `--keep-temp`).** / Debugging a failure needs the
files; successful runs would leave temp directories behind. / Alternative: always delete, or
always keep.

**Prompt size is capped by characters, and an oversized task is refused, never truncated.**
`RunConfig.max_prompt_chars` (default 24,000, CLI `--max-prompt-chars`, minimum 800) bounds the
user message; the system prompt is subtracted so the *total* prompt stays within the budget. Files
are included whole or the run stops with `PromptBudgetExceeded` (`error_kind=prompt_budget`, exit
code 4). Only the verifier output may be clipped head-and-tail into the leftover space. / The model
returns full-file replacements, so a truncated file in the prompt comes back as a corrupted edit —
a wrong answer that looks like a model failure. / Alternative: silently omit files or cut their
bodies and hope the model notices.

**Only `persistent` conversations are trimmed, oldest turn first.** `fresh` context rebuilds the
prompt every iteration, so it is already bounded. `trim_conversation` drops whole old
user/assistant turns once the transcript exceeds `max_prompt_chars`; messages are never cut, and
the newest turn (which carries the latest verifier output) is always kept, even if it alone exceeds
the budget. / Without trimming, token use grows with iteration count instead of task difficulty and
inflates the burn rate on a free tier. / Alternative: summarise old turns with another model call,
which spends quota to save quota and adds a second failure mode.

**Run artifacts: `results/runs/<run-id>/iterations.jsonl` plus `summary.json`.** / One JSONL line
per iteration matches the project spec, and the summary makes a run readable without replaying the
log. Raw logs stay gitignored; summary tables and charts can be committed later.

## Verifier correctness

**Clear `__pycache__`/`.pytest_cache` before every verify and set `PYTHONDONTWRITEBYTECODE=1`.**
/ CPython validates a `.pyc` by source mtime (whole seconds) *and size*, so two edits in the same
second that keep the byte count identical (`a - b` → `a + b`) reuse stale bytecode and the
verifier reports the previous failure. Found by an end-to-end test that "fixed" the file and
still failed. / Alternative: rely on pytest's cache invalidation, which has the same blind spot.

**Verify timeout is per task (`timeout_s`, default 120s).** / Guards against infinite loops in
starter code and model-generated code. / Alternative: one global timeout.
