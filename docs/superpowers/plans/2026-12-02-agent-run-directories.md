# Agent Run Directories Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give every `agent.py` invocation its own `runs/<timestamp>/` directory where the agent executes, logging the full transcript to both the console and `run.log`.

**Architecture:** A `TeeLogger` duplicates output to stdout and a file. `main` creates the run dir, passes it as `cwd` to `execute_action`, and writes `messages.json` before exiting.

**Tech Stack:** Python 3.10+, litellm, loguru-free stdlib only, pytest.

**Spec:** `docs/superpowers/specs/2026-12-02-agent-run-directories-design.md`

## Global Constraints

- Run dir name: `runs/YYYY-MM-DD_HH-MM-SS/`, local time; collision suffix `-2`, `-3`, ….
- `runs/` is git-ignored; it is created at runtime.
- Agent bash commands run with cwd = the run dir.
- `messages.json` written with `indent=2, ensure_ascii=False`.
- Loop logic unchanged from the tutorial.

## Review Focus

- Two runs started in the same second → second dir must be `…-2`, not an overwrite.
- Agent runs `echo hi > a.txt` → file appears in the run dir, not the repo.
- Reasoning content present → printed under `[thinking]`; absent → no empty section.
- Run ends via `exit`, malformed loop, or Ctrl+C → `messages.json` exists.
- `runs/` missing on first run → created without error.

---

### Task 1: Run directory + tee logger

**Files:**
- Modify: `agent.py` (add `make_run_dir`, `TeeLogger`)
- Test: `tests/test_agent.py`

**Interfaces:**
- Produces:
  - `make_run_dir(base: str = "runs", *, now: datetime | None = None) -> tuple[str, str]` — returns `(run_dir, log_path)`.
  - `TeeLogger(log_path: str)` with `.log(text)`, `.logln(text)`, `.close()`.

- [ ] **Step 1: Write the failing tests**

```python
def test_make_run_dir_creates_parent_and_returns_paths(tmp_path):
    run_dir, log_path = make_run_dir(str(tmp_path / "runs"), now=datetime(2026, 12, 2, 14, 30, 11))
    assert run_dir == str(tmp_path / "runs" / "2026-12-02_14-30-11")
    assert os.path.isdir(run_dir)
    assert log_path == os.path.join(run_dir, "run.log")


def test_make_run_dir_suffixes_on_collision(tmp_path):
    a, _ = make_run_dir(str(tmp_path / "runs"), now=datetime(2026, 12, 2, 14, 30, 11))
    b, _ = make_run_dir(str(tmp_path / "runs"), now=datetime(2026, 12, 2, 14, 30, 11))
    assert a.endswith("2026-12-02_14-30-11")
    assert b.endswith("2026-12-02_14-30-11-2")


def test_tee_logger_writes_file_and_stdout(tmp_path, capsys):
    log_path = str(tmp_path / "run.log")
    tee = TeeLogger(log_path)
    tee.log("hello ")
    tee.logln("world")
    tee.close()
    assert capsys.readouterr().out == "hello world\n"
    assert open(log_path).read() == "hello world\n"
```

- [ ] **Step 2: Run tests, expect ImportError for `make_run_dir`**

Run: `.venv/bin/python -m pytest tests/test_agent.py -q`
Expected: FAIL — `ImportError: cannot import name 'make_run_dir'`

- [ ] **Step 3: Implement the two symbols**

`make_run_dir` uses `now or datetime.now()`, `strftime("%Y-%m-%d_%H-%M-%S")`, loops `-2`, `-3` while `os.path.exists`, `os.makedirs(..., exist_ok=True)`. `TeeLogger` opens the file in `"a"`, `encoding="utf-8"`, `log` writes+flushes both, `logln` appends `"\n"`.

- [ ] **Step 4: Run tests, expect pass**

Run: `.venv/bin/python -m pytest -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add agent.py tests/test_agent.py
git commit -m "feat: per-run directory and tee logger"
```

---

### Task 2: `execute_action` runs in the run dir

**Files:**
- Modify: `agent.py` (`execute_action`)
- Test: `tests/test_agent.py`

**Interfaces:**
- Produces: `execute_action(command: str, cwd: str = "runs", timeout: int = DEFAULT_TIMEOUT) -> str`
- Consumes: nothing new.

- [ ] **Step 1: Write the failing test**

```python
def test_execute_action_uses_cwd_and_files_land_there(tmp_path):
    out = execute_action("pwd && echo hi > made.txt", cwd=str(tmp_path))
    assert str(tmp_path) in out
    assert (tmp_path / "made.txt").read_text().strip() == "hi"
```

- [ ] **Step 2: Run it, expect TypeError (`unexpected keyword argument 'cwd'`)**

Run: `.venv/bin/python -m pytest tests/test_agent.py -q`

- [ ] **Step 3: Add `cwd` parameter, pass `cwd=cwd` to `subprocess.run`**

Existing tests call `execute_action(...)` with no cwd; default `"runs"` must not break them — update those calls to pass `cwd=tempfile.gettempdir()` if the default dir is absent.

- [ ] **Step 4: Run tests, expect pass**

- [ ] **Step 5: Commit**

```bash
git add agent.py tests/test_agent.py
git commit -m "feat: execute actions inside run directory"
```

---

### Task 3: Wire `main` to logs, thinking, messages.json

**Files:**
- Modify: `agent.py` (`query_lm` return + `main`)
- Test: `tests/test_agent.py` (new `test_new_run_dir_has_log`)

**Interfaces:**
- Consumes: `make_run_dir`, `TeeLogger`, `execute_action(command, cwd=...)`.
- Produces: `query_lm(messages, model=DEFAULT_MODEL) -> tuple[str, str]` — `(content, reasoning)`; `main` behaviour described in the spec.

- [ ] **Step 1: Write the failing test**

```python
def test_main_creates_run_dir_with_log(tmp_path, monkeypatch):
    ...
```

see step notes: monkeypatch `query_lm` to return `("done", "")` and `sys.argv`, then assert `runs/*/run.log` contains `[action]`.

- [ ] **Step 2: Run it, expect failure**

- [ ] **Step 3: Implement**

`query_lm` reads `getattr(response.choices[0].message, "reasoning_content", None)`. `main` logs `Model:` and `Run dir:`, then each turn `── Turn N ──`, `[thinking]` if reasoning, `[model]`, `[action]`, `[output]`, `(No output)`; `try/finally` writes `messages.json` before `tee.close()` (also on `KeyboardInterrupt`).

- [ ] **Step 4: Live run**

Run: `.venv/bin/python agent.py "Create a tiny Python file hello.py that prints cs222 and run it"` from a temp copy.
Expected: `runs/<ts>/hello.py` exists, `hello.py` not in repo dir, console shows turns.

- [ ] **Step 5: Commit**

```bash
git add agent.py tests/test_agent.py
git commit -m "feat: live transcript logging and run metadata"
```

---

### Task 4: Docs

**Files:**
- Modify: `README.md`, `.gitignore`, `.env.example` (no)

- [ ] **Step 1:** Add `runs/` to `.gitignore`; README section "Runs" with directory layout, note that agent cwd is the run dir so it cannot edit the repo.
- [ ] **Step 2:** Update transcript example to show `[model]`/`[action]`/`[output]` and `Run dir:` line.
- [ ] **Step 3: Commit**

```bash
git add README.md .gitignore
git commit -m "docs: explain runs/ directories and transcript logging"
```

## Self-Review Notes

- Spec coverage: every spec section maps to Task 1–4.
- Review Focus: collision (T1), cwd files (T2), reasoning absent (T3), messages.json (T3), missing runs/ (T1 via makedirs).
- Proportion: tests given in code because they pin exact behaviour; implementations described by signature.
