import os
import re
import subprocess
import sys
import warnings
from datetime import datetime

from dotenv import load_dotenv
from litellm import completion

load_dotenv()

warnings.filterwarnings("ignore", category=UserWarning, module="pydantic")

DEFAULT_MODEL = "openai/gpt-4o-mini"
DEFAULT_TIMEOUT = 30
RUNS_BASE = "runs"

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


def query_lm(messages: list[dict[str, str]], model: str = DEFAULT_MODEL) -> str:
    response = completion(model=model, messages=messages)
    return response.choices[0].message.content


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
    run_dir = os.path.join(base, stamp)
    n = 2
    while os.path.exists(run_dir):
        run_dir = os.path.join(base, f"{stamp}-{n}")
        n += 1
    os.makedirs(run_dir, exist_ok=True)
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


def main() -> None:
    task = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else input("Task: ")
    if not task.strip():
        print("No task given.")
        return

    model = os.environ.get("MODEL", DEFAULT_MODEL)
    print(f"Model: {model}")

    messages = build_messages(task)
    while True:
        lm_output = query_lm(messages, model=model)
        print("\nLM output", lm_output)
        messages.append({"role": "assistant", "content": lm_output})

        action = parse_action(lm_output)
        print("Action", action)

        if not action:
            messages.append({"role": "user", "content": MALFORMED_OUTPUT_MESSAGE})
            continue

        if action == "exit":
            print("LM requested to quit - loop ended.")
            break

        output = execute_action(action)
        print("Output", output)
        messages.append({"role": "user", "content": output or "(No output)"})


if __name__ == "__main__":
    main()
