"""12: Worktree isolation. Each task gets its own git worktree, so edits never collide.

The task board says what to do. The worktrees are where it gets done.
An event log records every step.

Run it inside a git repo with at least one commit:
    uv run python 12-worktree-isolation/agent.py
    uv run python 12-worktree-isolation/agent.py "make a task and a worktree for it"
"""

import json
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import llm  # noqa: E402

WORKDIR = Path.cwd()


def detect_repo_root(cwd: Path) -> Path | None:
    """The top folder of the git repo around cwd, or None outside a repo."""
    try:
        done = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"], cwd=cwd, capture_output=True, text=True, timeout=10
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return Path(done.stdout.strip()) if done.returncode == 0 else None


REPO_ROOT = detect_repo_root(WORKDIR) or WORKDIR

SYSTEM = (
    f"You are a coding agent in {WORKDIR}. For each piece of work, make a task, "
    "make a worktree for it and run commands in that worktree. "
    "When done, keep or remove the worktree. Be brief."
)


class EventBus:
    """An append-only log of what happened to tasks and worktrees."""

    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.touch()

    def emit(self, event: str, task: dict | None = None, worktree: dict | None = None, error: str = "") -> None:
        payload = {"event": event, "ts": time.time(), "task": task or {}, "worktree": worktree or {}}
        if error:
            payload["error"] = error
        with self.path.open("a") as log:
            log.write(json.dumps(payload) + "\n")

    def list_recent(self, limit: int = 20) -> str:
        count = max(1, min(int(limit), 200))
        lines = self.path.read_text().splitlines()[-count:]
        return json.dumps([json.loads(line) for line in lines], indent=2)


class TaskManager:
    """The task board. One JSON file per task, with an optional worktree name."""

    def __init__(self, tasks_dir: Path):
        self.dir = tasks_dir
        self.dir.mkdir(parents=True, exist_ok=True)
        ids = [int(p.stem.split("_")[1]) for p in self.dir.glob("task_*.json")]
        self._next_id = max(ids, default=0) + 1

    def _path(self, task_id: int) -> Path:
        return self.dir / f"task_{task_id}.json"

    def _load(self, task_id: int) -> dict:
        path = self._path(task_id)
        if not path.exists():
            raise ValueError(f"Task {task_id} not found")
        return json.loads(path.read_text())

    def _save(self, task: dict) -> str:
        task["updated_at"] = time.time()
        text = json.dumps(task, indent=2)
        self._path(task["id"]).write_text(text)
        return text

    def create(self, subject: str, description: str = "") -> str:
        task = {
            "id": self._next_id, "subject": subject, "description": description,
            "status": "pending", "owner": "", "worktree": "", "blockedBy": [], "created_at": time.time(),
        }
        self._next_id += 1
        return self._save(task)

    def get(self, task_id: int) -> str:
        return json.dumps(self._load(task_id), indent=2)

    def exists(self, task_id: int) -> bool:
        return self._path(task_id).exists()

    def update(self, task_id: int, status: str = None, owner: str = None) -> str:
        task = self._load(task_id)
        if status:
            if status not in ("pending", "in_progress", "completed"):
                raise ValueError(f"Invalid status: {status}")
            task["status"] = status
        if owner is not None:
            task["owner"] = owner
        return self._save(task)

    def bind_worktree(self, task_id: int, worktree: str, owner: str = "") -> str:
        task = self._load(task_id)
        task["worktree"] = worktree
        if owner:
            task["owner"] = owner
        if task["status"] == "pending":
            task["status"] = "in_progress"
        return self._save(task)

    def unbind_worktree(self, task_id: int) -> str:
        task = self._load(task_id)
        task["worktree"] = ""
        return self._save(task)

    def list_all(self) -> str:
        tasks = [json.loads(p.read_text()) for p in sorted(self.dir.glob("task_*.json"))]
        if not tasks:
            return "No tasks."
        lines = []
        for task in tasks:
            marker = {"pending": "[ ]", "in_progress": "[>]", "completed": "[x]"}.get(task["status"], "[?]")
            owner = f" owner={task['owner']}" if task.get("owner") else ""
            worktree = f" wt={task['worktree']}" if task.get("worktree") else ""
            lines.append(f"{marker} #{task['id']}: {task['subject']}{owner}{worktree}")
        return "\n".join(lines)


class WorktreeManager:
    """Make, use and remove git worktrees. `.worktrees/index.json` remembers each one."""

    def __init__(self, repo_root: Path, tasks: TaskManager, events: EventBus):
        self.repo_root = repo_root
        self.tasks = tasks
        self.events = events
        self.dir = repo_root / ".worktrees"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.dir / "index.json"
        if not self.index_path.exists():
            self._save_index({"worktrees": []})

    def git_problem(self) -> str:
        """Why worktrees cannot work here, or an empty string when they can."""
        fix = "git init && git commit --allow-empty -m start"
        try:
            self._run_git(["rev-parse", "--is-inside-work-tree"])
        except (OSError, RuntimeError):
            return f"Module 12 needs a git repo. Run it inside one, or make one here: {fix}"
        try:
            self._run_git(["rev-parse", "--verify", "HEAD"])
        except RuntimeError:
            return "This git repo has no commit yet. Make one first: git commit --allow-empty -m start"
        return ""

    def _run_git(self, args: list[str]) -> str:
        done = subprocess.run(["git", *args], cwd=self.repo_root, capture_output=True, text=True, timeout=120)
        output = (done.stdout + done.stderr).strip()
        if done.returncode != 0:
            raise RuntimeError(output or f"git {' '.join(args)} failed")
        return output or "(no output)"

    def _load_index(self) -> dict:
        return json.loads(self.index_path.read_text())

    def _save_index(self, data: dict) -> None:
        self.index_path.write_text(json.dumps(data, indent=2))

    def _find(self, name: str) -> dict | None:
        return next((wt for wt in self._load_index()["worktrees"] if wt["name"] == name), None)

    def _set_status(self, name: str, status: str) -> dict | None:
        index = self._load_index()
        found = None
        for item in index["worktrees"]:
            if item["name"] == name:
                item["status"] = status
                item[f"{status}_at"] = time.time()
                found = item
        self._save_index(index)
        return found

    def _validate_name(self, name: str) -> None:
        """Only safe names, so a name can never point outside `.worktrees/`."""
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,40}", name or "") or name in (".", ".."):
            raise ValueError("Invalid worktree name. Use 1 to 40 letters, numbers, dots, dashes or underscores.")

    def create(self, name: str, task_id: int = None, base_ref: str = "HEAD") -> str:
        self._validate_name(name)
        if self._find(name):
            raise ValueError(f"Worktree '{name}' is already in the index")
        if task_id is not None and not self.tasks.exists(task_id):
            raise ValueError(f"Task {task_id} not found")
        task = {"id": task_id} if task_id is not None else {}
        path = self.dir / name
        branch = f"wt/{name}"
        self.events.emit("worktree.create.before", task, {"name": name, "base_ref": base_ref})
        try:
            self._run_git(["worktree", "add", "-b", branch, str(path), base_ref])
        except Exception as error:
            self.events.emit("worktree.create.failed", task, {"name": name, "base_ref": base_ref}, str(error))
            raise
        entry = {
            "name": name, "path": str(path), "branch": branch, "task_id": task_id,
            "status": "active", "created_at": time.time(),
        }
        index = self._load_index()
        index["worktrees"].append(entry)
        self._save_index(index)
        if task_id is not None:
            self.tasks.bind_worktree(task_id, name)
        self.events.emit("worktree.create.after", task, {"name": name, "path": str(path), "branch": branch})
        return json.dumps(entry, indent=2)

    def list_all(self) -> str:
        worktrees = self._load_index()["worktrees"]
        if not worktrees:
            return "No worktrees in the index."
        lines = []
        for wt in worktrees:
            task = f" task={wt['task_id']}" if wt.get("task_id") is not None else ""
            lines.append(f"[{wt['status']}] {wt['name']} -> {wt['path']} ({wt['branch']}){task}")
        return "\n".join(lines)

    def _path_of(self, name: str) -> Path:
        wt = self._find(name)
        if not wt:
            raise ValueError(f"Unknown worktree '{name}'")
        path = Path(wt["path"])
        if not path.exists():
            raise ValueError(f"Worktree folder is missing: {path}")
        return path

    def status(self, name: str) -> str:
        done = subprocess.run(
            ["git", "status", "--short", "--branch"], cwd=self._path_of(name), capture_output=True, text=True, timeout=60
        )
        return (done.stdout + done.stderr).strip() or "Clean worktree"

    def run(self, name: str, command: str) -> str:
        if any(bad in command for bad in ["rm -rf /", "sudo", "shutdown", "reboot", "> /dev/"]):
            return "Error: dangerous command blocked"
        path = self._path_of(name)
        try:
            done = subprocess.run(command, shell=True, cwd=path, capture_output=True, text=True, timeout=300)
        except subprocess.TimeoutExpired:
            return "Error: the command ran for more than 300 seconds."
        return (done.stdout + done.stderr).strip()[:50_000] or "(no output)"

    def remove(self, name: str, force: bool = False, complete_task: bool = False) -> str:
        wt = self._find(name)
        if not wt:
            return f"Error: unknown worktree '{name}'"
        task_id = wt.get("task_id")
        task = {"id": task_id} if task_id is not None else {}
        self.events.emit("worktree.remove.before", task, {"name": name, "path": wt["path"]})
        try:
            self._run_git(["worktree", "remove", *(["--force"] if force else []), wt["path"]])
        except Exception as error:
            self.events.emit("worktree.remove.failed", task, {"name": name, "path": wt["path"]}, str(error))
            raise
        if task_id is not None:
            self.tasks.unbind_worktree(task_id)
            if complete_task:
                self.tasks.update(task_id, status="completed")
                self.events.emit("task.completed", task, {"name": name})
        self._set_status(name, "removed")
        self.events.emit("worktree.remove.after", task, {"name": name, "path": wt["path"], "status": "removed"})
        return f"Removed worktree '{name}'. Its branch {wt['branch']} is still there."

    def keep(self, name: str) -> str:
        wt = self._find(name)
        if not wt:
            return f"Error: unknown worktree '{name}'"
        kept = self._set_status(name, "kept")
        task = {"id": wt["task_id"]} if wt.get("task_id") is not None else {}
        self.events.emit("worktree.keep", task, {"name": name, "path": wt["path"], "status": "kept"})
        return json.dumps(kept, indent=2)


TASKS = TaskManager(REPO_ROOT / ".tasks")
EVENTS = EventBus(REPO_ROOT / ".worktrees" / "events.jsonl")
WORKTREES = WorktreeManager(REPO_ROOT, TASKS, EVENTS)


def safe_path(p: str) -> Path:
    path = (WORKDIR / p).resolve()
    if not path.is_relative_to(WORKDIR):
        raise ValueError(f"Path escapes workspace: {p}")
    return path


def run_bash(command: str) -> str:
    if any(bad in command for bad in ["rm -rf /", "sudo", "shutdown", "reboot", "> /dev/"]):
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


TOOL_HANDLERS = {
    "bash": run_bash,
    "read_file": run_read,
    "write_file": run_write,
    "edit_file": run_edit,
    "task_create": TASKS.create,
    "task_list": TASKS.list_all,
    "task_get": TASKS.get,
    "task_update": TASKS.update,
    "task_bind_worktree": TASKS.bind_worktree,
    "worktree_create": WORKTREES.create,
    "worktree_list": WORKTREES.list_all,
    "worktree_status": WORKTREES.status,
    "worktree_run": WORKTREES.run,
    "worktree_keep": WORKTREES.keep,
    "worktree_remove": WORKTREES.remove,
    "worktree_events": EVENTS.list_recent,
}


def optional(spec: dict, *names: str) -> dict:
    """Let the model leave out some parameters of a tool."""
    parameters = spec["function"]["parameters"]
    parameters["required"] = [p for p in parameters["required"] if p not in names]
    return spec


STRING = {"type": "string"}
INTEGER = {"type": "integer"}
BOOLEAN = {"type": "boolean"}
STATUS = {"type": "string", "enum": ["pending", "in_progress", "completed"]}

TOOLS = [
    llm.tool("bash", "Run a shell command in the main folder.", command=STRING),
    optional(llm.tool("read_file", "Read a file.", path=STRING, limit=INTEGER), "limit"),
    llm.tool("write_file", "Write text to a file.", path=STRING, content=STRING),
    llm.tool("edit_file", "Replace exact text in a file.", path=STRING, old_text=STRING, new_text=STRING),
    optional(llm.tool("task_create", "Add a task to the board.", subject=STRING, description=STRING), "description"),
    llm.tool("task_list", "List tasks with status, owner and worktree."),
    llm.tool("task_get", "Show one task.", task_id=INTEGER),
    optional(
        llm.tool("task_update", "Change the status or owner of a task.", task_id=INTEGER, status=STATUS, owner=STRING),
        "status", "owner",
    ),
    optional(
        llm.tool("task_bind_worktree", "Link a task to a worktree name.", task_id=INTEGER, worktree=STRING, owner=STRING),
        "owner",
    ),
    optional(
        llm.tool(
            "worktree_create", "Make a git worktree on a new branch. Give task_id to link a task.",
            name=STRING, task_id=INTEGER, base_ref=STRING,
        ),
        "task_id", "base_ref",
    ),
    llm.tool("worktree_list", "List the worktrees in .worktrees/index.json."),
    llm.tool("worktree_status", "Show git status inside one worktree.", name=STRING),
    llm.tool("worktree_run", "Run a shell command inside one worktree.", name=STRING, command=STRING),
    optional(
        llm.tool(
            "worktree_remove", "Remove a worktree. complete_task marks its task completed.",
            name=STRING, force=BOOLEAN, complete_task=BOOLEAN,
        ),
        "force", "complete_task",
    ),
    llm.tool("worktree_keep", "Mark a worktree as kept, without removing it.", name=STRING),
    optional(llm.tool("worktree_events", "List recent task and worktree events.", limit=INTEGER), "limit"),
]


def agent_loop(messages: list) -> str:
    while True:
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


def main() -> None:
    problem = WORKTREES.git_problem()
    if problem:
        sys.exit(problem)
    history = [{"role": "system", "content": SYSTEM}]
    if len(sys.argv) > 1:
        history.append({"role": "user", "content": " ".join(sys.argv[1:])})
        print(agent_loop(history))
        return
    print(f"12 worktree isolation in {REPO_ROOT}. Type q to quit.")
    while True:
        try:
            task = input("\033[36m12 >> \033[0m").strip()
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
