"""03: Tool design. Four tools, safe paths, and a gate that asks before a risky command.

Run it:
    uv run python 03-tool-design/agent.py
    uv run python 03-tool-design/agent.py "make notes.txt that lists three fruits"

Set AGENT_AUTO_APPROVE=1 to say yes to every risky command without a question.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import llm  # noqa: E402

WORKDIR = Path.cwd()

TOOLS = [
    llm.tool(
        "bash",
        "Run a shell command. Use it for ls, find, grep, git, python and tests.",
        command={"type": "string", "description": "The shell command to run"},
    ),
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a text file. Pass limit to read only the first lines.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path inside the work folder"},
                    "limit": {"type": "integer", "description": "Most lines to read. Leave out for all."},
                },
                "required": ["path"],
            },
        },
    },
    llm.tool(
        "write_file",
        "Write a whole file. Makes missing folders. Replaces the file if it exists.",
        path={"type": "string", "description": "Path inside the work folder"},
        content={"type": "string", "description": "The full text of the file"},
    ),
    llm.tool(
        "edit_file",
        "Replace one exact piece of text in a file. Use it for small changes.",
        path={"type": "string", "description": "Path inside the work folder"},
        old_text={"type": "string", "description": "Text to find. It must match exactly."},
        new_text={"type": "string", "description": "Text to put in its place"},
    ),
]

SYSTEM = f"""You are a coding agent in {WORKDIR}.

Loop: think briefly, use tools, report back.

Rules:
- Act with tools. Do not only explain.
- Never guess a file path. Look with ls or find first.
- Make the smallest change that does the job.
- When you finish, say what changed.
- If the user denies a command, do not try to get around it. Ask or stop."""

BLOCKED = ["rm -rf /", "sudo", "shutdown", "reboot", "> /dev/"]

RISKY = [
    r"\brm\b",
    r"\bmv\b",
    r"\bgit\s+push\b",
    r"\bgit\s+reset\s+--hard\b",
    r"\bchmod\b",
    r"\b(curl|wget)\b.*\|\s*(sudo\s+)?(ba|z)?sh\b",
    r"\b(pip3?|npm)\s+install\b",
]


def is_risky(command: str) -> bool:
    return any(re.search(pattern, command) for pattern in RISKY)


def ask_permission(command: str) -> bool:
    """Ask the user before a risky command. Anything but y or yes is a no."""
    if os.getenv("AGENT_AUTO_APPROVE") == "1":
        print(f"\033[31mAuto-approved (AGENT_AUTO_APPROVE=1):\033[0m {command}")
        return True
    print(f"\033[31mThe agent wants to run:\033[0m {command}")
    try:
        answer = input("Run this? [y/N] ")
    except EOFError:
        return False
    return answer.strip().lower() in ("y", "yes")


def safe_path(path: str) -> Path:
    """Turn a path into a full path, and refuse one that leaves the work folder."""
    full = (WORKDIR / path).resolve()
    if not full.is_relative_to(WORKDIR.resolve()):
        raise ValueError(f"Path leaves the work folder: {path}")
    return full


def run_bash(command: str) -> str:
    if any(bad in command for bad in BLOCKED):
        return "Error: this command is blocked."
    if is_risky(command) and not ask_permission(command):
        return "Denied by the user."
    try:
        done = subprocess.run(
            command, shell=True, cwd=WORKDIR, capture_output=True, text=True, timeout=60
        )
    except subprocess.TimeoutExpired:
        return "Error: the command ran for more than 60 seconds."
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
}


def run_tool(name: str, args: dict) -> str:
    """Run one tool. A mistake becomes text the model can read and fix."""
    if name not in TOOL_HANDLERS:
        return f"Error: unknown tool {name}"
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
            print(f"\033[33m> {call.name}\033[0m {call.args}")
            output = run_tool(call.name, call.args)
            print(f"  {output[:200]}")
            messages.append(llm.tool_result(call, output))


def main() -> None:
    history = [{"role": "system", "content": SYSTEM}]
    if len(sys.argv) > 1:
        history.append({"role": "user", "content": " ".join(sys.argv[1:])})
        print(agent_loop(history))
        return
    print(f"03 tool design in {WORKDIR}. Type q to quit.")
    while True:
        try:
            task = input("\033[36m>> \033[0m").strip()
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
