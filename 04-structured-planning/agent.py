"""04: Structured planning. The agent writes a to-do list and keeps it up to date.

Run it:
    uv run python 04-structured-planning/agent.py
    uv run python 04-structured-planning/agent.py "plan it, then make done.txt that says READY"
"""

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import llm  # noqa: E402

WORKDIR = Path.cwd()
NAG_AFTER = 10


class TodoManager:
    """The plan, as a list the model rewrites. The rules keep it short and focused."""

    MAX_ITEMS = 20
    STATUSES = ("pending", "in_progress", "completed")

    def __init__(self):
        self.items = []

    def update(self, items: list) -> str:
        if len(items) > self.MAX_ITEMS:
            raise ValueError(f"Keep the list to {self.MAX_ITEMS} items or fewer.")
        checked = []
        for number, item in enumerate(items, 1):
            content = str(item.get("content", "")).strip()
            status = str(item.get("status", "pending")).lower()
            active_form = str(item.get("activeForm", "")).strip()
            if not content or not active_form:
                raise ValueError(f"Item {number} needs content and activeForm.")
            if status not in self.STATUSES:
                raise ValueError(f"Item {number} has an unknown status '{status}'.")
            checked.append({"content": content, "status": status, "activeForm": active_form})
        if sum(item["status"] == "in_progress" for item in checked) > 1:
            raise ValueError("Only one item can be in_progress at a time.")
        self.items = checked
        return self.render()

    def render(self) -> str:
        if not self.items:
            return "No todos."
        lines = []
        for item in self.items:
            if item["status"] == "completed":
                lines.append(f"[x] {item['content']}")
            elif item["status"] == "in_progress":
                lines.append(f"[>] {item['content']} <- {item['activeForm']}")
            else:
                lines.append(f"[ ] {item['content']}")
        done = sum(item["status"] == "completed" for item in self.items)
        lines.append(f"({done}/{len(self.items)} completed)")
        return "\n".join(lines)


TODO = TodoManager()

SYSTEM = f"""You are a coding agent in {WORKDIR}.
Work like this: plan with TodoWrite, act with tools, update the list, report.
Mark an item in_progress before you start it and completed when it is done.
Use tools instead of long answers. At the end, say in short what changed."""

INITIAL_REMINDER = "Reminder: for a task with more than one step, call TodoWrite first to make a plan."
NAG_REMINDER = f"Reminder: you have not updated your to-do list in {NAG_AFTER} rounds. Call TodoWrite."

TODO_ITEM = {
    "type": "object",
    "properties": {
        "content": {"type": "string", "description": "The step, such as 'Read the tests'"},
        "status": {"type": "string", "enum": list(TodoManager.STATUSES)},
        "activeForm": {"type": "string", "description": "The step as it runs, such as 'Reading the tests'"},
    },
    "required": ["content", "status", "activeForm"],
}

TOOLS = [
    llm.tool("bash", "Run a shell command.", command={"type": "string"}),
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a file. Pass limit to read only the first lines.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}, "limit": {"type": "integer"}},
                "required": ["path"],
            },
        },
    },
    llm.tool("write_file", "Write a whole file.", path={"type": "string"}, content={"type": "string"}),
    llm.tool(
        "edit_file",
        "Replace one exact piece of text in a file.",
        path={"type": "string"},
        old_text={"type": "string"},
        new_text={"type": "string"},
    ),
    llm.tool(
        "TodoWrite",
        "Replace the whole to-do list. Use it to plan and to show progress.",
        items={"type": "array", "items": TODO_ITEM},
    ),
]


def safe_path(path: str) -> Path:
    full = (WORKDIR / path).resolve()
    if not full.is_relative_to(WORKDIR):
        raise ValueError(f"{path} is outside the work folder.")
    return full


def run_bash(command: str) -> str:
    if any(word in command for word in ("rm -rf /", "sudo", "shutdown", "reboot")):
        return "Error: that command is blocked."
    try:
        done = subprocess.run(command, shell=True, cwd=WORKDIR, capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        return "Error: the command ran for more than 60 seconds."
    return (done.stdout + done.stderr).strip()[:50_000] or "(no output)"


def run_read(path: str, limit: int | None = None) -> str:
    lines = safe_path(path).read_text().splitlines()
    if limit and limit < len(lines):
        lines = lines[:limit] + [f"... ({len(lines) - limit} more lines)"]
    return "\n".join(lines)[:50_000]


def run_write(path: str, content: str) -> str:
    target = safe_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content)
    return f"Wrote {len(content)} characters to {path}"


def run_edit(path: str, old_text: str, new_text: str) -> str:
    target = safe_path(path)
    text = target.read_text()
    if old_text not in text:
        return f"Error: the text was not found in {path}"
    target.write_text(text.replace(old_text, new_text, 1))
    return f"Edited {path}"


def run_todo(items: list) -> str:
    return TODO.update(items)


TOOL_HANDLERS = {
    "bash": run_bash,
    "read_file": run_read,
    "write_file": run_write,
    "edit_file": run_edit,
    "TodoWrite": run_todo,
}


def agent_loop(messages: list) -> str:
    rounds_without_todo = 0
    while True:
        reply = llm.chat(messages=messages, tools=TOOLS)
        messages.append(reply.message)
        if not reply.tool_calls:
            return reply.text
        for call in reply.tool_calls:
            print(f"\033[33m> {call.name}\033[0m")
            try:
                output = TOOL_HANDLERS[call.name](**call.args)
            except Exception as error:
                output = f"Error: {error}"
            print(output if call.name == "TodoWrite" else output[:300])
            messages.append(llm.tool_result(call, output))
        if any(call.name == "TodoWrite" for call in reply.tool_calls):
            rounds_without_todo = 0
        else:
            rounds_without_todo += 1
        if rounds_without_todo >= NAG_AFTER:
            print("\033[35m(reminding the model to update its to-do list)\033[0m")
            messages.append({"role": "user", "content": NAG_REMINDER})
            rounds_without_todo = 0


def ask(history: list, task: str) -> None:
    if len(history) == 1:
        task = f"{task}\n\n{INITIAL_REMINDER}"
    history.append({"role": "user", "content": task})
    print(agent_loop(history))


def main() -> None:
    history = [{"role": "system", "content": SYSTEM}]
    if len(sys.argv) > 1:
        ask(history, " ".join(sys.argv[1:]))
        return
    print(f"04 structured planning in {WORKDIR}. Type q to quit.")
    while True:
        try:
            task = input("\033[36m>> \033[0m").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if task.lower() in ("q", "quit", "exit"):
            break
        if task:
            ask(history, task)


if __name__ == "__main__":
    try:
        main()
    except llm.SetupError as error:
        sys.exit(str(error))
