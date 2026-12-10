import sys
from types import SimpleNamespace

import pytest

from zero_starter.agent import Agent
from zero_starter.brain import Brain, tool_call
from zero_starter.tools import build_registry


def make_agent(folders, brain=None, approve=lambda *_: False, steps=6):
    return Agent(brain or Brain("unused", fake=True), build_registry(*folders, approve=approve),
                 folders[1], "Workshop helper", steps)


def test_fake_never_imports_provider(folders, monkeypatch):
    monkeypatch.setitem(sys.modules, "litellm", None)
    assert "Fake result" in make_agent(folders).run("time")


def test_restart_recalls_approved_memory(folders):
    assert '"status": "ok"' in make_agent(folders, approve=lambda *_: True).run("remember I like short answers")
    assert "I like short answers" in make_agent(folders).run("memory")


def test_fake_denial_is_visible(folders):
    assert '"status": "denied"' in make_agent(folders).run("note An idea")
    assert not (folders[0] / "notes.md").exists()


def test_step_limit(folders):
    calls = []
    class Endless:
        def complete(self, *_):
            calls.append(1)
            return tool_call("current_time", {})
    assert "Step limit" in make_agent(folders, Endless(), steps=3).run("go")
    assert len(calls) == 3


def test_multiple_calls_stop_before_execution(folders):
    class Batch:
        def complete(self, *_):
            answer = tool_call("save_note", {"text": "x"})
            answer["tool_calls"] *= 2
            return answer
    assert "one tool" in make_agent(folders, Batch(), approve=lambda *_: pytest.fail("must not dispatch")).run("go")


def test_malformed_tool_json_is_returned_as_data(folders):
    class Malformed:
        def complete(self, messages, _):
            if messages[-1]["role"] == "tool":
                return {"content": messages[-1]["content"]}
            answer = tool_call("save_note", {})
            answer["tool_calls"][0]["function"]["arguments"] = "{bad"
            return answer
    assert "Invalid JSON" in make_agent(folders, Malformed()).run("go")


@pytest.mark.parametrize("steps", [0, 21, True, 2.5])
def test_invalid_step_limits(folders, steps):
    with pytest.raises(ValueError):
        make_agent(folders, steps=steps)


def test_trigger_write_still_asks(folders):
    approvals = []
    agent = make_agent(folders, approve=lambda *args: approvals.append(args) or False)
    assert "denied" in agent.run("note Trigger note", event={"source": "scheduled_wake"})
    assert approvals == [("save_note", {"text": "Trigger note"})]


@pytest.mark.parametrize("prompt", ["Review new file", "Read the new file if provided, then propose one useful note."])
def test_file_trigger_reads_new_file(folders, prompt):
    (folders[0] / "idea with spaces.txt").write_text("Reading buddy", encoding="utf-8")
    answer = make_agent(folders).run(prompt, event={"source": "new_file", "path": "idea with spaces.txt"})
    assert "Reading buddy" in answer


@pytest.mark.parametrize("model,key", [("anthropic/example", "ANTHROPIC_API_KEY"), ("openai/example", "OPENAI_API_KEY"), ("openrouter/provider/example", "OPENROUTER_API_KEY")])
def test_live_provider_routing_without_network(monkeypatch, model, key):
    monkeypatch.setenv(key, "synthetic-key")
    calls = []
    def completion(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="hello", tool_calls=[]))])
    monkeypatch.setitem(sys.modules, "litellm", SimpleNamespace(completion=completion))
    assert Brain(model).complete([{"role": "user", "content": "hi"}], [])["content"] == "hello"
    assert calls[0]["model"] == model and calls[0]["api_key"] == "synthetic-key"
    assert calls[0]["timeout"] == 30


def test_missing_key_fails_clearly():
    with pytest.raises(ValueError, match="ANTHROPIC_API_KEY"):
        Brain("anthropic/example").complete([], [])


def test_provider_error_does_not_leak(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-secret")
    def fail(**kwargs):
        raise RuntimeError("synthetic-secret in headers")
    monkeypatch.setitem(sys.modules, "litellm", SimpleNamespace(completion=fail))
    with pytest.raises(ValueError, match="details suppressed") as caught:
        Brain("openai/example").complete([], [])
    assert "synthetic-secret" not in str(caught.value)
