"""01: The agent loop. One tool, one loop, and a model that decides what to run.

Run it:
    uv run python 01-agent-loop/agent.py
    uv run python 01-agent-loop/agent.py "list the files here"
"""

import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import llm  # noqa: E402

TOOLS = [llm.tool("bash", "Run a shell command.", command={"type": "string"})]
SYSTEM = f"You are a coding agent in {os.getcwd()}. Use bash to do the task. Be brief."


def bash(command: str) -> str:
    try:
        done = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        return "Error: the command ran for more than 120 seconds."
    return (done.stdout + done.stderr)[:50_000] or "(no output)"


def agent_loop(messages: list) -> str:
    while True:
        reply = llm.chat(messages=messages, tools=TOOLS)
        messages.append(reply.message)
        if not reply.tool_calls:
            return reply.text
        for call in reply.tool_calls:
            print(f"\033[33m$ {call.args['command']}\033[0m")
            output = bash(call.args["command"])
            print(output[:500])
            messages.append(llm.tool_result(call, output))


def main() -> None:
    history = [{"role": "system", "content": SYSTEM}]
    if len(sys.argv) > 1:
        history.append({"role": "user", "content": " ".join(sys.argv[1:])})
        print(agent_loop(history))
        return
    print(f"01 agent loop in {os.getcwd()}. Type q to quit.")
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
