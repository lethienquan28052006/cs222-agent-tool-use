# Agent runs/ workspace — Design

Date: 2026-12-02
Status: approved by human partner ("A, dung roi, voi lai la may cai file code no sinh ra a', cung nam trong runs luon")

## Intent

Every invocation of `agent.py` gets its own run directory. Everything the
agent does — transcript, final messages, and **every file the agent creates
through its bash commands** — lands inside that run directory, never in the
repo. The transcript is also printed live to the terminal.

## Goals

- `runs/YYYY-MM-DD_HH-MM-SS/` created automatically per run; `runs/` git-ignored.
- Agent commands execute with cwd = the run directory.
- Live console output: model content, optional `reasoning_content`, chosen
  action, command output, malformed-output warnings.
- `run.log` = exactly what the console shows; `messages.json` = final messages.
- Name collisions within the same second get a `-2`, `-3`, … suffix.

## Non-goals

- No change to the agent loop logic (query → parse → execute → repeat).
- No sandboxing; the run dir protects the repo, not the machine.
- No `--cwd` flag, no per-run metadata beyond the directory name.

## Anti-goals

- Writing anything outside `runs/` except the one `print` stream.

## Approaches

A. Run dir contains multiple files (`run.log`, `messages.json`, agent-created
   files). Picked — readable transcript, per-run cleanup, agent files where the
   user expects them.
B. One JSON file per run. Rejected: unreadable as a demo transcript.
C. Single overwritten `runs/latest.log`. Rejected: loses history.

## Design

- `make_run_dir(base: str = "runs") -> tuple[str, str]` — creates
  `base/<ts>[ -N]`, returns `(run_dir, log_path)`; `mkdir -p`.
- `TeeLogger` — writes to stdout and `run.log`; `log(text)`, `logln(text)`.
- `query_lm` returns `content`; caller also reads
  `response.choices[0].message.reasoning_content` if present (my call: prefer
  `getattr(..., None)`; Bioturing does not currently send it, but OpenAI-style
  servers may).
- `execute_action(command, cwd, timeout)` — `subprocess.run(..., cwd=cwd)`; cwd
  defaults to `"runs"` for backward-compatible direct calls.
- `main` creates the run dir before the loop, logs `Model`, `Run dir`, then per
  turn: `── Turn N ──`, `[thinking]` (reasoning_content) when present, `[model]`
  content, `[action]`, `[output]`, warnings. On every exit path (`exit`,
  Ctrl+C, malformed-only run ends) write `messages.json`; on Ctrl+C log the
  messages so far and re-raise.
- Console label change: keep `[model]`/`[action]`/`[output]` wording close to
  the tutorial's `print("LM output", ...)` but nicer; README transcript updated.

## Builder calls

- Timestamp uses `datetime.now().strftime("%Y-%m-%d_%H-%M-%S")` (local time).
- `messages.json` written with `json.dump(..., indent=2, ensure_ascii=False)`.
- `runs/` added to `.gitignore`; `mkdir` happens at runtime, no placeholder
  file in git.
- Tests cover `make_run_dir` (collision + parent created) and
  `execute_action` cwd behaviour; console/tee is verified with a live run.
