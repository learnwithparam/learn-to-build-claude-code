"""Tool templates. Copy the ones you need into your agent.

Each tool has two parts: a definition the model reads, and a Python function that does the work.
`execute_tool` maps a tool call to its function.
"""

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import llm  # noqa: E402

WORKDIR = Path.cwd()

BASH_TOOL = llm.tool(
    "bash",
    "Run a shell command. Use it for ls, find, grep, git, python and the like.",
    command={"type": "string", "description": "The shell command to run"},
)

READ_FILE_TOOL = {
    "type": "function",
    "function": {
        "name": "read_file",
        "description": "Read a text file.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to the file, inside the work folder"},
                "limit": {"type": "integer", "description": "Most lines to read. Leave out to read all."},
            },
            "required": ["path"],
        },
    },
}

WRITE_FILE_TOOL = llm.tool(
    "write_file",
    "Write text to a file. Makes the folders it needs.",
    path={"type": "string", "description": "Path for the file, inside the work folder"},
    content={"type": "string", "description": "The text to write"},
)

EDIT_FILE_TOOL = llm.tool(
    "edit_file",
    "Replace one exact piece of text in a file.",
    path={"type": "string", "description": "Path to the file, inside the work folder"},
    old_text={"type": "string", "description": "The exact text to find"},
    new_text={"type": "string", "description": "The text to put in its place"},
)

TODO_WRITE_TOOL = llm.tool(
    "TodoWrite",
    "Replace the task list. Use it to plan and to track progress.",
    items={
        "type": "array",
        "description": "The full list of tasks",
        "items": {
            "type": "object",
            "properties": {
                "content": {"type": "string", "description": "What to do"},
                "status": {"type": "string", "enum": ["pending", "in_progress", "completed"]},
                "activeForm": {"type": "string", "description": "What is happening now, such as 'Reading files'"},
            },
            "required": ["content", "status", "activeForm"],
        },
    },
)

TOOLS = [BASH_TOOL, READ_FILE_TOOL, WRITE_FILE_TOOL, EDIT_FILE_TOOL]


def safe_path(p: str) -> Path:
    """Stop a path such as ../../etc/passwd from leaving the work folder."""
    path = (WORKDIR / p).resolve()
    if not path.is_relative_to(WORKDIR.resolve()):
        raise ValueError(f"Path leaves the work folder: {p}")
    return path


def run_bash(command: str) -> str:
    """Run a command. Block a few clearly harmful ones, stop after 60 seconds, cut long output."""
    dangerous = ["rm -rf /", "sudo", "shutdown", "reboot", "> /dev/"]
    if any(d in command for d in dangerous):
        return "Error: dangerous command blocked"
    try:
        result = subprocess.run(
            command, shell=True, cwd=WORKDIR, capture_output=True, text=True, timeout=60
        )
    except subprocess.TimeoutExpired:
        return "Error: the command ran for more than 60 seconds"
    output = (result.stdout + result.stderr).strip()
    return output[:50_000] or "(no output)"


def run_read_file(path: str, limit: int | None = None) -> str:
    try:
        lines = safe_path(path).read_text().splitlines()
    except (OSError, ValueError) as error:
        return f"Error: {error}"
    if limit and limit < len(lines):
        lines = lines[:limit] + [f"... ({len(lines) - limit} more lines)"]
    return "\n".join(lines)[:50_000]


def run_write_file(path: str, content: str) -> str:
    try:
        target = safe_path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
    except (OSError, ValueError) as error:
        return f"Error: {error}"
    return f"Wrote {len(content)} characters to {path}"


def run_edit_file(path: str, old_text: str, new_text: str) -> str:
    """Replace the first match only, and say so when the text is not there."""
    try:
        target = safe_path(path)
        content = target.read_text()
        if old_text not in content:
            return f"Error: text not found in {path}"
        target.write_text(content.replace(old_text, new_text, 1))
    except (OSError, ValueError) as error:
        return f"Error: {error}"
    return f"Edited {path}"


def execute_tool(name: str, args: dict) -> str:
    """To add a tool: write its definition, write its function, add a line here."""
    if name == "bash":
        return run_bash(args["command"])
    if name == "read_file":
        return run_read_file(args["path"], args.get("limit"))
    if name == "write_file":
        return run_write_file(args["path"], args["content"])
    if name == "edit_file":
        return run_edit_file(args["path"], args["old_text"], args["new_text"])
    return f"Unknown tool: {name}"
