"""Offline tests. No key and no model call: a fake llm.chat plays the model.

Run: make test
"""

import contextlib
import importlib.util
import json
import os
import py_compile
import sys
import tempfile
import threading
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import llm  # noqa: E402

MODULES = sorted(p.parent.name for p in ROOT.glob("[0-9][0-9]-*/agent.py"))
failures: list[str] = []


def check(label: str, condition: bool, detail: str = "") -> None:
    print(f"  {'ok  ' if condition else 'FAIL'} {label}")
    if not condition:
        failures.append(f"{label} {detail}".strip())


def reply(text: str = "", calls: list[tuple[str, dict]] = ()) -> llm.Reply:
    """What the model would send back: some text, and maybe some tool calls."""
    tool_calls = [llm.ToolCall(f"call_{i}", name, args) for i, (name, args) in enumerate(calls)]
    message = {"role": "assistant", "content": text}
    if tool_calls:
        message["tool_calls"] = [
            {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": json.dumps(c.args)}}
            for c in tool_calls
        ]
    return llm.Reply(text, tool_calls, message)


class FakeModel:
    """Answers each llm.chat call from a list. A callable in the list gets the request."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.requests: list[dict] = []
        self.lock = threading.Lock()

    def __call__(self, prompt=None, **request):
        with self.lock:
            request["prompt"] = prompt
            request["messages"] = [dict(m) for m in request.get("messages") or []]
            self.requests.append(request)
            answer = self.replies.pop(0) if self.replies else reply("Done.")
        return answer(request) if callable(answer) else answer


@contextlib.contextmanager
def fake_model(*replies):
    real = llm.chat
    model = FakeModel(replies)
    llm.chat = model
    try:
        yield model
    finally:
        llm.chat = real


def load(folder: str, name: str = "agent"):
    """Import one module file. Call it inside the test, so the module sees the temp folder."""
    path = ROOT / folder / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"m{folder[:2]}_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_file_compiles():
    files = [p for p in ROOT.rglob("*.py") if ".venv" not in p.parts]
    for path in files:
        try:
            py_compile.compile(str(path), doraise=True)
            ok = True
        except py_compile.PyCompileError:
            ok = False
        check(f"{path.relative_to(ROOT)} compiles", ok)


def test_every_module_imports():
    for folder in MODULES:
        load(folder)
        check(f"{folder} imports without a key", True)


def test_01_loop_runs_tools_until_the_model_stops():
    agent = load("01-agent-loop")
    task = [{"role": "user", "content": "make hello.txt"}]
    with fake_model(reply(calls=[("bash", {"command": "echo READY > hello.txt"})]), reply("Made it.")) as model:
        answer = agent.agent_loop(task)
    check("01 returns the final text", answer == "Made it.")
    check("01 ran the command", Path("hello.txt").read_text().strip() == "READY")
    check("01 sent the tool result back", model.requests[1]["messages"][-1]["role"] == "tool")


def run_all() -> int:
    tests = [(name, f) for name, f in globals().items() if name.startswith("test_") and callable(f)]
    home = Path.cwd()
    for name, test in tests:
        print(name)
        with tempfile.TemporaryDirectory() as folder:
            os.chdir(folder)
            try:
                test()
            except Exception:
                check(f"{name} ran", False, traceback.format_exc(limit=3))
            finally:
                os.chdir(home)
    print(f"tests: {len(failures)} failed" if failures else "tests: all passed")
    for failure in failures:
        print("  " + failure)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(run_all())
