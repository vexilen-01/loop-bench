# AGENTS.md — loop-bench

## What this project is
`loop-bench` is a small open-source toolkit for **loop engineering**: it runs an LLM coding agent in a loop
(prompt -> apply edits -> run a verify command -> feed results back -> repeat) and **measures which loop
designs work best**. The audience is recruiters and other engineers, so correctness, reproducibility and a
clear README matter more than features.

Core idea to keep in mind: the **verifier** (tests) is what makes a loop trustworthy, and the project's
main original contribution is measuring that.

## Hard rules (never break these)
1. **Never read, print, log or commit `.env`** or any API key. Read keys only via environment variables
   (loaded from `.env` with python-dotenv). Do not paste keys into code, tests, logs or docs.
2. Before every commit, run `git status` and confirm `.env` is not staged.
3. **Ask before** `git push`, installing anything globally, deleting files outside this repo, or any
   command that sends data anywhere other than the configured LLM provider.
4. All LLM calls go through the **free-tier** providers configured by the user. Respect rate limits:
   handle HTTP 429 with exponential backoff, and keep a persisted daily request counter with a
   configurable cap (default 200 requests/day for development runs) so a bug can't burn the quota.
5. Never run model-generated code or edits inside the repo itself. Run each task in a **temporary copy**
   of its task folder, and reject any edit whose path escapes that copy.
6. Keep changes small. One logical change per commit, with a clear message.

## Environment
- OS: Windows, shell: PowerShell. Use PowerShell-compatible commands (no `&&`, no `export`).
- Python 3.10+ in a virtual environment at `.venv`. Run `python --version` first and report it.
- Dependencies go in `requirements.txt` (keep it minimal: `openai`, `python-dotenv`, `pytest`, plus
  analysis libs like `pandas` and `matplotlib` only when needed).
- Tests live in `tests/` and run with `pytest`.

## Decisions already made (do not change without asking)
- Language: Python.
- Provider access: the `openai` Python SDK pointed at an **OpenAI-compatible base URL**, so providers are
  swappable by config. Supported targets: Google Gemini (OpenAI-compatible endpoint), Groq, OpenRouter.
  Config via env vars: `PROVIDER`, `<PROVIDER>_API_KEY`, `MODEL`. Document them in `.env.example`.
- Repo layout: `src/` (loop runner), `tasks/` (benchmark tasks), `results/` (run outputs),
  `notebooks/` (analysis), plus `tests/` and `docs/`.
- Metrics: success, iterations used, tokens in/out, request count, wall time. Track **tokens and requests,
  not dollars** (free tiers).
- Run logs: one JSON Lines file per run in `results/`, one line per iteration.

## What you (opencode) should decide
Everything not listed above is your call: module and function names, CLI library (argparse is fine),
data classes, the exact prompt wording, the edit-application format, and how to structure tests.
**Record each non-obvious decision in `docs/decisions.md`** (one short entry: decision, reason,
alternative considered). Prefer the simplest design that works. Do not add dependencies or features
that the current phase doesn't need.

## How to work
- Start in **Plan mode**: propose the plan for the current phase, list files you'll create, then wait
  for the user's approval before switching to Build.
- Work on **one phase at a time**. At the end of each phase: run the tests, summarize what exists, what
  works, what's missing, and **stop and wait** for the user to approve the next phase.
- Do not claim something works until you've run it and seen the result. If a test or command fails, show
  the actual error and fix the cause; do not delete or weaken tests to make them pass.
- If requirements are ambiguous, ask one short question rather than guessing.

## Phases

### Phase 0 — Setup (do this first)
- Create `.venv`, `requirements.txt`, `src/__init__.py`, and a `tests/` folder.
- Write `src/llm.py`: a thin client wrapper that takes provider/model from env, sends one chat request,
  and returns text plus token usage. Include retry with backoff on 429/5xx and the persisted daily
  request counter.
- Write `src/hello.py` (or a CLI flag) that sends one prompt, prints the response, and appends a line to
  `results/phase0.jsonl` with provider, model, tokens, latency.
- Update `.env.example` with all variable names (no real values).
- **Done when:** `python -m src.hello` works against at least one free provider, and a mocked-client unit
  test for the retry logic passes.

### Phase 1 — Minimal loop (current target, together with Phase 0)
- Task format: each task is a folder in `tasks/` with the starter code and a `tests/` directory, plus a
  `task.json` containing the goal text and the verify command (e.g. `pytest -q`).
- Write 3 starter tasks, each a small Python module with 1-2 deliberately broken functions and tests.
- Write `src/loop.py`: given a task folder and settings, copy it to a temp dir, then iterate:
  1. build the prompt (goal, current files, last verifier output),
  2. call the model,
  3. parse and apply the model's edits to the temp copy,
  4. run the verify command with a timeout,
  5. log the iteration, then decide whether to stop.
- Edit format: you choose. Prefer the format that free models follow most reliably (full-file
  replacement blocks tend to be more robust than diffs). Validate paths before writing.
- Stop conditions (all configurable): verifier passes, max iterations (default 5), request/token cap,
  and no-progress detection (same failing output twice in a row).
- Save run state so a run can be inspected afterwards (iteration number, last output, tokens used).
- Context modes (needed later for experiments): `fresh` (each iteration starts a new conversation and
  reads state from the last verifier output) and `persistent` (one growing conversation).
- **Done when:** `python -m src.loop tasks/<name>` fixes at least one starter task end to end, stops
  correctly on success and on hitting the cap, and unit tests cover the stop logic using a fake model.

### Phase 2 — Task set and batch runner (do not start until approved)
- Grow the set to 30-50 small tasks with tests. Add a runner that executes all tasks and writes a
  results table (CSV) with success, iterations, tokens, requests, time.

### Phase 3 — Compare loop designs (do not start until approved)
- Run the task set under: fresh vs persistent context, different stop rules, raw vs summarized
  feedback. Repeat each setting several times. Respect daily request caps by resuming across days.
- Analysis and charts in `notebooks/`.

### Phase 4 — Verifier quality experiment (do not start until approved)
- Give some tasks a weak test suite and a strong one. Measure how often the loop declares success on
  the weak suite while failing the strong one.

### Phase 5 — Packaging (do not start until approved)
- README (what it is, quick start, key results with charts), short demo script, clean `requirements.txt`.

## Definition of done for any change
- `pytest` passes.
- `git status` shows no secrets staged.
- `docs/decisions.md` updated if a non-obvious decision was made.
- A short summary of what changed and how to run it.

## Open questions to ask the user at the start
1. Which provider and model are connected right now (Gemini, Groq, or OpenRouter)?
2. Output of `python --version`.
