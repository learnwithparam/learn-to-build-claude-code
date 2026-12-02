# 03 guide: tool design

## There is no secret
Take away the screen polish of a tool like Claude Code. What is left is the loop from 01. The model calls tools until the task is done.

```text
plain chat:  you -> model -> text
agent:       you -> model -> [tool -> result]* -> answer
                               ^____________|
```

The star means "repeat". The model chooses each tool and chooses when to stop.

## Four tools
| Tool | Job | Example |
| --- | --- | --- |
| `bash` | Run a command | `git status`, `python test.py` |
| `read_file` | Read a file | Look at `src/app.py` |
| `write_file` | Make or replace a file | Write `README.md` |
| `edit_file` | Change one exact piece of text | Fix one line |

Why not do it all with `bash`? You can. But each tool here does one job well.
- `read_file` has a `limit`, so the model can read the top of a big file.
- `write_file` makes missing folders for you.
- `edit_file` must find the exact text. If it is not there, the model gets an error, not a broken file.

## How a tool is described
The model never sees your Python. It sees only this.

```python
llm.tool(
    "edit_file",
    "Replace one exact piece of text in a file. Use it for small changes.",
    path={"type": "string", "description": "Path inside the work folder"},
    old_text={"type": "string", "description": "Text to find. It must match exactly."},
    new_text={"type": "string", "description": "Text to put in its place"},
)
```

`llm.tool` makes every input required. `read_file` has an input you may leave out, `limit`, so it uses a plain dict with `"required": ["path"]`.

The name and the short text are the whole manual. Good words here mean better choices by the model.

## Running a tool
Each name points to a Python function.

```python
TOOL_HANDLERS = {
    "bash": run_bash,
    "read_file": run_read,
    "write_file": run_write,
    "edit_file": run_edit,
}
```

`run_tool` calls the right one with `call.args`. If the function fails, the error becomes text. The model reads it and tries again.

## Path safety
Every file tool goes through `safe_path`.

```python
def safe_path(path: str) -> Path:
    full = (WORKDIR / path).resolve()
    if not full.is_relative_to(WORKDIR.resolve()):
        raise ValueError(f"Path leaves the work folder: {path}")
    return full
```

A path such as `../../etc/passwd` resolves to a place outside the folder, so it is refused.

## The problem: the model can run anything
The `bash` tool runs whatever text the model sends. Most of the time that is fine. But a model can get it wrong. It might delete the wrong file, or push to git before you look. It might also run `curl ... | sh` from a page it read.

You do not want to read every command. You want to be asked about the risky ones.

## The fix: a permission gate
There are two lists. The first one blocks a command for good.

```python
BLOCKED = ["rm -rf /", "sudo", "shutdown", "reboot", "> /dev/"]
```

The second one holds patterns for commands that may be fine, but you should see them first.

```python
RISKY = [
    r"\brm\b",
    r"\bmv\b",
    r"\bgit\s+push\b",
    r"\bgit\s+reset\s+--hard\b",
    r"\bchmod\b",
    r"\b(curl|wget)\b.*\|\s*(sudo\s+)?(ba|z)?sh\b",
    r"\b(pip3?|npm)\s+install\b",
]
```

`run_bash` checks both before it runs anything.

```python
def run_bash(command: str) -> str:
    if any(bad in command for bad in BLOCKED):
        return "Error: this command is blocked."
    if is_risky(command) and not ask_permission(command):
        return "Denied by the user."
    ...
```

`ask_permission` shows the command and asks `Run this? [y/N]`. Only `y` or `yes` means yes. A blank line, any other word, or the end of input all mean no.

The key part is what a no does. It does not stop the program. `Denied by the user.` goes back as the tool result. The model reads it and picks a new plan, or asks you what to do. The system prompt tells it not to work around a no.

## Running with no one there
A test run has no one to type `y`. So there is a flag.

```python
if os.getenv("AGENT_AUTO_APPROVE") == "1":
    print(f"\033[31mAuto-approved (AGENT_AUTO_APPROVE=1):\033[0m {command}")
    return True
```

With `AGENT_AUTO_APPROVE=1` the gate says yes and prints that it did. The blocked list still applies. The flag is listed in `env.example`. Use it only in a throwaway folder.

## What a pattern list cannot do
A list of patterns is easy to read, but easy to miss things with. `python -c "import os; os.remove('a')"` deletes a file, and no pattern catches it. So treat the gate as a seat belt, not a wall. A real tool also limits where commands can run.

## What is still missing
| Missing piece | Where it comes in |
| --- | --- |
| A to-do list for long tasks | [04: Structured planning](../04-structured-planning/) |
| Helper agents and skills | [05: Subagents and skills](../05-subagents-and-skills/) |

[Previous guide: bash agent](../02-bash-agent/GUIDE.md) | [Back to README](./README.md) | [Next guide: structured planning](../04-structured-planning/GUIDE.md)
