"""Subagent pattern: a Task tool that runs a child agent with a fresh, empty history.

The child does the noisy work. The parent sees only its final answer, so the parent's history
stays short.

Use it from your main agent:

    TOOLS = BASE_TOOLS + [TASK_TOOL]

    def execute_tool(name, args):
        if name == "Task":
            return run_task(**args, workdir=WORKDIR, base_tools=BASE_TOOLS, execute_tool=execute_tool)
        ...
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import llm  # noqa: E402

AGENT_TYPES = {
    "explore": {
        "description": "Read-only agent for finding files and reading code",
        "tools": ["bash", "read_file"],
        "prompt": "You explore. Search and read, but never change a file. Return a short summary of what you found.",
    },
    "code": {
        "description": "Full agent for building features and fixing bugs",
        "tools": "*",
        "prompt": "You write code. Make the change asked for. Return a short summary of what you changed.",
    },
    "plan": {
        "description": "Read-only agent that designs a plan",
        "tools": ["bash", "read_file"],
        "prompt": "You plan. Read the code and return a numbered plan. Do not change anything.",
    },
}


def get_agent_descriptions() -> str:
    return "\n".join(f"- {name}: {cfg['description']}" for name, cfg in AGENT_TYPES.items())


def get_tools_for_agent(agent_type: str, base_tools: list) -> list:
    """'*' means every base tool. The Task tool is never in base_tools, so a child cannot spawn more."""
    allowed = AGENT_TYPES[agent_type]["tools"]
    if allowed == "*":
        return base_tools
    return [t for t in base_tools if t["function"]["name"] in allowed]


TASK_TOOL = llm.tool(
    "Task",
    "Start a subagent for one focused job. It does not see this conversation. "
    "It returns only its final answer.\n\nAgent types:\n" + get_agent_descriptions(),
    description={"type": "string", "description": "Short name for the job, three to five words"},
    prompt={"type": "string", "description": "Full instructions for the subagent"},
    agent_type={"type": "string", "enum": list(AGENT_TYPES)},
)


def run_task(
    description: str, prompt: str, agent_type: str, workdir, base_tools: list, execute_tool
) -> str:
    if agent_type not in AGENT_TYPES:
        return f"Error: unknown agent type '{agent_type}'"
    system = (
        f"You are a {agent_type} subagent in {workdir}.\n"
        f"{AGENT_TYPES[agent_type]['prompt']}"
    )
    tools = get_tools_for_agent(agent_type, base_tools)
    messages = [{"role": "user", "content": prompt}]

    print(f"  [{agent_type}] {description}")
    start = time.time()
    tool_count = 0
    while True:
        reply = llm.chat(system=system, messages=messages, tools=tools)
        messages.append(reply.message)
        if not reply.tool_calls:
            break
        for call in reply.tool_calls:
            tool_count += 1
            output = execute_tool(call.name, call.args)
            messages.append(llm.tool_result(call, output))

    print(f"  [{agent_type}] {description}: done, {tool_count} tools, {time.time() - start:.1f}s")
    return reply.text or "(the subagent returned no text)"
