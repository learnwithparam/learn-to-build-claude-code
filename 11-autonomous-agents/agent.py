"""11: Autonomous agents. Teammates go idle, watch the task board and claim work on their own.

Run it:
    uv run python 11-autonomous-agents/agent.py
    uv run python 11-autonomous-agents/agent.py "make two tasks, then spawn alice to do them"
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
TASKS_DIR = WORKDIR / ".tasks"

POLL_INTERVAL = 5
IDLE_TIMEOUT = 60
MAX_WORK_ROUNDS = 50

TASK_FORMAT = (
    '{"id": 1, "subject": "...", "description": "...", "status": "pending", '
    '"owner": "", "blockedBy": []}'
)
SYSTEM = (
    f"You are a team lead in {WORKDIR}. Teammates are autonomous: they find work themselves. "
    f"The task board is the .tasks folder. Each task is a file .tasks/task_<id>.json "
    f"like {TASK_FORMAT}. Make tasks with write_file, then spawn teammates. Be brief."
)

VALID_MSG_TYPES = ["message", "broadcast", "shutdown_request", "shutdown_response", "plan_approval_response"]

shutdown_requests = {}
plan_requests = {}
_tracker_lock = threading.Lock()
_claim_lock = threading.Lock()


class MessageBus:
    """One JSONL inbox file per teammate. Reading an inbox empties it."""

    def __init__(self, inbox_dir: Path):
        self.dir = inbox_dir
        self.dir.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()

    def send(self, sender: str, to: str, content: str, msg_type: str = "message", extra: dict = None) -> str:
        if msg_type not in VALID_MSG_TYPES:
            return f"Error: unknown type '{msg_type}'. Use one of {VALID_MSG_TYPES}"
        msg = {"type": msg_type, "from": sender, "content": content, "timestamp": time.time(), **(extra or {})}
        with self.lock, open(self.dir / f"{to}.jsonl", "a") as inbox:
            inbox.write(json.dumps(msg) + "\n")
        return f"Sent {msg_type} to {to}"

    def read_inbox(self, name: str) -> list:
        path = self.dir / f"{name}.jsonl"
        with self.lock:
            if not path.exists():
                return []
            lines = path.read_text().splitlines()
            path.write_text("")
        return [json.loads(line) for line in lines if line]

    def broadcast(self, sender: str, content: str, teammates: list) -> str:
        others = [name for name in teammates if name != sender]
        for name in others:
            self.send(sender, name, content, "broadcast")
        return f"Broadcast to {len(others)} teammates"


BUS = MessageBus(INBOX_DIR)


def scan_unclaimed_tasks() -> list:
    """Tasks that are pending, have no owner and wait on nothing."""
    TASKS_DIR.mkdir(exist_ok=True)
    unclaimed = []
    for path in sorted(TASKS_DIR.glob("task_*.json")):
        task = json.loads(path.read_text())
        if task.get("status") == "pending" and not task.get("owner") and not task.get("blockedBy"):
            unclaimed.append(task)
    return unclaimed


def claim_task(task_id: int, owner: str) -> str:
    """Take a task. The lock and the owner check stop two teammates taking the same one."""
    with _claim_lock:
        path = TASKS_DIR / f"task_{task_id}.json"
        if not path.exists():
            return f"Error: task {task_id} not found"
        task = json.loads(path.read_text())
        if task.get("owner") and task["owner"] != owner:
            return f"Error: task {task_id} is already owned by {task['owner']}"
        task["owner"] = owner
        task["status"] = "in_progress"
        path.write_text(json.dumps(task, indent=2))
    return f"Claimed task #{task_id} for {owner}"


def make_identity_block(name: str, role: str, team_name: str) -> dict:
    return {
        "role": "user",
        "content": f"<identity>You are '{name}', role: {role}, team: {team_name}. Continue your work.</identity>",
    }


def optional(spec: dict, *names: str) -> dict:
    """Let the model leave out some parameters of a tool."""
    parameters = spec["function"]["parameters"]
    parameters["required"] = [p for p in parameters["required"] if p not in names]
    return spec


STRING = {"type": "string"}
INTEGER = {"type": "integer"}
BOOLEAN = {"type": "boolean"}
MSG_TYPE = {"type": "string", "enum": VALID_MSG_TYPES}

BASE_TOOLS = [
    llm.tool("bash", "Run a shell command.", command=STRING),
    optional(llm.tool("read_file", "Read a file.", path=STRING, limit=INTEGER), "limit"),
    llm.tool("write_file", "Write text to a file.", path=STRING, content=STRING),
    llm.tool("edit_file", "Replace exact text in a file.", path=STRING, old_text=STRING, new_text=STRING),
]

TEAMMATE_TOOLS = BASE_TOOLS + [
    optional(
        llm.tool("send_message", "Send a message to a teammate.", to=STRING, content=STRING, msg_type=MSG_TYPE),
        "msg_type",
    ),
    llm.tool("read_inbox", "Read and empty your inbox."),
    optional(
        llm.tool("shutdown_response", "Answer a shutdown request.", request_id=STRING, approve=BOOLEAN, reason=STRING),
        "reason",
    ),
    llm.tool("plan_approval", "Send a plan to the lead for approval.", plan=STRING),
    llm.tool("idle", "Say you have no more work. You will wait and pick up new tasks."),
    llm.tool("claim_task", "Claim a task from the board by id.", task_id=INTEGER),
]


class TeammateManager:
    def __init__(self, team_dir: Path):
        self.dir = team_dir
        self.dir.mkdir(exist_ok=True)
        self.config_path = self.dir / "config.json"
        self.config = self._load_config()
        self.threads = {}
        self.lock = threading.Lock()

    def _load_config(self) -> dict:
        if self.config_path.exists():
            return json.loads(self.config_path.read_text())
        return {"team_name": "default", "members": []}

    def _find_member(self, name: str) -> dict | None:
        return next((m for m in self.config["members"] if m["name"] == name), None)

    def _set_status(self, name: str, status: str) -> None:
        with self.lock:
            member = self._find_member(name)
            if member:
                member["status"] = status
                self.config_path.write_text(json.dumps(self.config, indent=2))

    def spawn(self, name: str, role: str, prompt: str) -> str:
        running = self.threads.get(name)
        if running and running.is_alive():
            return f"Error: '{name}' is already running"
        with self.lock:
            member = self._find_member(name)
            if member is None:
                member = {"name": name}
                self.config["members"].append(member)
            member.update(role=role, status="working")
            self.config_path.write_text(json.dumps(self.config, indent=2))
        thread = threading.Thread(target=self._loop, args=(name, role, prompt), daemon=True)
        self.threads[name] = thread
        thread.start()
        return f"Spawned '{name}' (role: {role})"

    def _loop(self, name: str, role: str, prompt: str) -> None:
        team_name = self.config["team_name"]
        system = (
            f"You are '{name}', role: {role}, team: {team_name}, in {WORKDIR}. "
            "Call idle when you have no more work. You will pick up new tasks on your own."
        )
        messages = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
        while True:
            if self._work(name, messages) == "shutdown":
                break
            self._set_status(name, "idle")
            if self._idle(name, role, team_name, messages) == "shutdown":
                break
            self._set_status(name, "working")
        self._set_status(name, "shutdown")

    def _work(self, name: str, messages: list) -> str:
        """WORK phase: the agent loop, until the model stops, calls idle or runs out of rounds."""
        for _ in range(MAX_WORK_ROUNDS):
            if self._take_inbox(name, messages) == "shutdown":
                return "shutdown"
            try:
                reply = llm.chat(messages=messages, tools=TEAMMATE_TOOLS)
            except Exception as error:
                print(f"  [{name}] stopped: {error}")
                return "shutdown"
            messages.append(reply.message)
            if not reply.tool_calls:
                return "idle"
            for call in reply.tool_calls:
                output = self._exec(name, call.name, call.args)
                print(f"  [{name}] {call.name}: {output[:120]}")
                messages.append(llm.tool_result(call, output))
            if any(call.name == "idle" for call in reply.tool_calls):
                return "idle"
        return "idle"

    def _idle(self, name: str, role: str, team_name: str, messages: list) -> str:
        """IDLE phase: poll the inbox and the board. Give up after IDLE_TIMEOUT seconds."""
        for _ in range(max(1, int(IDLE_TIMEOUT / POLL_INTERVAL))):
            time.sleep(POLL_INTERVAL)
            news = self._take_inbox(name, messages)
            if news:
                return news
            for task in scan_unclaimed_tasks():
                if claim_task(task["id"], name).startswith("Claimed"):
                    if len(messages) <= 4:
                        messages.insert(1, make_identity_block(name, role, team_name))
                        messages.insert(2, {"role": "assistant", "content": f"I am {name}. Continuing."})
                    messages.append({
                        "role": "user",
                        "content": f"<auto-claimed>Task #{task['id']}: {task['subject']}\n"
                        f"{task.get('description', '')}</auto-claimed>",
                    })
                    print(f"  [{name}] auto-claimed task #{task['id']}")
                    return "work"
        print(f"  [{name}] idle for {IDLE_TIMEOUT}s, shutting down")
        return "shutdown"

    def _take_inbox(self, name: str, messages: list) -> str:
        """Move new mail into the chat. Returns "shutdown", "work" or "" for no mail."""
        inbox = BUS.read_inbox(name)
        for msg in inbox:
            if msg.get("type") == "shutdown_request":
                return "shutdown"
            messages.append({"role": "user", "content": json.dumps(msg)})
        return "work" if inbox else ""

    def _exec(self, sender: str, tool_name: str, args: dict) -> str:
        try:
            if tool_name in BASE_HANDLERS:
                return BASE_HANDLERS[tool_name](**args)
            if tool_name == "send_message":
                return BUS.send(sender, args["to"], args["content"], args.get("msg_type", "message"))
            if tool_name == "read_inbox":
                return json.dumps(BUS.read_inbox(sender), indent=2)
            if tool_name == "shutdown_response":
                approve = args["approve"]
                with _tracker_lock:
                    if args["request_id"] in shutdown_requests:
                        shutdown_requests[args["request_id"]]["status"] = "approved" if approve else "rejected"
                BUS.send(sender, "lead", args.get("reason", ""), "shutdown_response",
                         {"request_id": args["request_id"], "approve": approve})
                return f"Shutdown {'approved' if approve else 'rejected'}"
            if tool_name == "plan_approval":
                req_id = uuid.uuid4().hex[:8]
                with _tracker_lock:
                    plan_requests[req_id] = {"from": sender, "plan": args["plan"], "status": "pending"}
                BUS.send(sender, "lead", args["plan"], "plan_approval_response", {"request_id": req_id})
                return f"Plan sent (request_id={req_id}). Wait for the lead to answer."
            if tool_name == "idle":
                return "Going idle. You will pick up new tasks on your own."
            if tool_name == "claim_task":
                return claim_task(args["task_id"], sender)
            return f"Unknown tool: {tool_name}"
        except Exception as error:
            return f"Error: {error}"

    def list_all(self) -> str:
        if not self.config["members"]:
            return "No teammates."
        lines = [f"Team: {self.config['team_name']}"]
        lines += [f"  {m['name']} ({m['role']}): {m['status']}" for m in self.config["members"]]
        return "\n".join(lines)

    def member_names(self) -> list:
        return [m["name"] for m in self.config["members"]]


TEAM = TeammateManager(TEAM_DIR)


def safe_path(p: str) -> Path:
    path = (WORKDIR / p).resolve()
    if not path.is_relative_to(WORKDIR):
        raise ValueError(f"Path escapes workspace: {p}")
    return path


def run_bash(command: str) -> str:
    if any(bad in command for bad in ["rm -rf /", "sudo", "shutdown", "reboot"]):
        return "Error: dangerous command blocked"
    try:
        done = subprocess.run(command, shell=True, cwd=WORKDIR, capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        return "Error: the command ran for more than 120 seconds."
    return (done.stdout + done.stderr).strip()[:50_000] or "(no output)"


def run_read(path: str, limit: int = None) -> str:
    lines = safe_path(path).read_text().splitlines()
    if limit and limit < len(lines):
        lines = lines[:limit] + [f"... ({len(lines) - limit} more lines)"]
    return "\n".join(lines)[:50_000]


def run_write(path: str, content: str) -> str:
    file = safe_path(path)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(content)
    return f"Wrote {len(content)} bytes to {path}"


def run_edit(path: str, old_text: str, new_text: str) -> str:
    file = safe_path(path)
    text = file.read_text()
    if old_text not in text:
        return f"Error: text not found in {path}"
    file.write_text(text.replace(old_text, new_text, 1))
    return f"Edited {path}"


BASE_HANDLERS = {"bash": run_bash, "read_file": run_read, "write_file": run_write, "edit_file": run_edit}


def handle_shutdown_request(teammate: str) -> str:
    req_id = uuid.uuid4().hex[:8]
    with _tracker_lock:
        shutdown_requests[req_id] = {"target": teammate, "status": "pending"}
    BUS.send("lead", teammate, "Please shut down.", "shutdown_request", {"request_id": req_id})
    return f"Shutdown request {req_id} sent to '{teammate}'"


def handle_plan_review(request_id: str, approve: bool, feedback: str = "") -> str:
    with _tracker_lock:
        req = plan_requests.get(request_id)
        if not req:
            return f"Error: unknown plan request_id '{request_id}'"
        req["status"] = "approved" if approve else "rejected"
    BUS.send("lead", req["from"], feedback, "plan_approval_response",
             {"request_id": request_id, "approve": approve, "feedback": feedback})
    return f"Plan {req['status']} for '{req['from']}'"


def check_shutdown_status(request_id: str) -> str:
    with _tracker_lock:
        return json.dumps(shutdown_requests.get(request_id, {"error": "not found"}))


TOOL_HANDLERS = {
    **BASE_HANDLERS,
    "spawn_teammate": TEAM.spawn,
    "list_teammates": TEAM.list_all,
    "send_message": lambda to, content, msg_type="message": BUS.send("lead", to, content, msg_type),
    "read_inbox": lambda: json.dumps(BUS.read_inbox("lead"), indent=2),
    "broadcast": lambda content: BUS.broadcast("lead", content, TEAM.member_names()),
    "shutdown_request": handle_shutdown_request,
    "shutdown_response": check_shutdown_status,
    "plan_approval": handle_plan_review,
    "idle": lambda: "The lead does not idle.",
    "claim_task": lambda task_id: claim_task(task_id, "lead"),
}

TOOLS = BASE_TOOLS + [
    llm.tool("spawn_teammate", "Start an autonomous teammate.", name=STRING, role=STRING, prompt=STRING),
    llm.tool("list_teammates", "List all teammates and their status."),
    optional(
        llm.tool("send_message", "Send a message to a teammate.", to=STRING, content=STRING, msg_type=MSG_TYPE),
        "msg_type",
    ),
    llm.tool("read_inbox", "Read and empty the lead's inbox."),
    llm.tool("broadcast", "Send a message to all teammates.", content=STRING),
    llm.tool("shutdown_request", "Ask a teammate to shut down.", teammate=STRING),
    llm.tool("shutdown_response", "Check the status of a shutdown request.", request_id=STRING),
    optional(
        llm.tool("plan_approval", "Approve or reject a plan.", request_id=STRING, approve=BOOLEAN, feedback=STRING),
        "feedback",
    ),
    llm.tool("idle", "Enter the idle state. The lead rarely needs this."),
    llm.tool("claim_task", "Claim a task from the board by id.", task_id=INTEGER),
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
            try:
                output = TOOL_HANDLERS[call.name](**call.args)
            except Exception as error:
                output = f"Error: {error}"
            print(f"\033[33m> {call.name}\033[0m {output[:200]}")
            messages.append(llm.tool_result(call, output))


def show_tasks() -> None:
    TASKS_DIR.mkdir(exist_ok=True)
    for path in sorted(TASKS_DIR.glob("task_*.json")):
        task = json.loads(path.read_text())
        marker = {"pending": "[ ]", "in_progress": "[>]", "completed": "[x]"}.get(task["status"], "[?]")
        owner = f" @{task['owner']}" if task.get("owner") else ""
        print(f"  {marker} #{task['id']}: {task['subject']}{owner}")


def main() -> None:
    history = [{"role": "system", "content": SYSTEM}]
    if len(sys.argv) > 1:
        history.append({"role": "user", "content": " ".join(sys.argv[1:])})
        print(agent_loop(history))
        return
    print(f"11 autonomous agents in {WORKDIR}. Type /team, /inbox or /tasks to look around. Type q to quit.")
    commands = {
        "/team": lambda: print(TEAM.list_all()),
        "/inbox": lambda: print(json.dumps(BUS.read_inbox("lead"), indent=2)),
        "/tasks": show_tasks,
    }
    while True:
        try:
            task = input("\033[36m11 >> \033[0m").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if task.lower() in ("q", "quit", "exit"):
            break
        if task in commands:
            commands[task]()
        elif task:
            history.append({"role": "user", "content": task})
            print(agent_loop(history))


if __name__ == "__main__":
    try:
        main()
    except llm.SetupError as error:
        sys.exit(str(error))
