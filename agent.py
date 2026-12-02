import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import warnings
from datetime import datetime

from dotenv import load_dotenv
from litellm import completion

load_dotenv()

warnings.filterwarnings("ignore", category=UserWarning, module="pydantic")

DEFAULT_MODEL = "openai/gpt-4o-mini"
DEFAULT_TIMEOUT = 30
RUNS_BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "runs")

SYSTEM_PROMPT = (
    "You are a helpful assistant. When you want to run a command, "
    "wrap it in ```bash-action\n<command>\n```. "
    "To finish, run the exit command. "
    "You are running in the current working directory; use relative or absolute paths."
)

MALFORMED_OUTPUT_MESSAGE = (
    "Your output was malformatted. Please include exactly 1 action formatted as "
    "in the following example:\n\n```bash-action\nls -R\n```"
)


def query_lm(messages: list[dict[str, str]], model: str = DEFAULT_MODEL) -> tuple[str, str]:
    """Query the LM, return (content, reasoning). Reasoning is "" when the server has none."""
    response = completion(model=model, messages=messages)
    message = response.choices[0].message
    content = message.content or ""
    reasoning = getattr(message, "reasoning_content", None) or ""
    return content, reasoning


def parse_action(lm_output: str) -> str:
    """Take LM output, return action"""
    matches = re.findall(r"```bash-action\s*\n(.*?)\n```", lm_output, re.DOTALL)
    return matches[0].strip() if matches else ""


def execute_action(command: str, cwd: str = RUNS_BASE, timeout: int = DEFAULT_TIMEOUT) -> str:
    """Execute action, return output"""
    try:
        result = subprocess.run(
            command,
            shell=True,
            text=True,
            env=os.environ,
            encoding="utf-8",
            errors="replace",
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
        )
        return result.stdout
    except subprocess.TimeoutExpired:
        return f"Error: Command timed out after {timeout} seconds."


def build_messages(task: str) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": task},
    ]


def make_run_dir(base: str = RUNS_BASE, now: datetime | None = None) -> tuple[str, str]:
    """Create runs/<timestamp>/ (with -2, -3 on collision), return (run_dir, log_path)."""
    stamp = (now or datetime.now()).strftime("%Y-%m-%d_%H-%M-%S")
    n = 2
    run_dir = os.path.join(base, stamp)
    while True:
        try:
            os.makedirs(run_dir)
            break
        except FileExistsError:
            run_dir = os.path.join(base, f"{stamp}-{n}")
            n += 1
    return run_dir, os.path.join(run_dir, "run.log")


class TeeLogger:
    """Write to stdout and to a log file at the same time."""

    def __init__(self, log_path: str):
        self.file = open(log_path, "a", encoding="utf-8")

    def log(self, text: str) -> None:
        sys.stdout.write(text)
        sys.stdout.flush()
        self.file.write(text)
        self.file.flush()

    def logln(self, text: str = "") -> None:
        self.log(text + "\n")

    def close(self) -> None:
        self.file.close()


def save_messages(messages: list[dict[str, str]], path: str) -> None:
    """Write messages atomically, ignoring Ctrl+C so the file is never left half-written."""
    previous = signal.signal(signal.SIGINT, signal.SIG_IGN)
    try:
        directory = os.path.dirname(path) or "."
        fd, tmp_path = tempfile.mkstemp(dir=directory, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(messages, f, indent=2, ensure_ascii=False, default=str)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, path)
        except BaseException:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
            raise
    finally:
        signal.signal(signal.SIGINT, previous)


def main(base: str = RUNS_BASE) -> None:
    task = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else input("Task: ")
    if not task.strip():
        print("No task given.")
        return

    model = os.environ.get("MODEL", DEFAULT_MODEL)
    run_dir, log_path = make_run_dir(base)
    messages = build_messages(task)
    tee = TeeLogger(log_path)

    try:
        tee.logln(f"Model: {model}")
        tee.logln(f"Run dir: {run_dir}")
        tee.logln(f"Task: {task}")
        tee.logln()

        turn = 0
        while True:
            turn += 1
            tee.logln(f"── Turn {turn} ──")

            content, reasoning = query_lm(messages, model=model)
            if reasoning:
                tee.logln(f"[thinking]\n{reasoning}")
            tee.logln(f"[model]\n{content}")
            messages.append({"role": "assistant", "content": content})

            action = parse_action(content)
            tee.logln(f"[action]\n{action or '(none)'}")

            if not action:
                tee.logln("[warn] no bash-action block, reminding the model")
                messages.append({"role": "user", "content": MALFORMED_OUTPUT_MESSAGE})
                continue

            if action == "exit":
                tee.logln("LM requested to quit - loop ended.")
                break

            output = execute_action(action, cwd=run_dir)
            tee.logln(f"[output]\n{output or '(No output)'}")
            messages.append({"role": "user", "content": output or "(No output)"})
    except KeyboardInterrupt:
        tee.logln("\n[interrupted]")
    finally:
        messages_path = os.path.join(run_dir, "messages.json")
        save_messages(messages, messages_path)
        tee.logln(f"Saved: {messages_path}")
        tee.close()


if __name__ == "__main__":
    main()
