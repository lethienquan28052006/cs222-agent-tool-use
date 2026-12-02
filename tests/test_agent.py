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
    assert execute_action("sleep 2", timeout=1) == "Error: Command timed out after 1 seconds."


def test_build_messages_has_system_then_user():
    msgs = build_messages("list files")
    assert [m["role"] for m in msgs] == ["system", "user"]
    assert msgs[1]["content"] == "list files"
    assert "bash-action" in msgs[0]["content"]
