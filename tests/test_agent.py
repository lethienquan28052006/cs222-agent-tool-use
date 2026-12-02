import os
from datetime import datetime

from agent import parse_action, execute_action, build_messages, make_run_dir, TeeLogger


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


def test_execute_action_uses_cwd_and_files_land_there(tmp_path):
    out = execute_action("pwd && echo hi > made.txt", cwd=str(tmp_path))
    assert str(tmp_path) in out
    assert (tmp_path / "made.txt").read_text().strip() == "hi"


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


def test_execute_action_captures_stdout(tmp_path):
    assert execute_action("echo hello", cwd=str(tmp_path)).strip() == "hello"


def test_execute_action_merges_stderr(tmp_path):
    assert "boom" in execute_action("echo boom 1>&2", cwd=str(tmp_path))


def test_execute_action_times_out(tmp_path):
    assert (
        execute_action("sleep 2", cwd=str(tmp_path), timeout=1)
        == "Error: Command timed out after 1 seconds."
    )


def test_build_messages_has_system_then_user():
    msgs = build_messages("list files")
    assert [m["role"] for m in msgs] == ["system", "user"]
    assert msgs[1]["content"] == "list files"
    assert "bash-action" in msgs[0]["content"]
