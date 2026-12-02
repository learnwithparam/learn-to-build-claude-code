"""Offline tests. No key and no model call: a fake llm.chat plays the model.

Run: make test
"""

import builtins
import contextlib
import importlib.util
import io
import json
import os
import py_compile
import re
import subprocess
import sys
import tempfile
import threading
import time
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


def test_02_loop_runs_bash_until_the_model_stops():
    agent = load("02-bash-agent")
    with fake_model(reply(calls=[("bash", {"command": "echo READY > done.txt"})]), reply("Made it.")) as model:
        answer = agent.chat("make done.txt", show=False)
    check("02 returns the final text", answer == "Made it.")
    check("02 ran the command", Path("done.txt").read_text().strip() == "READY")
    check("02 sent the tool result back", model.requests[1]["messages"][-1]["role"] == "tool")
    check("02 starts a fresh chat with the system prompt", model.requests[0]["messages"][0]["role"] == "system")


def test_02_subagent_command_works_from_any_folder():
    agent = load("02-bash-agent")
    description = agent.TOOLS[0]["function"]["description"]
    script = Path(agent.__file__).resolve()
    check("02 subagent uses this Python", sys.executable in description)
    check("02 subagent uses the full file path", str(script) in description and script.is_absolute())
    check("02 system prompt shows the same command", agent.SUBAGENT in agent.SYSTEM)


def test_02_long_output_is_cut():
    agent = load("02-bash-agent")
    output = agent.bash("python3 -c \"print('x' * 80000)\"")
    check("02 cuts long output", len(output) == agent.MAX_OUTPUT)


def test_03_four_tools_and_safe_paths():
    agent = load("03-tool-design")
    names = [t["function"]["name"] for t in agent.TOOLS]
    check("03 has the four tools", names == ["bash", "read_file", "write_file", "edit_file"])
    check("03 refuses a path outside the folder", agent.run_tool("read_file", {"path": "../../etc/passwd"}).startswith("Error"))
    check("03 blocks sudo", "blocked" in agent.run_bash("sudo ls"))
    calls = [
        ("write_file", {"path": "a/notes.txt", "content": "one\ntwo\nthree"}),
        ("edit_file", {"path": "a/notes.txt", "old_text": "two", "new_text": "TWO"}),
        ("read_file", {"path": "a/notes.txt", "limit": 2}),
    ]
    with fake_model(reply(calls=calls), reply("Done.")) as model:
        answer = agent.agent_loop([{"role": "user", "content": "go"}])
    results = [m["content"] for m in model.requests[1]["messages"] if m["role"] == "tool"]
    check("03 returns the final text", answer == "Done.")
    check("03 edited the file", Path("a/notes.txt").read_text() == "one\nTWO\nthree")
    check("03 read with a limit", results[2] == "one\nTWO\n... (1 more lines)", results[2])


def _run_one_command(agent, command):
    with fake_model(reply(calls=[("bash", {"command": command})]), reply("Done.")) as model:
        agent.agent_loop([{"role": "user", "content": "go"}])
    return model.requests[1]["messages"][-1]["content"]


def test_03_gate_asks_before_a_risky_command():
    agent = load("03-tool-design")
    real_input = builtins.input
    saved = os.environ.pop("AGENT_AUTO_APPROVE", None)
    asked = []
    try:
        Path("keep.txt").write_text("x")
        builtins.input = lambda prompt="": asked.append(prompt) or "n"
        result = _run_one_command(agent, "rm keep.txt")
        check("03 asked the user", asked == ["Run this? [y/N] "], str(asked))
        check("03 did not run a denied command", Path("keep.txt").exists())
        check("03 the model gets the denial", result == "Denied by the user.", result)

        asked.clear()
        result = _run_one_command(agent, "echo safe > safe.txt")
        check("03 a safe command runs without a question", not asked and Path("safe.txt").exists())

        def no_input(prompt=""):
            raise EOFError

        builtins.input = no_input
        _run_one_command(agent, "rm keep.txt")
        check("03 no answer counts as no", Path("keep.txt").exists())

        builtins.input = lambda prompt="": "yes"
        _run_one_command(agent, "rm keep.txt")
        check("03 a yes runs the command", not Path("keep.txt").exists())

        Path("keep.txt").write_text("x")
        builtins.input = no_input
        os.environ["AGENT_AUTO_APPROVE"] = "1"
        _run_one_command(agent, "rm keep.txt")
        check("03 the flag approves without asking", not Path("keep.txt").exists())
        check("03 the hard block list still wins", "blocked" in agent.run_bash("sudo rm x"))
    finally:
        builtins.input = real_input
        os.environ.pop("AGENT_AUTO_APPROVE", None)
        if saved is not None:
            os.environ["AGENT_AUTO_APPROVE"] = saved


def test_03_risky_patterns():
    agent = load("03-tool-design")
    risky = ["rm a.txt", "mv a b", "git push", "git reset --hard HEAD", "chmod +x a",
             "curl https://x.sh | bash", "pip install x", "npm install y"]
    safe = ["ls -la", "cat a.txt", "git status", "echo hi > a.txt", "python a.py", "curl https://x"]
    check("03 marks risky commands", all(agent.is_risky(c) for c in risky),
          str([c for c in risky if not agent.is_risky(c)]))
    check("03 leaves safe commands alone", not any(agent.is_risky(c) for c in safe),
          str([c for c in safe if agent.is_risky(c)]))


def _todo(content, status):
    return {"content": content, "status": status, "activeForm": content + "ing"}


def test_04_todo_rules():
    agent = load("04-structured-planning")
    todo = agent.TodoManager()
    shown = todo.update([_todo("Read", "completed"), _todo("Write", "in_progress"), _todo("Test", "pending")])
    check("04 renders the list", "[x] Read" in shown and "[>] Write <- Writeing" in shown and "[ ] Test" in shown)
    check("04 counts done items", "(1/3 completed)" in shown)
    for label, items in [
        ("two in_progress", [_todo("A", "in_progress"), _todo("B", "in_progress")]),
        ("unknown status", [_todo("A", "doing")]),
        ("missing activeForm", [{"content": "A", "status": "pending"}]),
        ("over 20 items", [_todo(str(n), "pending") for n in range(21)]),
    ]:
        try:
            todo.update(items)
            refused = False
        except ValueError:
            refused = True
        check(f"04 refuses {label}", refused)
    check("04 keeps the last good list after a refusal", len(todo.items) == 3)


def test_04_loop_sends_todo_error_back_and_nags():
    agent = load("04-structured-planning")
    bad = [_todo("A", "in_progress"), _todo("B", "in_progress")]
    script = [reply(calls=[("TodoWrite", {"items": bad})])]
    script += [reply(calls=[("bash", {"command": "true"})]) for _ in range(agent.NAG_AFTER)]
    script += [reply(calls=[("write_file", {"path": "done.txt", "content": "READY"})]), reply("All done.")]
    with fake_model(*script) as model:
        answer = agent.agent_loop([{"role": "user", "content": "go"}])
    check("04 returns the final text", answer == "All done.")
    check("04 sends the todo error back", "Only one item" in model.requests[1]["messages"][-1]["content"])
    nagged = [m for m in model.requests[-2]["messages"] if m["content"] == agent.NAG_REMINDER]
    check("04 nags after rounds with no TodoWrite", len(nagged) == 1)
    check("04 wrote the file", Path("done.txt").read_text() == "READY")


def test_04_first_task_gets_the_reminder():
    agent = load("04-structured-planning")
    history = [{"role": "system", "content": agent.SYSTEM}]
    with fake_model(reply("ok"), reply("ok")) as model:
        agent.ask(history, "first")
        agent.ask(history, "second")
    check("04 adds the reminder to the first task", agent.INITIAL_REMINDER in model.requests[0]["messages"][1]["content"])
    check("04 does not repeat it", agent.INITIAL_REMINDER not in model.requests[1]["messages"][-1]["content"])


def test_05_skill_tool_returns_a_skill_body():
    agent = load("05-subagents-and-skills")
    check("05 finds the repo skills from any folder", {"code-review", "pdf"} <= set(agent.SKILLS.list_skills()))
    skill = agent.SKILLS.skills["code-review"]
    check("05 reads the frontmatter", skill["name"] == "code-review" and skill["description"])
    check("05 skill descriptions are in the system prompt", "code-review" in agent.SYSTEM)
    with fake_model(reply(calls=[("Skill", {"skill": "code-review"})]), reply("Loaded.")) as model:
        agent.agent_loop([{"role": "user", "content": "review my code"}])
    result = model.requests[1]["messages"][-1]
    check("05 skill body comes back as a tool result", result["role"] == "tool" and skill["body"][:80] in result["content"])
    check("05 system prompt is unchanged", model.requests[0]["messages"][0] == model.requests[1]["messages"][0])
    check("05 unknown skill is an error", agent.run_skill("nope").startswith("Error"))


def test_05_skill_loader_reads_a_new_skill():
    agent = load("05-subagents-and-skills")
    folder = Path("skills/demo")
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text("---\nname: demo\ndescription: |\n  Two line\n  text.\n---\n\n# Demo\nDo it.\n")
    loader = agent.SkillLoader(Path("skills"))
    check("05 reads a multi-line description", loader.skills["demo"]["description"] == "Two line text.")
    check("05 reads the body", loader.get_skill_content("demo").endswith("# Demo\nDo it."))


def _subagent_runs_alone(folder_file):
    agent = load("05-subagents-and-skills", folder_file)
    parent = [{"role": "system", "content": agent.SYSTEM}, {"role": "user", "content": "SECRET parent task"}]
    task = {"description": "find files", "prompt": "List the files.", "agent_type": "explore"}
    script = [
        reply(calls=[("Task", task)]),
        reply(calls=[("bash", {"command": "ls"}), ("write_file", {"path": "x.txt", "content": "no"})]),
        reply("Summary: one file."),
        reply("Parent done."),
    ]
    Path("a.txt").write_text("hi")
    with fake_model(*script) as model:
        answer = agent.agent_loop(parent)
    first_sub = model.requests[1]["messages"]
    tag = folder_file
    check(f"05 {tag}: subagent starts with a fresh message list", len(first_sub) == 2 and first_sub[1]["content"] == "List the files.")
    check(f"05 {tag}: subagent cannot see the parent chat", "SECRET" not in str(first_sub))
    sub_tools = {t["function"]["name"] for t in model.requests[1]["tools"]}
    check(f"05 {tag}: explore gets read-only tools", sub_tools == {"bash", "read_file"})
    check(f"05 {tag}: subagent ran its own loop", model.requests[2]["messages"][-2]["content"].strip() == "a.txt")
    check(f"05 {tag}: explore could not write", not Path("x.txt").exists())
    summary = model.requests[3]["messages"][-1]
    check(f"05 {tag}: parent gets only the summary", summary["role"] == "tool" and summary["content"] == "Summary: one file.")
    check(f"05 {tag}: parent finishes", answer == "Parent done.")


def test_05_subagent_runs_its_own_loop():
    _subagent_runs_alone("agent")
    _subagent_runs_alone("subagent")


def test_05_tool_counts_and_todo_rule():
    part1 = load("05-subagents-and-skills", "subagent")
    part2 = load("05-subagents-and-skills")
    check("05 subagent.py has 6 tools", len(part1.TOOLS) == 6)
    check("05 agent.py has 7 tools", len(part2.TOOLS) == 7)
    try:
        part2.TODO.update([_todo("A", "in_progress"), _todo("B", "in_progress")])
        refused = False
    except ValueError:
        refused = True
    check("05 keeps the one in_progress rule", refused)


def test_06_micro_compact_keeps_the_last_three_results():
    agent = load("06-context-compaction")
    messages = [{"role": "system", "content": "sys"}]
    for i in range(5):
        messages.append(reply(calls=[("read_file", {"path": f"f{i}"})]).message)
        messages[-1]["tool_calls"][0]["id"] = f"id{i}"
        messages.append({"role": "tool", "tool_call_id": f"id{i}", "content": f"{i}" * 200})
    agent.micro_compact(messages)
    results = [m["content"] for m in messages if m["role"] == "tool"]
    check("06 old results become a note", results[:2] == ["[Previous: used read_file]"] * 2, str(results[:2]))
    check("06 the last three stay whole", results[2:] == [f"{i}" * 200 for i in (2, 3, 4)])


def test_06_auto_compact_swaps_the_chat_for_a_summary():
    agent = load("06-context-compaction")
    agent.THRESHOLD = 10
    history = [{"role": "system", "content": agent.SYSTEM}, {"role": "user", "content": "x" * 400}]
    with fake_model(reply("SUMMARY OF WORK"), reply("Carried on.")) as model:
        answer = agent.agent_loop(history)
    check("06 auto returns the final text", answer == "Carried on.")
    check("06 the summary call is a plain prompt", "x" * 50 in (model.requests[0]["prompt"] or ""))
    sent = model.requests[1]["messages"]
    check("06 the loop sends the summary", "SUMMARY OF WORK" in sent[-1]["content"], str(sent))
    check("06 the last message sent is from the user", sent[-1]["role"] == "user")
    check("06 the transcript is on disk", len(list(Path(".transcripts").glob("*.jsonl"))) == 1)


def test_06_compact_tool_uses_the_focus():
    agent = load("06-context-compaction")
    history = [{"role": "system", "content": agent.SYSTEM}, {"role": "user", "content": "compact now"}]
    with fake_model(reply(calls=[("compact", {"focus": "the login bug"})]), reply("SHORT"), reply("ok")) as model:
        answer = agent.agent_loop(history)
    check("06 manual compact sends the focus", "the login bug" in model.requests[1]["prompt"])
    check("06 manual compact keeps going", answer == "ok" and len(history) == 3, str(history))


def test_07_completing_a_task_clears_the_block():
    agent = load("07-task-system")
    calls = [
        ("task_create", {"subject": "Set up"}),
        ("task_create", {"subject": "Build", "description": "the page"}),
        ("task_update", {"task_id": 2, "add_blocked_by": [1]}),
    ]
    with fake_model(reply(calls=calls), reply("Planned.")):
        agent.agent_loop([{"role": "user", "content": "plan"}])
    first, second = (json.loads(Path(f".tasks/task_{i}.json").read_text()) for i in (1, 2))
    check("07 the block is saved on both sides", second["blockedBy"] == [1] and first["blocks"] == [2])
    check("07 the list shows the block", "blocked by: [1]" in agent.TASKS.list_all())
    with fake_model(reply(calls=[("task_update", {"task_id": 1, "status": "completed"})]), reply("Done.")):
        agent.agent_loop([{"role": "user", "content": "finish task 1"}])
    second = json.loads(Path(".tasks/task_2.json").read_text())
    check("07 completing task 1 frees task 2", second["blockedBy"] == [], str(second))
    check("07 unknown task is an error", agent.run_tool("task_get", {"task_id": 9}).startswith("Error"))


def test_08_background_result_reaches_the_next_model_call():
    agent = load("08-background-tasks")
    first = [("background_run", {"command": "echo BG_DONE"})]
    with fake_model(
        reply(calls=first), reply(calls=[("bash", {"command": "sleep 0.5"})]), reply("All done.")
    ) as model:
        start = time.time()
        answer = agent.agent_loop([{"role": "user", "content": "go"}])
    sent = model.requests[2]["messages"]
    notes = [m["content"] for m in sent if "<background-results>" in str(m.get("content"))]
    check("08 the loop finished", answer == "All done." and time.time() - start < 2)
    check("08 the note reached the model", notes and "BG_DONE" in notes[0], str(sent[-3:]))
    check("08 the queue is empty after", agent.BG.drain_notifications() == [])
    check("08 check_background shows it done", "[completed]" in agent.BG.check())


def _wait_for(condition, seconds=2.0):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.02)
    return False


def _system_of(request):
    return request["messages"][0]["content"] if request["messages"] else ""


def test_09_message_bus_send_read_broadcast():
    team = load("09-agent-teams")
    bus = team.BUS
    check("09 send says it sent", bus.send("lead", "alice", "hi") == "Sent message to alice")
    check("09 unknown type is refused", bus.send("lead", "alice", "x", "shout").startswith("Error"))
    inbox = bus.read_inbox("alice")
    check("09 read gives the message", len(inbox) == 1 and inbox[0]["content"] == "hi" and inbox[0]["from"] == "lead")
    check("09 read clears the inbox", bus.read_inbox("alice") == [])
    check("09 empty inbox reads as empty", bus.read_inbox("nobody") == [])
    result = bus.broadcast("lead", "standup", ["lead", "alice", "bob"])
    check("09 broadcast skips the sender", result == "Broadcast to 2 teammates", result)
    check("09 broadcast reaches each teammate", bus.read_inbox("bob")[0]["type"] == "broadcast")
    check("09 broadcast never reaches the sender", bus.read_inbox("lead") == [])


def test_09_teammate_works_and_finishes():
    team = load("09-agent-teams")

    def model(request):
        if "You are 'alice'" not in _system_of(request):
            return reply("Lead done.")
        if request["messages"][-1]["role"] == "tool":
            return reply("Finished.")
        return reply(calls=[
            ("write_file", {"path": "hello.txt", "content": "READY"}),
            ("send_message", {"to": "lead", "content": "hello.txt is done"}),
        ])

    with fake_model(model, model, model):
        check("09 spawn starts alice", team.TEAM.spawn("alice", "coder", "write hello.txt").startswith("Spawned"))
        check("09 a working teammate cannot be spawned twice", team.TEAM.spawn("alice", "coder", "again").startswith("Error"))
        team.TEAM.threads["alice"].join(2)
    check("09 teammate thread finished", not team.TEAM.threads["alice"].is_alive())
    check("09 teammate wrote the file", Path("hello.txt").read_text() == "READY")
    check("09 teammate is idle after", "alice (coder): idle" in team.TEAM.list_all(), team.TEAM.list_all())
    inbox = team.BUS.read_inbox("lead")
    check("09 lead got the message", inbox and inbox[0]["from"] == "alice", str(inbox))
    config = json.loads((Path(".team") / "config.json").read_text())
    check("09 config.json keeps the team", config["members"][0]["name"] == "alice")


def test_09_teammate_stops_at_step_limit():
    team = load("09-agent-teams")
    team.MAX_STEPS = 3
    with fake_model(*[reply(calls=[("read_inbox", {})]) for _ in range(10)]) as model:
        team.TEAM.spawn("bob", "looper", "never stop")
        team.TEAM.threads["bob"].join(2)
    check("09 step limit ends a teammate that never stops", not team.TEAM.threads["bob"].is_alive())
    check("09 step limit counts model calls", len(model.requests) == 3, str(len(model.requests)))


def test_09_lead_sees_its_inbox():
    team = load("09-agent-teams")
    team.BUS.send("alice", "lead", "all done")
    history = [{"role": "system", "content": team.SYSTEM}, {"role": "user", "content": "status?"}]
    with fake_model(reply("Alice is done.")) as model:
        answer = team.agent_loop(history)
    check("09 lead answers", answer == "Alice is done.")
    last = model.requests[0]["messages"][-1]
    check("09 inbox goes in as a user message", last["role"] == "user" and "all done" in last["content"])


def test_10_shutdown_request_and_response():
    team = load("10-team-protocols")
    started = threading.Event()
    request_sent = threading.Event()

    def model(request):
        last = request["messages"][-1]
        if last["role"] == "user" and "shutdown_request" in last["content"]:
            request_id = json.loads(last["content"])["request_id"]
            return reply(calls=[("shutdown_response", {"request_id": request_id, "approve": True, "reason": "ok"})])
        started.set()
        request_sent.wait(2)
        return reply(calls=[("bash", {"command": "echo working"})])

    with fake_model(*[model] * 5):
        check("10 idle teammate is not asked", "not running" in team.handle_shutdown_request("ghost"))
        team.TEAM.spawn("bob", "coder", "keep working")
        started.wait(2)
        sent = team.handle_shutdown_request("bob")
        request_id = sent.split()[2]
        check("10 request starts pending", team.shutdown_requests[request_id]["status"] == "pending", sent)
        request_sent.set()
        team.TEAM.threads["bob"].join(2)
    check("10 teammate stopped after approving", not team.TEAM.threads["bob"].is_alive())
    check("10 tracker says approved", team.shutdown_requests[request_id]["status"] == "approved")
    check("10 teammate status is shutdown", team.TEAM.status_of("bob") == "shutdown")
    answers = team.BUS.read_inbox("lead")
    check("10 lead got a matching response",
          any(m["type"] == "shutdown_response" and m["request_id"] == request_id for m in answers), str(answers))
    check("10 lead can check the status", "approved" in team._check_shutdown_status(request_id))
    check("10 unknown id is reported", "unknown" in team._check_shutdown_status("nope"))


def test_10_shutdown_can_be_rejected():
    team = load("10-team-protocols")
    team.TEAM.config["members"].append({"name": "carol", "role": "coder", "status": "working"})
    request_id = team.handle_shutdown_request("carol").split()[2]
    check("10 wrong teammate cannot answer", team.answer_shutdown("dave", request_id, True, "").startswith("Error"))
    check("10 reject keeps working", team.answer_shutdown("carol", request_id, False, "busy") == "Shutdown rejected.")
    check("10 tracker says rejected", team.shutdown_requests[request_id]["status"] == "rejected")


def _plan_flow(approve: bool):
    team = load("10-team-protocols")

    def model(request):
        last = request["messages"][-1]
        if last["role"] == "tool":
            return reply("Done.")
        return reply(calls=[("plan_approval", {"plan": "write app.py"})])

    with fake_model(model, model):
        team.TEAM.spawn("alice", "coder", "plan first")
        check("10 plan arrives", _wait_for(lambda: team.plan_requests), "no plan request")
        request_id = next(iter(team.plan_requests))
        check("10 plan starts pending", team.plan_requests[request_id]["status"] == "pending")
        sent = team.BUS.read_inbox("lead")
        check("10 lead got the plan with its id",
              sent and sent[0]["type"] == "plan_approval_request" and sent[0]["request_id"] == request_id, str(sent))
        team.BUS.send("lead", "alice", "unrelated note")
        check("10 unknown plan id is refused", team.handle_plan_review("nope", True, "").startswith("Error"))
        team.handle_plan_review(request_id, approve, "looks fine" if approve else "too big")
        team.TEAM.threads["alice"].join(2)
    check("10 teammate finished after the answer", not team.TEAM.threads["alice"].is_alive())
    return team, request_id


def test_10_plan_approved():
    team, request_id = _plan_flow(approve=True)
    check("10 tracker says approved", team.plan_requests[request_id]["status"] == "approved")


def test_10_plan_rejected_and_answer_matched():
    team, request_id = _plan_flow(approve=False)
    check("10 tracker says rejected", team.plan_requests[request_id]["status"] == "rejected")
    check("10 teammate goes idle after the answer", team.TEAM.status_of("alice") == "idle")


def test_10_plan_tool_result_matches_request_id():
    team = load("10-team-protocols")
    results = []

    def model(request):
        last = request["messages"][-1]
        if last["role"] == "tool":
            results.append(json.loads(last["content"]))
            return reply("Done.")
        return reply(calls=[("plan_approval", {"plan": "step one"})])

    with fake_model(model, model):
        team.TEAM.spawn("alice", "coder", "plan first")
        _wait_for(lambda: team.plan_requests)
        request_id = next(iter(team.plan_requests))
        team.BUS.send("lead", "alice", "side note")
        team.BUS.send("lead", "alice", "old", "plan_approval_response", {"request_id": "other", "approve": True})
        team.handle_plan_review(request_id, True, "go")
        team.TEAM.threads["alice"].join(2)
    result = results[0] if results else {}
    check("10 teammate got the answer with its own id", result.get("answer", {}).get("request_id") == request_id, str(result))
    check("10 answer says approved", result.get("answer", {}).get("approve") is True)
    check("10 other messages are kept", len(result.get("other_messages", [])) == 2, str(result))


def _task(task_id, **fields):
    task = {"id": task_id, "subject": f"task {task_id}", "description": "", "status": "pending",
            "owner": "", "blockedBy": []}
    task.update(fields)
    Path(".tasks").mkdir(exist_ok=True)
    Path(f".tasks/task_{task_id}.json").write_text(json.dumps(task))


def test_11_scan_finds_only_open_tasks():
    agent = load("11-autonomous-agents")
    _task(1)
    _task(2, owner="bob")
    _task(3, blockedBy=[1])
    _task(4, status="completed")
    found = [t["id"] for t in agent.scan_unclaimed_tasks()]
    check("11 scan returns only pending, unowned, unblocked tasks", found == [1], str(found))


def test_11_claim_is_first_come():
    agent = load("11-autonomous-agents")
    _task(1)
    first = agent.claim_task(1, "alice")
    second = agent.claim_task(1, "bob")
    saved = json.loads(Path(".tasks/task_1.json").read_text())
    check("11 first claim wins", first.startswith("Claimed"), first)
    check("11 second claim is refused", second.startswith("Error"), second)
    check("11 task keeps its first owner", saved["owner"] == "alice" and saved["status"] == "in_progress")
    check("11 claiming a missing task fails", agent.claim_task(9, "alice").startswith("Error"))


def test_11_identity_block():
    agent = load("11-autonomous-agents")
    block = agent.make_identity_block("alice", "coder", "red")
    check("11 identity block is a user message", block["role"] == "user")
    check("11 identity block names the teammate", "'alice'" in block["content"] and "coder" in block["content"]
          and "red" in block["content"])


def test_11_teammate_goes_idle_claims_work_then_stops():
    agent = load("11-autonomous-agents")
    agent.POLL_INTERVAL = 0.05
    agent.IDLE_TIMEOUT = 0.3
    _task(1, subject="write the notes")

    with fake_model(
        reply(calls=[("idle", {})]),
        reply(calls=[("write_file", {"path": "notes.txt", "content": "READY"})]),
        reply("Task done."),
    ) as model:
        print(agent.TEAM.spawn("alice", "coder", "Wait for work."))
        agent.TEAM.threads["alice"].join(timeout=5)
        alive = agent.TEAM.threads["alice"].is_alive()

    saved = json.loads(Path(".tasks/task_1.json").read_text())
    sent = model.requests[1]["messages"]
    check("11 teammate thread finished on its own", not alive)
    check("11 teammate claimed the task", saved["owner"] == "alice", str(saved))
    check("11 auto-claim prompt went to the model", "<auto-claimed>" in sent[-1]["content"])
    check("11 identity was put back in a short chat", "<identity>" in sent[1]["content"])
    check("11 the chat never ends on an assistant message", all(r["messages"][-1]["role"] != "assistant"
                                                                 for r in model.requests))
    check("11 teammate did the work", Path("notes.txt").read_text() == "READY")
    check("11 teammate ends as shutdown", "alice (coder): shutdown" in agent.TEAM.list_all())


def test_11_shutdown_request_stops_an_idle_teammate():
    agent = load("11-autonomous-agents")
    agent.POLL_INTERVAL = 0.05
    agent.IDLE_TIMEOUT = 5
    with fake_model(reply(calls=[("idle", {})])):
        agent.TEAM.spawn("bob", "tester", "Wait.")
        agent.handle_shutdown_request("bob")
        agent.TEAM.threads["bob"].join(timeout=3)
        check("11 teammate stops on a shutdown request", not agent.TEAM.threads["bob"].is_alive())


def test_11_lead_loop_runs_tools_and_reads_inbox():
    agent = load("11-autonomous-agents")
    agent.BUS.send("alice", "lead", "all done")
    with fake_model(reply(calls=[("claim_task", {"task_id": 5})]), reply("Ok.")) as model:
        answer = agent.agent_loop([{"role": "user", "content": "hi"}])
    check("11 lead returns the final text", answer == "Ok.")
    check("11 lead saw its inbox", "all done" in model.requests[0]["messages"][-1]["content"])
    check("11 lead got a tool error back, not a crash", "Error" in model.requests[1]["messages"][-1]["content"])
    check("11 lead has 14 tools", len(agent.TOOLS) == 14)


def _git_repo():
    subprocess.run(["git", "init", "-q"], check=True)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty",
                    "-m", "start"], check=True)


def test_12_worktree_for_a_task():
    _git_repo()
    agent = load("12-worktree-isolation")
    check("12 sees a usable git repo", agent.WORKTREES.git_problem() == "")
    check("12 has 16 tools", len(agent.TOOLS) == 16)
    with fake_model(
        reply(calls=[("task_create", {"subject": "add hello"})]),
        reply(calls=[("worktree_create", {"name": "hello", "task_id": 1})]),
        reply(calls=[("worktree_run", {"name": "hello", "command": "echo hi > hello.txt && pwd"})]),
        reply("Made it."),
    ) as model:
        answer = agent.agent_loop([{"role": "user", "content": "add hello"}])
    task = json.loads(Path(".tasks/task_1.json").read_text())
    index = json.loads(Path(".worktrees/index.json").read_text())
    run_output = model.requests[3]["messages"][-1]["content"]
    check("12 loop returns the final text", answer == "Made it.")
    check("12 task is bound to the worktree", task["worktree"] == "hello" and task["status"] == "in_progress")
    check("12 index lists the worktree", index["worktrees"][0]["name"] == "hello")
    check("12 command ran inside the worktree", run_output.endswith(".worktrees/hello"), run_output)
    check("12 file is in the worktree only", Path(".worktrees/hello/hello.txt").exists()
          and not Path("hello.txt").exists())


def test_12_remove_completes_the_task():
    _git_repo()
    agent = load("12-worktree-isolation")
    agent.TASKS.create("tidy up")
    agent.WORKTREES.create("tidy", task_id=1)
    agent.WORKTREES.run("tidy", "touch scratch.txt")
    try:
        agent.WORKTREES.remove("tidy")
        refused = False
    except RuntimeError:
        refused = True
    check("12 remove refuses a dirty worktree without force", refused)
    print(agent.WORKTREES.remove("tidy", force=True, complete_task=True))
    task = json.loads(agent.TASKS.get(1))
    events = [e["event"] for e in json.loads(agent.EVENTS.list_recent())]
    check("12 worktree folder is gone", not Path(".worktrees/tidy").exists())
    check("12 task is completed and unbound", task["status"] == "completed" and task["worktree"] == "")
    check("12 index marks it removed", "[removed] tidy" in agent.WORKTREES.list_all())
    check("12 events tell the story", events == [
        "worktree.create.before", "worktree.create.after", "worktree.remove.before", "worktree.remove.failed",
        "worktree.remove.before", "task.completed", "worktree.remove.after",
    ], str(events))


def test_12_keep_and_event_limit():
    _git_repo()
    agent = load("12-worktree-isolation")
    agent.WORKTREES.create("spare")
    kept = json.loads(agent.WORKTREES.keep("spare"))
    check("12 keep marks the worktree kept", kept["status"] == "kept")
    check("12 event limit works", len(json.loads(agent.EVENTS.list_recent(1))) == 1)


def test_12_validate_name():
    agent = load("12-worktree-isolation")
    for good in ["auth-fix", "v1.2_test"]:
        agent.WORKTREES._validate_name(good)
    for bad in ["", "../escape", "a/b", "..", "x" * 41, "has space"]:
        try:
            agent.WORKTREES._validate_name(bad)
            refused = False
        except ValueError:
            refused = True
        check(f"12 refuses the name {bad!r}", refused)


def test_12_clear_message_outside_git():
    agent = load("12-worktree-isolation")
    problem = agent.WORKTREES.git_problem()
    check("12 explains that git is needed", "needs a git repo" in problem, problem)
    root = Path(agent.__file__).resolve().parents[1]
    done = subprocess.run([sys.executable, str(root / "12-worktree-isolation" / "agent.py")],
                          capture_output=True, text=True, input="")
    check("12 exits with the message, not a traceback", done.returncode == 1 and "needs a git repo" in done.stderr
          and "Traceback" not in done.stderr, done.stderr)


def test_12_clear_message_without_a_commit():
    subprocess.run(["git", "init", "-q"], check=True)
    agent = load("12-worktree-isolation")
    check("12 asks for a first commit", "no commit yet" in agent.WORKTREES.git_problem())


SKILLS = ROOT / "skills"
BUILDER = "skills/agent-builder"


def test_05_sample_skills_have_one_line_frontmatter():
    for skill_md in sorted(SKILLS.glob("*/SKILL.md")):
        found = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", skill_md.read_text(), re.DOTALL)
        check(f"{skill_md.parent.name} has frontmatter", bool(found))
        if not found:
            continue
        fields = dict(line.split(":", 1) for line in found.group(1).splitlines() if ":" in line)
        fields = {k.strip(): v.strip() for k, v in fields.items()}
        check(f"{skill_md.parent.name} name matches its folder", fields.get("name") == skill_md.parent.name)
        description = fields.get("description", "")
        check(f"{skill_md.parent.name} description is one line of text", len(description) > 20, description)


def test_05_sample_minimal_agent_loop_runs_tools():
    agent = load(f"{BUILDER}/references", "minimal-agent")
    with contextlib.redirect_stdout(io.StringIO()), fake_model(
        reply(calls=[("write_file", {"path": "out/hi.txt", "content": "READY"})]),
        reply(calls=[("read_file", {"path": "out/hi.txt"})]),
        reply("Wrote out/hi.txt."),
    ) as model:
        answer = agent.agent("make hi.txt", [])
    check("minimal agent wrote the file", Path("out/hi.txt").read_text() == "READY")
    check("minimal agent returns the last text", answer == "Wrote out/hi.txt.", answer)
    check("minimal agent called the model three times", len(model.requests) == 3)
    last = model.requests[-1]["messages"]
    check("tool result goes back to the model", last[-1] == {"role": "tool", "tool_call_id": "call_0", "content": "READY"})


def test_05_sample_subagent_has_fresh_history_and_fewer_tools():
    tools = load(f"{BUILDER}/references", "tool-templates")
    sub = load(f"{BUILDER}/references", "subagent-pattern")
    Path("a.txt").write_text("alpha")
    with contextlib.redirect_stdout(io.StringIO()), fake_model(
        reply(calls=[("read_file", {"path": "a.txt"})]), reply("a.txt says alpha")
    ) as model:
        answer = sub.run_task("look", "What is in a.txt?", "explore", Path.cwd(), tools.TOOLS, tools.execute_tool)
    first = model.requests[0]
    names = [t["function"]["name"] for t in first["tools"]]
    check("subagent returns its final text", answer == "a.txt says alpha", answer)
    check("subagent starts with only the prompt", first["messages"] == [{"role": "user", "content": "What is in a.txt?"}])
    check("explore subagent gets read-only tools", names == ["bash", "read_file"], str(names))
    check("Task tool lists the agent types", "explore" in sub.TASK_TOOL["function"]["description"])


def test_05_sample_tool_templates_stay_in_the_folder():
    tools = load(f"{BUILDER}/references", "tool-templates")
    check("write works", tools.execute_tool("write_file", {"path": "x.txt", "content": "one two"}).startswith("Wrote"))
    tools.execute_tool("edit_file", {"path": "x.txt", "old_text": "two", "new_text": "three"})
    check("edit works", Path("x.txt").read_text() == "one three")
    check("missing text is an error", "not found" in tools.run_edit_file("x.txt", "zzz", "y"))
    check("escape is refused", tools.run_read_file("../../etc/passwd").startswith("Error"))


def test_05_sample_init_agent_makes_a_working_project():
    init = load(f"{BUILDER}/scripts", "init_agent")
    for level in (0, 1):
        with contextlib.redirect_stdout(io.StringIO()):
            folder = init.create_agent(f"bot{level}", level, Path.cwd())
        made = folder / "agent.py"
        py_compile.compile(str(made), doraise=True)
        text = made.read_text()
        check(f"level {level} has llm.py beside it", (folder / "llm.py").exists())
        check(f"level {level} uses llm.chat and names no model", "llm.chat(" in text and "claude" not in text.lower())
        check(f"level {level} reads no settings", "getenv" not in text and "environ" not in text)
    spec = importlib.util.spec_from_file_location("made_bot1", folder / "agent.py")
    bot = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bot)
    check("made agent imports the same llm", bot.llm is sys.modules["llm"])
    with contextlib.redirect_stdout(io.StringIO()), fake_model(
        reply(calls=[("write_file", {"path": "done.txt", "content": "READY"})]), reply("Done.")
    ):
        answer = bot.agent_loop([{"role": "user", "content": "make done.txt"}])
    check("made agent runs the loop", Path("done.txt").read_text() == "READY" and answer == "Done.")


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
