"""Make a new agent project that runs its loop on llm.chat. Works offline.

Usage:
    python init_agent.py my-agent                # level 1: bash, read, write, edit
    python init_agent.py my-agent --level 0      # level 0: bash only
    python init_agent.py my-agent --path ./bots  # put the project in another folder

The new folder gets agent.py, a copy of this repo's llm.py, env.example and .gitignore.
For planning, subagents and skills, build on modules 04 and 05 of this repo.
"""

import argparse
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]

LEVEL_0_TOOLS = '''TOOLS = [llm.tool("bash", "Run a shell command.", command={"type": "string"})]
SYSTEM = f"""You are a coding agent in {WORKDIR}. Use bash for everything:
read with cat, grep, find and ls; write with shell redirects.
Be brief."""


def bash(command: str) -> str:
    try:
        done = subprocess.run(
            command, shell=True, cwd=WORKDIR, capture_output=True, text=True, timeout=60
        )
    except subprocess.TimeoutExpired:
        return "Error: the command ran for more than 60 seconds."
    return (done.stdout + done.stderr).strip()[:50_000] or "(no output)"


TOOL_HANDLERS = {"bash": bash}
'''

LEVEL_1_TOOLS = '''TOOLS = [
    llm.tool("bash", "Run a shell command.", command={"type": "string"}),
    llm.tool("read_file", "Read a text file.", path={"type": "string"}),
    llm.tool("write_file", "Write text to a file.", path={"type": "string"}, content={"type": "string"}),
    llm.tool(
        "edit_file",
        "Replace one exact piece of text in a file.",
        path={"type": "string"},
        old_text={"type": "string"},
        new_text={"type": "string"},
    ),
]
SYSTEM = f"""You are a coding agent in {WORKDIR}.
Use the tools. Look before you guess a file path. Make small changes.
When you are done, say in one or two lines what changed."""


def safe_path(p: str) -> Path:
    path = (WORKDIR / p).resolve()
    if not path.is_relative_to(WORKDIR.resolve()):
        raise ValueError(f"Path leaves the work folder: {p}")
    return path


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
        return safe_path(path).read_text()[:50_000]
    except (OSError, ValueError) as error:
        return f"Error: {error}"


def write_file(path: str, content: str) -> str:
    try:
        target = safe_path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
    except (OSError, ValueError) as error:
        return f"Error: {error}"
    return f"Wrote {len(content)} characters to {path}"


def edit_file(path: str, old_text: str, new_text: str) -> str:
    try:
        target = safe_path(path)
        content = target.read_text()
        if old_text not in content:
            return f"Error: text not found in {path}"
        target.write_text(content.replace(old_text, new_text, 1))
    except (OSError, ValueError) as error:
        return f"Error: {error}"
    return f"Edited {path}"


TOOL_HANDLERS = {"bash": bash, "read_file": read_file, "write_file": write_file, "edit_file": edit_file}
'''

AGENT_TEMPLATE = '''"""AGENT_NAME: a level LEVEL agent. Its loop runs on llm.chat from llm.py in this folder.

Run it:
    python agent.py
    python agent.py "list the files here"
"""

import subprocess
import sys
from pathlib import Path

import llm

WORKDIR = Path.cwd()

TOOL_CODE


def agent_loop(messages: list) -> str:
    while True:
        reply = llm.chat(messages=messages, tools=TOOLS)
        messages.append(reply.message)
        if not reply.tool_calls:
            return reply.text
        for call in reply.tool_calls:
            print(f"> {call.name}: {str(call.args)[:100]}")
            output = TOOL_HANDLERS[call.name](**call.args)
            print(f"  {output[:100]}")
            messages.append(llm.tool_result(call, output))


def main() -> None:
    history = [{"role": "system", "content": SYSTEM}]
    if len(sys.argv) > 1:
        history.append({"role": "user", "content": " ".join(sys.argv[1:])})
        print(agent_loop(history))
        return
    print(f"AGENT_NAME in {WORKDIR}. Type q to quit.")
    while True:
        try:
            task = input(">> ").strip()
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
'''

ENV_TEMPLATE = "# Copy this file to .env and paste your key. Never commit .env.\nANTHROPIC_API_KEY=\n"

TOOLS_BY_LEVEL = {0: LEVEL_0_TOOLS, 1: LEVEL_1_TOOLS}


def render_agent(name: str, level: int) -> str:
    code = AGENT_TEMPLATE.replace("TOOL_CODE", TOOLS_BY_LEVEL[level])
    return code.replace("LEVEL", str(level)).replace("AGENT_NAME", name)


def create_agent(name: str, level: int, output_dir: Path) -> Path:
    agent_dir = output_dir / name
    if (agent_dir / "agent.py").exists():
        sys.exit(f"{agent_dir / 'agent.py'} already exists. Pick another name or folder.")
    agent_dir.mkdir(parents=True, exist_ok=True)
    (agent_dir / "agent.py").write_text(render_agent(name, level))
    shutil.copyfile(REPO / "llm.py", agent_dir / "llm.py")
    (agent_dir / "env.example").write_text(ENV_TEMPLATE)
    (agent_dir / ".gitignore").write_text(".env\n__pycache__/\n")
    for file in ("agent.py", "llm.py", "env.example", ".gitignore"):
        print(f"Created {agent_dir / file}")

    print(f"\nNext steps:\n  cd {agent_dir}")
    print("  cp env.example .env   then paste your key into .env")
    print(f"  uv run --project {REPO} python agent.py")
    return agent_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Make a new agent project.")
    parser.add_argument("name", help="name of the new project folder")
    parser.add_argument(
        "--level", type=int, default=1, choices=sorted(TOOLS_BY_LEVEL),
        help="0: bash only. 1: bash, read, write and edit (default).",
    )
    parser.add_argument("--path", type=Path, default=Path.cwd(), help="where to make the folder")
    args = parser.parse_args()
    create_agent(args.name, args.level, args.path)


if __name__ == "__main__":
    main()
