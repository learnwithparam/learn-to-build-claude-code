"""07: The task system. Tasks live as JSON files in .tasks/, so they outlast any compaction.

Each task can wait on other tasks. Finishing a task frees the tasks that waited on it.

Run it:
    uv run python 07-task-system/agent.py
    uv run python 07-task-system/agent.py "plan three tasks for a small web page"
"""

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import llm  # noqa: E402

WORKDIR = Path.cwd()
TASKS_DIR = WORKDIR / ".tasks"
SYSTEM = f"You are a coding agent in {WORKDIR}. Use the task tools to plan and track work."
STATUSES = ("pending", "in_progress", "completed")


class TaskManager:
    """Tasks as JSON files. blockedBy and blocks link them into a graph."""

    def __init__(self, tasks_dir: Path):
        self.dir = tasks_dir
        ids = [int(path.stem.split("_")[1]) for path in self.dir.glob("task_*.json")]
        self._next_id = max(ids, default=0) + 1

    def _load(self, task_id: int) -> dict:
        path = self.dir / f"task_{task_id}.json"
        if not path.exists():
            raise ValueError(f"Task {task_id} not found")
        return json.loads(path.read_text())

    def _save(self, task: dict) -> None:
        self.dir.mkdir(exist_ok=True)
        (self.dir / f"task_{task['id']}.json").write_text(json.dumps(task, indent=2))

    def _all(self) -> list[dict]:
        tasks = [json.loads(path.read_text()) for path in self.dir.glob("task_*.json")]
        return sorted(tasks, key=lambda task: task["id"])

    def create(self, subject: str, description: str = "") -> str:
        task = {
            "id": self._next_id,
            "subject": subject,
            "description": description,
            "status": "pending",
            "blockedBy": [],
            "blocks": [],
            "owner": "",
        }
        self._save(task)
        self._next_id += 1
        return json.dumps(task, indent=2)

    def get(self, task_id: int) -> str:
        return json.dumps(self._load(task_id), indent=2)

    def update(
        self,
        task_id: int,
        status: str | None = None,
        add_blocked_by: list[int] | None = None,
        add_blocks: list[int] | None = None,
    ) -> str:
        self._load(task_id)
        for blocker in add_blocked_by or []:
            self._link(blocker, task_id)
        for blocked in add_blocks or []:
            self._link(task_id, blocked)
        if status:
            if status not in STATUSES:
                raise ValueError(f"Status must be one of {', '.join(STATUSES)}")
            task = self._load(task_id)
            task["status"] = status
            self._save(task)
            if status == "completed":
                self._clear_dependency(task_id)
        return self.get(task_id)

    def _link(self, blocker_id: int, blocked_id: int) -> None:
        """Both ends of the edge are written, so the graph reads the same from either side."""
        if blocker_id == blocked_id:
            raise ValueError("A task cannot block itself")
        blocker, blocked = self._load(blocker_id), self._load(blocked_id)
        if blocked_id not in blocker["blocks"]:
            blocker["blocks"].append(blocked_id)
        if blocker["status"] != "completed" and blocker_id not in blocked["blockedBy"]:
            blocked["blockedBy"].append(blocker_id)
        self._save(blocker)
        self._save(blocked)

    def _clear_dependency(self, completed_id: int) -> None:
        """A finished task no longer blocks anyone."""
        for task in self._all():
            if completed_id in task["blockedBy"]:
                task["blockedBy"].remove(completed_id)
                self._save(task)

    def list_all(self) -> str:
        tasks = self._all()
        if not tasks:
            return "No tasks."
        marks = {"pending": "[ ]", "in_progress": "[>]", "completed": "[x]"}
        lines = []
        for task in tasks:
            waits = f" (blocked by: {task['blockedBy']})" if task["blockedBy"] else ""
            lines.append(f"{marks[task['status']]} #{task['id']}: {task['subject']}{waits}")
        return "\n".join(lines)


TASKS = TaskManager(TASKS_DIR)


def safe_path(path: str) -> Path:
    full = (WORKDIR / path).resolve()
    if not full.is_relative_to(WORKDIR):
        raise ValueError(f"Path escapes the work folder: {path}")
    return full


def run_bash(command: str) -> str:
    if any(bad in command for bad in ["rm -rf /", "sudo", "shutdown", "reboot", "> /dev/sd"]):
        return "Error: dangerous command blocked."
    try:
        done = subprocess.run(
            command, shell=True, cwd=WORKDIR, capture_output=True, text=True, timeout=120
        )
    except subprocess.TimeoutExpired:
        return "Error: the command ran for more than 120 seconds."
    return (done.stdout + done.stderr).strip()[:50_000] or "(no output)"


def run_read(path: str, limit: int | None = None) -> str:
    lines = safe_path(path).read_text().splitlines()
    if limit and limit < len(lines):
        lines = lines[:limit] + [f"... ({len(lines) - limit} more lines)"]
    return "\n".join(lines)[:50_000]


def run_write(path: str, content: str) -> str:
    file = safe_path(path)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(content)
    return f"Wrote {len(content)} characters to {path}"


def run_edit(path: str, old_text: str, new_text: str) -> str:
    file = safe_path(path)
    text = file.read_text()
    if old_text not in text:
        return f"Error: text not found in {path}"
    file.write_text(text.replace(old_text, new_text, 1))
    return f"Edited {path}"


TOOL_HANDLERS = {
    "bash": run_bash,
    "read_file": run_read,
    "write_file": run_write,
    "edit_file": run_edit,
    "task_create": TASKS.create,
    "task_update": TASKS.update,
    "task_list": TASKS.list_all,
    "task_get": TASKS.get,
}


def function(name: str, description: str, properties: dict, required: list[str]) -> dict:
    """A tool with some optional inputs. llm.tool makes every input required."""
    parameters = {"type": "object", "properties": properties, "required": required}
    spec = {"name": name, "description": description, "parameters": parameters}
    return {"type": "function", "function": spec}


ID_LIST = {"type": "array", "items": {"type": "integer"}}

TOOLS = [
    llm.tool("bash", "Run a shell command.", command={"type": "string"}),
    function(
        "read_file",
        "Read a file. Give limit to read only the first lines.",
        {"path": {"type": "string"}, "limit": {"type": "integer"}},
        ["path"],
    ),
    llm.tool(
        "write_file", "Write text to a file.", path={"type": "string"}, content={"type": "string"}
    ),
    llm.tool(
        "edit_file",
        "Replace exact text in a file.",
        path={"type": "string"},
        old_text={"type": "string"},
        new_text={"type": "string"},
    ),
    function(
        "task_create",
        "Create a new task.",
        {"subject": {"type": "string"}, "description": {"type": "string"}},
        ["subject"],
    ),
    function(
        "task_update",
        "Change a task's status, or say which tasks it waits on or holds up.",
        {
            "task_id": {"type": "integer"},
            "status": {"type": "string", "enum": list(STATUSES)},
            "add_blocked_by": ID_LIST | {"description": "Tasks that must finish first"},
            "add_blocks": ID_LIST | {"description": "Tasks that wait on this one"},
        },
        ["task_id"],
    ),
    llm.tool("task_list", "List every task with its status."),
    llm.tool("task_get", "Show one task in full.", task_id={"type": "integer"}),
]


def run_tool(name: str, args: dict) -> str:
    if name not in TOOL_HANDLERS:
        return f"Unknown tool: {name}"
    try:
        return TOOL_HANDLERS[name](**args)
    except Exception as error:
        return f"Error: {error}"


def agent_loop(messages: list) -> str:
    while True:
        reply = llm.chat(messages=messages, tools=TOOLS)
        messages.append(reply.message)
        if not reply.tool_calls:
            return reply.text
        for call in reply.tool_calls:
            output = run_tool(call.name, call.args)
            print(f"\033[33m> {call.name}:\033[0m {output[:200]}")
            messages.append(llm.tool_result(call, output))


def main() -> None:
    history = [{"role": "system", "content": SYSTEM}]
    if len(sys.argv) > 1:
        history.append({"role": "user", "content": " ".join(sys.argv[1:])})
        print(agent_loop(history))
        return
    print(f"07 task system in {WORKDIR}. Type q to quit.")
    while True:
        try:
            task = input("\033[36m07 >> \033[0m").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if task.lower() in ("q", "quit", "exit"):
            break
        if task:
            history.append({"role": "user", "content": task})
            print(agent_loop(history))


if __name__ == "__main__":
    try:
        main()
    except llm.SetupError as error:
        sys.exit(str(error))
