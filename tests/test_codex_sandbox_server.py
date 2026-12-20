import asyncio
import importlib.util
import json
from pathlib import Path


def _load_codex_sandbox_server():
    server_path = Path(__file__).resolve().parents[1] / "codex-sandbox" / "server.py"
    spec = importlib.util.spec_from_file_location("codex_sandbox_server", server_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_codex_exec_command_uses_current_cli_flags():
    server = _load_codex_sandbox_server()

    command = server._build_codex_exec_command(
        workdir="/workspace",
        sandbox="workspace-write",
        model="malt-simple",
        api_base="https://llm.example.test/v1",
        output_file="/tmp/codex-output.txt",
    )

    assert "--ask-for-approval" not in command
    assert command[0:2] == ["codex", "exec"]
    assert "--sandbox" in command
    assert command[command.index("--sandbox") + 1] == "workspace-write"
    assert "--dangerously-bypass-approvals-and-sandbox" not in command
    assert "--model" in command
    assert command[command.index("--model") + 1] == "malt-simple"
    assert "model_provider=\"opencolab\"" in command
    assert "model_providers.opencolab.base_url=\"https://llm.example.test/v1\"" in command
    assert "model_providers.opencolab.env_key=\"OPENAI_API_KEY\"" in command
    assert "model_providers.opencolab.wire_api=\"responses\"" in command


def test_codex_sandbox_requires_api_key(monkeypatch):
    server = _load_codex_sandbox_server()

    monkeypatch.setattr(server, "SANDBOX_API_KEY", "")

    try:
        server._require_auth(None)
    except Exception as exc:
        assert getattr(exc, "status_code", None) == 503
    else:
        raise AssertionError("sandbox accepted unauthenticated request")


def test_codex_sandbox_rejects_workdir_outside_workspace():
    server = _load_codex_sandbox_server()

    try:
        server._safe_workdir("/tmp")
    except Exception as exc:
        assert getattr(exc, "status_code", None) == 400
    else:
        raise AssertionError("sandbox accepted workdir outside the workspace")


def test_stream_stdout_lines_handles_lines_larger_than_64kib(tmp_path):
    server = _load_codex_sandbox_server()
    progress_path = tmp_path / "progress.jsonl"

    large_payload = "x" * 200_000
    line_one = json.dumps({"type": "item.completed", "text": large_payload}) + "\n"
    line_two = json.dumps({"type": "turn.completed", "message": "done"})
    raw_bytes = (line_one + line_two).encode("utf-8")

    async def _run():
        # Use default 64 KiB StreamReader limit to confirm readline() limit is bypassed.
        reader = asyncio.StreamReader()
        reader.feed_data(raw_bytes)
        reader.feed_eof()
        stdout_lines: list[str] = []
        await server._stream_stdout_lines(reader, progress_path, stdout_lines)
        return stdout_lines

    stdout_lines = asyncio.run(_run())
    assert stdout_lines == [line_one, line_two]
    assert progress_path.read_text(encoding="utf-8") == line_one + line_two
    events = server._parse_json_events("".join(stdout_lines))
    assert len(events) == 2
    assert len(events[0]["text"]) == 200_000
    assert events[1]["message"] == "done"
