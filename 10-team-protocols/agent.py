"""10: Team protocols. Shutdown and plan approval, both matched by a request id.

Run it:
    uv run python 10-team-protocols/agent.py
    uv run python 10-team-protocols/agent.py "spawn alice to write hello.txt"
"""

import json
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import llm  # noqa: E402

WORKDIR = Path.cwd()
TEAM_DIR = WORKDIR / ".team"
INBOX_DIR = TEAM_DIR / "inbox"
MAX_STEPS = 30
PLAN_WAIT_SECONDS = 120

SYSTEM = (
    f"You are a team lead in {WORKDIR}. Spawn teammates for parts of the job "
    "and talk to them through their inboxes. Review each plan a teammate sends "
    "with plan_approval. Stop a teammate with shutdown_request. Be brief."
)

CHAT_TYPES = ["broadcast", "message"]
VALID_MSG_TYPES = {
    *CHAT_TYPES,
    "shutdown_request",
    "shutdown_response",
    "plan_approval_request",
    "plan_approval_response",
}

shutdown_requests = {}
plan_requests = {}
_tracker_lock = threading.Lock()


def new_request_id() -> str:
    return uuid.uuid4().hex[:8]


class MessageBus:
    """One JSONL file per agent. Senders append a line. The owner reads and clears it."""

    def __init__(self, inbox_dir: Path):
        self.dir = inbox_dir
        self.lock = threading.Lock()

    def send(self, sender: str, to: str, content: str, msg_type: str = "message", extra: dict | None = None) -> str:
        if msg_type not in VALID_MSG_TYPES:
            return f"Error: unknown type '{msg_type}'. Use one of {sorted(VALID_MSG_TYPES)}."
        msg = {"type": msg_type, "from": sender, "content": content, "timestamp": time.time(), **(extra or {})}
        with self.lock:
            self.dir.mkdir(parents=True, exist_ok=True)
            with open(self.dir / f"{to}.jsonl", "a") as inbox:
                inbox.write(json.dumps(msg) + "\n")
        return f"Sent {msg_type} to {to}"

    def read_inbox(self, name: str) -> list:
        path = self.dir / f"{name}.jsonl"
        with self.lock:
            if not path.exists():
                return []
            lines = path.read_text().splitlines()
            path.write_text("")
        return [json.loads(line) for line in lines if line.strip()]

    def has_mail(self, name: str) -> bool:
        path = self.dir / f"{name}.jsonl"
        return path.exists() and path.stat().st_size > 0

    def broadcast(self, sender: str, content: str, teammates: list) -> str:
        names = [name for name in teammates if name != sender]
        for name in names:
            self.send(sender, name, content, "broadcast")
        return f"Broadcast to {len(names)} teammates"


BUS = MessageBus(INBOX_DIR)


def _safe_path(path: str) -> Path:
    full = (WORKDIR / path).resolve()
    if not full.is_relative_to(WORKDIR):
        raise ValueError(f"Path escapes the work folder: {path}")
    return full


def run_bash(command: str) -> str:
    if any(bad in command for bad in ("rm -rf /", "sudo", "shutdown", "reboot")):
        return "Error: dangerous command blocked."
    try:
        done = subprocess.run(command, shell=True, cwd=WORKDIR, capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        return "Error: the command ran for more than 120 seconds."
    return (done.stdout + done.stderr).strip()[:50_000] or "(no output)"


def run_read(path: str, limit: int | None = None) -> str:
    lines = _safe_path(path).read_text().splitlines()
    if limit and limit < len(lines):
        lines = lines[:limit] + [f"... ({len(lines) - limit} more lines)"]
    return "\n".join(lines)[:50_000]


def run_write(path: str, content: str) -> str:
    file = _safe_path(path)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(content)
    return f"Wrote {len(content)} bytes to {path}"


def run_edit(path: str, old_text: str, new_text: str) -> str:
    file = _safe_path(path)
    text = file.read_text()
    if old_text not in text:
        return f"Error: text not found in {path}"
    file.write_text(text.replace(old_text, new_text, 1))
    return f"Edited {path}"


def run_tool(handlers: dict, call: llm.ToolCall) -> str:
    handler = handlers.get(call.name)
    if handler is None:
        return f"Unknown tool: {call.name}"
    try:
        return handler(**call.args)
    except Exception as error:
        return f"Error: {error}"


BASE_TOOLS = [
    llm.tool("bash", "Run a shell command.", command={"type": "string"}),
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a file. Give limit to read only the first lines.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}, "limit": {"type": "integer"}},
                "required": ["path"],
            },
        },
    },
    llm.tool("write_file", "Write text to a file.", path={"type": "string"}, content={"type": "string"}),
    llm.tool(
        "edit_file",
        "Replace exact text in a file.",
        path={"type": "string"},
        old_text={"type": "string"},
        new_text={"type": "string"},
    ),
]

SEND_MESSAGE = {
    "type": "function",
    "function": {
        "name": "send_message",
        "description": "Send a message to one teammate's inbox. Use 'lead' for the lead.",
        "parameters": {
            "type": "object",
            "properties": {
                "to": {"type": "string"},
                "content": {"type": "string"},
                "msg_type": {"type": "string", "enum": CHAT_TYPES},
            },
            "required": ["to", "content"],
        },
    },
}

TEAMMATE_TOOLS = BASE_TOOLS + [
    SEND_MESSAGE,
    llm.tool("read_inbox", "Read and clear your inbox."),
    llm.tool(
        "shutdown_response",
        "Answer a shutdown_request. Approve to stop now, or reject to keep working.",
        request_id={"type": "string"},
        approve={"type": "boolean"},
        reason={"type": "string"},
    ),
    llm.tool("plan_approval", "Send a plan to the lead and wait for the answer.", plan={"type": "string"}),
]


class TeammateManager:
    """Keeps the team list in config.json and runs each teammate in its own thread."""

    def __init__(self, team_dir: Path):
        self.dir = team_dir
        self.config_path = team_dir / "config.json"
        self.lock = threading.Lock()
        self.threads: dict[str, threading.Thread] = {}
        self.config = self._load_config()

    def _load_config(self) -> dict:
        if not self.config_path.exists():
            return {"team_name": "default", "members": []}
        config = json.loads(self.config_path.read_text())
        for member in config["members"]:
            if member["status"] == "working":
                member["status"] = "idle"
        return config

    def _save_config(self) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        self.config_path.write_text(json.dumps(self.config, indent=2))

    def _find_member(self, name: str) -> dict | None:
        return next((m for m in self.config["members"] if m["name"] == name), None)

    def _set_status(self, name: str, status: str) -> None:
        with self.lock:
            self._find_member(name)["status"] = status
            self._save_config()

    def spawn(self, name: str, role: str, prompt: str) -> str:
        with self.lock:
            member = self._find_member(name)
            if member and member["status"] == "working":
                return f"Error: '{name}' is still working."
            if member is None:
                member = {"name": name}
                self.config["members"].append(member)
            member.update(role=role, status="working")
            self._save_config()
        thread = threading.Thread(target=self._teammate_loop, args=(name, role, prompt), daemon=True)
        self.threads[name] = thread
        thread.start()
        return f"Spawned '{name}' (role: {role})"

    def _teammate_loop(self, name: str, role: str, prompt: str) -> None:
        system = (
            f"You are '{name}', role: {role}, in {WORKDIR}. Before big work, send your plan with "
            "plan_approval and follow the answer. Answer every shutdown_request with shutdown_response. "
            "Use send_message to tell 'lead' when you are done."
        )
        messages = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
        handlers = self._handlers_for(name)
        try:
            for _ in range(MAX_STEPS):
                for msg in BUS.read_inbox(name):
                    messages.append({"role": "user", "content": json.dumps(msg)})
                reply = llm.chat(messages=messages, tools=TEAMMATE_TOOLS)
                messages.append(reply.message)
                if not reply.tool_calls:
                    break
                approved_shutdown = False
                for call in reply.tool_calls:
                    output = run_tool(handlers, call)
                    print(f"  [{name}] {call.name}: {output[:120]}")
                    messages.append(llm.tool_result(call, output))
                    approved_shutdown = approved_shutdown or output == "Shutdown approved."
                if approved_shutdown:
                    self._set_status(name, "shutdown")
                    return
        except Exception as error:
            print(f"  [{name}] stopped: {error}")
        self._set_status(name, "idle")

    def _handlers_for(self, name: str) -> dict:
        return {
            "bash": run_bash,
            "read_file": run_read,
            "write_file": run_write,
            "edit_file": run_edit,
            "send_message": lambda to, content, msg_type="message": BUS.send(name, to, content, msg_type),
            "read_inbox": lambda: json.dumps(BUS.read_inbox(name), indent=2),
            "shutdown_response": lambda request_id, approve, reason: answer_shutdown(name, request_id, approve, reason),
            "plan_approval": lambda plan: submit_plan(name, plan),
        }

    def status_of(self, name: str) -> str | None:
        member = self._find_member(name)
        return member["status"] if member else None

    def list_all(self) -> str:
        if not self.config["members"]:
            return "No teammates."
        lines = [f"Team: {self.config['team_name']}"]
        lines += [f"  {m['name']} ({m['role']}): {m['status']}" for m in self.config["members"]]
        return "\n".join(lines)

    def member_names(self) -> list:
        return [m["name"] for m in self.config["members"]]

    def busy(self) -> bool:
        return any(thread.is_alive() for thread in self.threads.values())


TEAM = TeammateManager(TEAM_DIR)


def handle_shutdown_request(teammate: str) -> str:
    """Lead side: ask a teammate to stop. The teammate decides."""
    if TEAM.status_of(teammate) != "working":
        return f"'{teammate}' is not running, so there is nothing to stop."
    request_id = new_request_id()
    with _tracker_lock:
        shutdown_requests[request_id] = {"target": teammate, "status": "pending"}
    BUS.send("lead", teammate, "Please finish up and shut down.", "shutdown_request", {"request_id": request_id})
    return f"Shutdown request {request_id} sent to '{teammate}' (status: pending)"


def answer_shutdown(sender: str, request_id: str, approve: bool, reason: str) -> str:
    """Teammate side: approve or reject a shutdown request."""
    with _tracker_lock:
        request = shutdown_requests.get(request_id)
        if request is None or request["target"] != sender:
            return f"Error: no shutdown request '{request_id}' for you."
        request["status"] = "approved" if approve else "rejected"
    BUS.send(sender, "lead", reason, "shutdown_response", {"request_id": request_id, "approve": approve})
    return f"Shutdown {request['status']}."


def _check_shutdown_status(request_id: str) -> str:
    with _tracker_lock:
        return json.dumps(shutdown_requests.get(request_id, {"error": f"unknown request_id '{request_id}'"}))


def submit_plan(sender: str, plan: str) -> str:
    """Teammate side: send a plan, then wait for the answer with the same request id."""
    request_id = new_request_id()
    with _tracker_lock:
        plan_requests[request_id] = {"from": sender, "plan": plan, "status": "pending"}
    BUS.send(sender, "lead", plan, "plan_approval_request", {"request_id": request_id})
    other_messages = []
    deadline = time.monotonic() + PLAN_WAIT_SECONDS
    while time.monotonic() < deadline:
        for msg in BUS.read_inbox(sender):
            if msg["type"] == "plan_approval_response" and msg.get("request_id") == request_id:
                return json.dumps({"answer": msg, "other_messages": other_messages})
            other_messages.append(msg)
        time.sleep(0.2)
    return json.dumps({"answer": "No answer from the lead yet.", "other_messages": other_messages})


def handle_plan_review(request_id: str, approve: bool, feedback: str) -> str:
    """Lead side: approve or reject a plan by its request id."""
    with _tracker_lock:
        request = plan_requests.get(request_id)
        if request is None:
            return f"Error: unknown plan request_id '{request_id}'"
        request["status"] = "approved" if approve else "rejected"
    BUS.send(
        "lead",
        request["from"],
        feedback,
        "plan_approval_response",
        {"request_id": request_id, "approve": approve, "feedback": feedback},
    )
    return f"Plan {request['status']} for '{request['from']}'"

TOOL_HANDLERS = {
    "bash": run_bash,
    "read_file": run_read,
    "write_file": run_write,
    "edit_file": run_edit,
    "spawn_teammate": TEAM.spawn,
    "list_teammates": TEAM.list_all,
    "send_message": lambda to, content, msg_type="message": BUS.send("lead", to, content, msg_type),
    "read_inbox": lambda: json.dumps(BUS.read_inbox("lead"), indent=2),
    "broadcast": lambda content: BUS.broadcast("lead", content, TEAM.member_names()),
    "shutdown_request": handle_shutdown_request,
    "shutdown_response": _check_shutdown_status,
    "plan_approval": handle_plan_review,
}

TOOLS = BASE_TOOLS + [
    llm.tool(
        "spawn_teammate",
        "Start a named teammate that works in its own thread.",
        name={"type": "string"},
        role={"type": "string"},
        prompt={"type": "string"},
    ),
    llm.tool("list_teammates", "List every teammate with role and status."),
    SEND_MESSAGE,
    llm.tool("read_inbox", "Read and clear the lead's inbox."),
    llm.tool("broadcast", "Send one message to every teammate.", content={"type": "string"}),
    llm.tool("shutdown_request", "Ask a teammate to shut down. Gives back a request_id.", teammate={"type": "string"}),
    llm.tool("shutdown_response", "Check a shutdown request by its request_id.", request_id={"type": "string"}),
    llm.tool(
        "plan_approval",
        "Approve or reject a teammate's plan by its request_id.",
        request_id={"type": "string"},
        approve={"type": "boolean"},
        feedback={"type": "string"},
    ),
]


def agent_loop(messages: list) -> str:
    while True:
        inbox = BUS.read_inbox("lead")
        if inbox:
            messages.append({"role": "user", "content": f"<inbox>{json.dumps(inbox, indent=2)}</inbox>"})
        reply = llm.chat(messages=messages, tools=TOOLS)
        messages.append(reply.message)
        if not reply.tool_calls:
            return reply.text
        for call in reply.tool_calls:
            output = run_tool(TOOL_HANDLERS, call)
            print(f"\033[33m> {call.name}: {output[:200]}\033[0m")
            messages.append(llm.tool_result(call, output))


def main() -> None:
    history = [{"role": "system", "content": SYSTEM}]
    if len(sys.argv) > 1:
        history.append({"role": "user", "content": " ".join(sys.argv[1:])})
        print(agent_loop(history))
        while TEAM.busy() or BUS.has_mail("lead"):
            if BUS.has_mail("lead"):
                print(agent_loop(history))
            time.sleep(0.5)
        print(TEAM.list_all())
        return
    print(f"10 team protocols in {WORKDIR}. Type /team, /inbox, or q to quit.")
    while True:
        try:
            task = input("\033[36m10 >> \033[0m").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if task.lower() in ("q", "quit", "exit"):
            break
        if task == "/team":
            print(TEAM.list_all())
        elif task == "/inbox":
            print(json.dumps(BUS.read_inbox("lead"), indent=2))
        elif task:
            history.append({"role": "user", "content": task})
            print(agent_loop(history))


if __name__ == "__main__":
    try:
        main()
    except llm.SetupError as error:
        sys.exit(str(error))
