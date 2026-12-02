"""02: Bash agent. The same loop as 01, with clear parts, safe limits and a subagent mode.

Run it:
    uv run python 02-bash-agent/agent.py
    uv run python 02-bash-agent/agent.py "list the Python files and say what each one does"

With a task on the command line it runs as a subagent: it works alone and prints only its answer.
"""

import os
import shlex
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import llm  # noqa: E402

SUBAGENT = f"{shlex.quote(sys.executable)} {shlex.quote(str(Path(__file__).resolve()))}"
TIMEOUT = 300
MAX_OUTPUT = 50_000

TOOLS = [
    llm.tool(
        "bash",
        "Run a shell command. Common patterns:\n"
        "- Read: cat, head, tail, grep, find, ls, wc -l\n"
        "- Write: echo 'text' > file, sed -i 's/old/new/g' file\n"
        f"- Subagent: {SUBAGENT} 'task' (a fresh agent does the task and prints a short answer)",
        command={"type": "string", "description": "The shell command to run"},
    )
]

SYSTEM = f"""You are a coding agent in {os.getcwd()}. Solve the task with bash commands.

Rules:
- Act first, then explain in a line or two.
- Read files with cat, grep, find, ls, head, tail.
- Write files with echo '...' > file, sed -i, or cat << 'EOF' > file.
- For a big side job, start a subagent so your own chat stays short:
  {SUBAGENT} "explore src/ and summarize how it is built"

Use a subagent when the job reads many files, or stands on its own.
The subagent starts with an empty chat and prints only its final answer."""


def bash(command: str) -> str:
    """Run one command. Stop it after TIMEOUT seconds and cut very long output."""
    try:
        done = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return f"Error: the command ran for more than {TIMEOUT} seconds."
    return (done.stdout + done.stderr)[:MAX_OUTPUT] or "(no output)"


def chat(prompt: str, history: list | None = None, show: bool = True) -> str:
    """Add one task to the chat and run the loop until the model stops asking for tools."""
    if history is None:
        history = [{"role": "system", "content": SYSTEM}]
    history.append({"role": "user", "content": prompt})
    while True:
        reply = llm.chat(messages=history, tools=TOOLS)
        history.append(reply.message)
        if not reply.tool_calls:
            return reply.text
        for call in reply.tool_calls:
            if show:
                print(f"\033[33m$ {call.args['command']}\033[0m")
            output = bash(call.args["command"])
            if show:
                print(output[:1000])
            history.append(llm.tool_result(call, output))


def main() -> None:
    if len(sys.argv) > 1:
        print(chat(" ".join(sys.argv[1:]), show=False))
        return
    history = [{"role": "system", "content": SYSTEM}]
    print(f"02 bash agent in {os.getcwd()}. Type q to quit.")
    while True:
        try:
            task = input("\033[36m>> \033[0m").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if task.lower() in ("q", "quit", "exit"):
            break
        if task:
            print(chat(task, history))


if __name__ == "__main__":
    try:
        main()
    except llm.SetupError as error:
        sys.exit(str(error))
