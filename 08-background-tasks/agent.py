"""08: Background tasks. Slow commands run in threads, and the agent keeps working.

When a command finishes, its thread puts a note in a queue. Before each model call,
the loop drains the queue and hands the notes to the model.

Run it:
    uv run python 08-background-tasks/agent.py
    uv run python 08-background-tasks/agent.py "run 'sleep 2 && echo hi' in the background"
"""

import subprocess
import sys
import threading
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import llm  # noqa: E402

WORKDIR = Path.cwd()
SYSTEM = f"You are a coding agent in {WORKDIR}. Use background_run for slow commands. Be brief."


class BackgroundManager:
    """Runs commands in threads. Finished ones wait in a queue until the loop drains it."""

    def __init__(self):
        self.tasks = {}
        self._notification_queue = []
        self._lock = threading.Lock()

    def run(self, command: str) -> str:
        task_id = uuid.uuid4().hex[:8]
        self.tasks[task_id] = {"status": "running", "result": None, "command": command}
        threading.Thread(target=self._execute, args=(task_id, command), daemon=True).start()
        return f"Background task {task_id} started: {command[:80]}"

    def _execute(self, task_id: str, command: str) -> None:
        try:
            done = subprocess.run(
                command, shell=True, cwd=WORKDIR, capture_output=True, text=True, timeout=300
            )
            output, status = (done.stdout + done.stderr).strip()[:50_000], "completed"
        except subprocess.TimeoutExpired:
            output, status = "Error: the command ran for more than 300 seconds.", "timeout"
        except Exception as error:
            output, status = f"Error: {error}", "error"
        output = output or "(no output)"
        with self._lock:
            self.tasks[task_id] |= {"status": status, "result": output}
            self._notification_queue.append(
                {"task_id": task_id, "status": status, "result": output[:500]}
            )

    def check(self, task_id: str | None = None) -> str:
        """One task in full, or a line for each task."""
        if task_id:
            task = self.tasks.get(task_id)
            if not task:
                return f"Error: unknown task {task_id}"
            return f"[{task['status']}] {task['command'][:60]}\n{task['result'] or '(running)'}"
        lines = [f"{tid}: [{t['status']}] {t['command'][:60]}" for tid, t in self.tasks.items()]
        return "\n".join(lines) or "No background tasks."

    def drain_notifications(self) -> list:
        """Take every note out of the queue and give them back."""
        with self._lock:
            notes = list(self._notification_queue)
            self._notification_queue.clear()
        return notes


BG = BackgroundManager()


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
    "background_run": BG.run,
    "check_background": BG.check,
}


def function(name: str, description: str, properties: dict, required: list[str]) -> dict:
    """A tool with some optional inputs. llm.tool makes every input required."""
    parameters = {"type": "object", "properties": properties, "required": required}
    spec = {"name": name, "description": description, "parameters": parameters}
    return {"type": "function", "function": spec}


TOOLS = [
    llm.tool("bash", "Run a shell command and wait for it.", command={"type": "string"}),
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
    llm.tool(
        "background_run",
        "Start a shell command in the background. Returns a task id at once.",
        command={"type": "string"},
    ),
    function(
        "check_background",
        "Check one background task. Leave out task_id to list them all.",
        {"task_id": {"type": "string"}},
        [],
    ),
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
        notes = BG.drain_notifications()
        if notes:
            lines = "\n".join(f"[bg:{n['task_id']}] {n['status']}: {n['result']}" for n in notes)
            messages.append(
                {"role": "user", "content": f"<background-results>\n{lines}\n</background-results>"}
            )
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
    print(f"08 background tasks in {WORKDIR}. Type q to quit.")
    while True:
        try:
            task = input("\033[36m08 >> \033[0m").strip()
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
