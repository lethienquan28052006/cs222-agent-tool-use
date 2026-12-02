# cs222-agent-tool-use Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship a small GitHub repo demonstrating the minimal "coding agent = big loop" from minimal-agent.com, configured entirely through `.env` against an OpenAI-compatible endpoint.

**Architecture:** A single `agent.py` holding the tutorial's three functions (`query_lm`, `parse_action`, `execute_action`) and one `while True` loop. Configuration (base URL, key, model) comes from `.env` via `python-dotenv`; LiteLLM reads `OPENAI_API_BASE`/`OPENAI_API_KEY` from the environment. No other modules.

**Tech Stack:** Python 3.10+, `litellm`, `python-dotenv`, pytest (verification of the pure functions only).

**Spec:** `docs/superpowers/specs/2026-12-02-cs222-agent-tool-use-design.md`

## Global Constraints

- Provider: `OPENAI_API_BASE=https://hy-llm.bioturing.com/v1`, `MODEL=openai/deepseek-v4.1-flash`.
- The real API key must never be committed; only `OPENAI_API_KEY=sk-your-api-key-here` appears in `.env.example`.
- `agent.py` must stay close to the tutorial: three functions + one loop, no classes.
- Action marker is exactly ```` ```bash-action ```` on its own line, closing ```` ``` ````.
- Command timeout: 30 seconds, `stderr=subprocess.STDOUT`, `shell=True`.
- Running `exit` is the only way the loop ends on the model's request.
- Repo final name: `cs222-agent-tool-use`; branch `main`.

## Review Focus

- Model emits no action block → loop must keep going with a reminder, not crash.
- Model emits markdown that contains a different fence (e.g. ```` ```python ````) alongside → only the first `bash-action` fence is used.
- Command produces empty stdout → `"(No output)"` is sent back, not an empty message.
- Command hangs (e.g. `vim`) → killed at 30s and the timeout text is returned.
- Model answers with prose only and never calls `exit` → loop spins until killed by the user; README must warn about this and `Ctrl+C` is the escape hatch.

---

### Task 1: `agent.py` — pure functions

**Files:**
- Create: `agent.py`
- Create: `tests/test_agent.py`

**Interfaces:**
- Produces:
  - `parse_action(lm_output: str) -> str` — returns stripped command or `""`.
  - `execute_action(command: str) -> str` — runs command, returns combined stdout/stderr; on `subprocess.TimeoutExpired` returns `"Error: Command timed out after 30 seconds."`
  - `build_messages(task: str) -> list[dict[str, str]]` — returns `[{"role":"system",...},{"role":"user","content":task}]`.

- [ ] **Step 1: Write the failing tests**

`tests/test_agent.py`:

```python
from agent import parse_action, execute_action, build_messages


def test_parse_action_extracts_first_bash_action():
    out = "I'll list files.\n\n```bash-action\nls -la\n```\n"
    assert parse_action(out) == "ls -la"


def test_parse_action_ignores_other_fences():
    out = "```python\nprint(1)\n```\n```bash-action\necho hi\n```\n"
    assert parse_action(out) == "echo hi"


def test_parse_action_returns_empty_when_malformed():
    assert parse_action("I think we're done!") == ""


def test_parse_action_empty_block_returns_empty():
    assert parse_action("```bash-action\n\n```") == ""


def test_execute_action_captures_stdout():
    assert execute_action("echo hello").strip() == "hello"


def test_execute_action_merges_stderr():
    assert "boom" in execute_action("echo boom 1>&2")


def test_execute_action_times_out():
    assert execute_action("sleep 2", ) == "Error: Command timed out after 30 seconds."


def test_build_messages_has_system_then_user():
    msgs = build_messages("list files")
    assert [m["role"] for m in msgs] == ["system", "user"]
    assert msgs[1]["content"] == "list files"
    assert "bash-action" in msgs[0]["content"]
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/test_agent.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'agent'`

- [ ] **Step 3: Implement `agent.py`**

Header: `load_dotenv()`, `query_lm(messages, model=None) -> str` using `litellm.completion(model=model or os.environ.get("MODEL", "openai/gpt-4o-mini"), messages=messages)`.
`parse_action` uses `re.findall(r"```bash-action\s*\n(.*?)\n```", ...)` and checks the stripped result for emptiness.
`execute_action(command, timeout: int = 30)` returns the timeout error text on `subprocess.TimeoutExpired`.
`build_messages` returns the two-message list with the system prompt from the spec (tutorial text + working-directory line).

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_agent.py -v`
Expected: 8 passed

- [ ] **Step 5: Commit**

```bash
git init -b main
git add agent.py tests/test_agent.py
git commit -m "feat: minimal agent functions with tests"
```

---

### Task 2: Configuration files

**Files:**
- Create: `requirements.txt`
- Create: `.env.example`
- Create: `.gitignore`

- [ ] **Step 1: Write `requirements.txt`** — `litellm>=1.50.0`, `python-dotenv>=1.0.0`, and under a `test` extra comment: `pytest`.
- [ ] **Step 2: Write `.env.example`** — exactly the three active lines from the spec (Bioturing base URL, `sh-your-...` placeholder is NOT allowed; use `sk-your-api-key-here`, `MODEL=openai/deepseek-v4.1-flash`) plus the commented Ollama block.
- [ ] **Step 3: Write `.gitignore`** — `.env`, `.venv/`, `venv/`, `__pycache__/`, `*.pyc`, `.pytest_cache/`.
- [ ] **Step 4: Verify `.env` is ignored**

Run: `touch .env && git status --short` → `.env` must not appear. Then `rm .env`.

- [ ] **Step 5: Commit**

```bash
git add requirements.txt .env.example .gitignore
git commit -m "chore: env template, requirements, gitignore"
```

---

### Task 3: The loop + CLI

**Files:**
- Modify: `agent.py` (append `main()` and the `__main__` guard)

**Interfaces:**
- Consumes: `query_lm`, `parse_action`, `execute_action`, `build_messages` from Task 1.
- Produces: `python agent.py "<task>"` runs the loop; with no args, prompts for a task.

- [ ] **Step 1: Implement `main()`**

Task from `" ".join(sys.argv[1:])` or `input("Task: ")`; return immediately if task is empty. Print a one-line banner. `while True:` — query, print LM output, append assistant message, parse; if no action → print a hint and append the malformed-output reminder, `continue`; if action is `exit` → print done and `break`; else execute, print output, append `output or "(No output)"`.

- [ ] **Step 2: Smoke test with a real call (needs user `.env`)**

Run: `python agent.py "run: echo cs222-ok"` on a machine with `.env` filled.
Expected: the model answers and appends an `exit` action without further commands; the process ends with `LM requested to quit - loop ended.`

- [ ] **Step 3: Verify `Ctrl+C` is clean** — interrupt mid-loop; no traceback is acceptable but not required (design leaves this open).

- [ ] **Step 4: Commit**

```bash
git add agent.py
git commit -m "feat: main agent loop driven by MODEL env var"
```

*(No unit test for the loop: it is I/O with a live LM; the smoke test is the gate.)*

---

### Task 4: README

**Files:**
- Create: `README.md`

- [ ] **Step 1: Write README** — sections per spec: title + one-paragraph what/why quoting the 4-step loop from the slides; ⚠️ Safety (runs model-generated bash with `shell=True`; use a scratch dir or Docker/VM; the API key in `.env` stays local); Quick start: `python -m venv .venv`, activate, `pip install -r requirements.txt`, `cp .env.example .env`, fill key, `python agent.py "..."`; Ollama alternative (uncomment 3 lines); How it works: table mapping each step to the tutorial anchors (Querying the LM / Parse the action / Execute the action); "Next: make it more robust" link; "Note: folder name `cs313-...` on disk, published as `cs222-agent-tool-use`."

- [ ] **Step 2: Follow the README from scratch in a temp dir** to confirm it works (venv + pip + run), then report actual timing to the user.

- [ ] **Step 3: Commit**

```bash
git add README.md
git commit -m "docs: quick start, safety, how the loop works"
```

---

### Task 5: Rename + push

**Files:** none.

- [ ] **Step 1:** `git branch -M main` (idempotent).
- [ ] **Step 2:** Ask the user for the GitHub repo URL; `git remote add origin <url>`.
- [ ] **Step 3:** `git push -u origin main` only after the user confirms the key is not in history: `git log --all -p | grep -c "sk-0"` must be 0.

## Self-Review Notes

- Spec coverage: file list matches; decisions left to builder (print format, banner) are pinned in Task 1/3.
- Review Focus line 3 ("`(No output)`") is pinned in Task 3 Step 1; line 1 is pinned by only two tests (malformed + loop reminder) because the loop is smoke tested.
- Proportion: functions described by signature; only tests are given as code.
