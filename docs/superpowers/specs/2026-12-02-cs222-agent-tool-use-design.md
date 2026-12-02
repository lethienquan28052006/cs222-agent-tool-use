# cs222-agent-tool-use — Design

Date: 2026-12-02
Status: approved by human partner in conversation

## Intent and why

A small, clean GitHub repo to demo the "coding agent = big loop" idea from the
lecture slide ("Building a coding agent — step by step"):

1. The LM proposes an action
2. We execute it in a code environment (bash)
3. We tell the LM the output
4. Repeat 3–4

The repo is built from the [minimal-agent.com](https://minimal-agent.com/)
tutorial's "Let's put it together & run it" section, packaged so anyone can
clone it and run it in under a minute.

## Goals

- Faithful to the tutorial's 50-line agent (no restructuring into classes).
- Runs against an OpenAI-compatible endpoint configured entirely via `.env`
  (API key, server base URL, model).
- README explains the loop, safety, and setup for a beginner.
- Repo name: `cs222-agent-tool-use`.

## Non-goals

- Tool calling / structured outputs.
- Sandboxing or Docker wrapper (README warns instead).
- The "make it more robust" additions (exception classes, format retries,
  pager env vars). README links to that section.
- Keeping conversation history to disk, cost tracking, evals.

## Anti-goals

- Anything that hides the loop behind an abstraction — the loop must be
  visible and readable on a slide.
- Committing any secret.

## Constraints

- Python 3.10+ (`list[dict[str, str]]` builtins in hints).
- Provider: Bioturing OpenAI-compatible endpoint.
  `baseURL=https://hy-llm.bioturing.com/v1`, model `deepseek-v4.1-flash`.
  Key comes from the user's `.env`, never committed.

## Approaches considered

A. **LiteLLM** — `litellm.completion(model=os.environ["MODEL"], messages=...)`.
   Reads `OPENAI_API_BASE`/`OPENAI_API_KEY` from env. Picked.
B. Plain `openai` SDK with `base_url=` — lighter, but stops being
   provider-agnostic.
C. Hand-rolled `requests` POST — zero SDK, ~15 extra lines of noise.

Picked A: matches the tutorial's LiteLLM tab, keeps "change `MODEL` to change
provider" true, and works against the Bioturing endpoint unchanged.

## Design

```
cs222-agent-tool-use/
├── agent.py          # tutorial's 50 lines + load_dotenv() + task from argv/input
├── requirements.txt  # litellm, python-dotenv
├── .env.example      # Bioturing prefilled (placeholder key) + Ollama alternates
├── .gitignore        # .env, __pycache__, .venv, *.pyc
├── README.md
└── docs/superpowers/specs/2026-12-02-cs222-agent-tool-use-design.md
```

`agent.py`:

- `load_dotenv()` at import time.
- `query_lm(messages, model=os.environ.get("MODEL", "openai/gpt-4o-mini"))` —
  one `completion()` call, returns `choices[0].message.content`.
- `parse_action` and `execute_action` unchanged from the tutorial
  (``` ```bash-action ``` ``` regex; `subprocess.run(shell=True, timeout=30)`).
- Task from `sys.argv[1:]` joined, else `input("Task: ")`.
- System prompt = tutorial text plus one line: "You are running in the
  current working directory; use relative or absolute paths." (my call —
  the tutorial's prompt doesn't say where it runs and models often guess.)
- Loop identical to tutorial: append assistant, parse, `exit` breaks,
  otherwise execute and append output (or `"(No output)"`).

`.env.example`:

```
OPENAI_API_KEY=sk-your-api-key-here
OPENAI_API_BASE=https://hy-llm.bioturing.com/v1
MODEL=openai/deepseek-v4.1-flash
# Ollama (free, local) alternative:
# OPENAI_API_KEY=ollama
# OPENAI_API_BASE=http://localhost:11434/v1
# MODEL=openai/qwen2.5-coder:7b
```

README sections: what it is + the 4-step loop quoted from the slide; ⚠️ safety;
quick start (venv, pip, cp .env.example .env, run); Ollama option; how it
works (function-by-function with links to tutorial anchors); "next: make it
more robust" pointer; repo name note.

## Decisions left to the builder

- Exact print formatting in the loop (follow tutorial: `print("LM output", ...)`).
- Whether to add a banner line at start — small, do it (one print).
- Git: init on branch `main`, one initial commit, remote
  `https://github.com/<username>/cs222-agent-tool-use.git` added as a
  commented placeholder the human fills in.

## Safety note

`execute_action` runs model-generated bash with `shell=True` in the current
directory. README instructs running from a scratch directory and mentions
Docker/VM for untrusted models.
