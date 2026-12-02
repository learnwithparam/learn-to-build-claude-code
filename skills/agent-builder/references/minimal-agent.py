"""Minimal agent: three tools and one loop. Copy it and change the tools.

Run it from the repo folder:
    uv run python skills/agent-builder/references/minimal-agent.py
    uv run python skills/agent-builder/references/minimal-agent.py "list the files here"
"""

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import llm  # noqa: E402

WORKDIR = Path.cwd()
SYSTEM = f"""You are a coding agent in {WORKDIR}.
Use the tools to do the task. Act, do not explain.
When you are done, say in one or two lines what you did."""

TOOLS = [
    llm.tool("bash", "Run a shell command.", command={"type": "string"}),
    llm.tool("read_file", "Read a text file.", path={"type": "string"}),
    llm.tool(
        "write_file",
        "Write text to a file. Makes the folders it needs.",
        path={"type": "string"},
        content={"type": "string"},
    ),
]


def bash(command: str) -> str:
    try:
        done = subprocess.run(
            command, shell=True, cwd=WORKDIR, capture_output=True, text=True, timeout=60
        )
    except subprocess.TimeoutExpired:
        return "Error: the command ran for more than 60 seconds."
    return (done.stdout + done.stderr).strip()[:50_000] or "(no output)"


def read_file(path: str) -> str:
    try:
        return (WORKDIR / path).read_text()[:50_000]
    except OSError as error:
        return f"Error: {error}"


def write_file(path: str, content: str) -> str:
    target = WORKDIR / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content)
    return f"Wrote {len(content)} characters to {path}"


TOOL_HANDLERS = {"bash": bash, "read_file": read_file, "write_file": write_file}


def agent(prompt: str, history: list) -> str:
    history.append({"role": "user", "content": prompt})
    while True:
        reply = llm.chat(system=SYSTEM, messages=history, tools=TOOLS)
        history.append(reply.message)
        if not reply.tool_calls:
            return reply.text
        for call in reply.tool_calls:
            print(f"> {call.name}: {str(call.args)[:100]}")
            output = TOOL_HANDLERS[call.name](**call.args)
            print(f"  {output[:100]}")
            history.append(llm.tool_result(call, output))


def main() -> None:
    history: list = []
    if len(sys.argv) > 1:
        print(agent(" ".join(sys.argv[1:]), history))
        return
    print(f"Minimal agent in {WORKDIR}. Type q to quit.")
    while True:
        try:
            task = input(">> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if task.lower() in ("q", "quit", "exit"):
            break
        if task:
            print(agent(task, history))


if __name__ == "__main__":
    try:
        main()
    except llm.SetupError as error:
        sys.exit(str(error))
