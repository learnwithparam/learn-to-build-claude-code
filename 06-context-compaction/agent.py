"""06: Context compaction. Three layers keep the chat small, so the agent can keep working.

Layer 1, micro_compact: before every model call, cut old tool results down to a short note.
Layer 2, auto_compact: when the chat gets too big, save it to disk and swap it for a summary.
Layer 3, the compact tool: the model asks for the same summary when it wants one.

Run it:
    uv run python 06-context-compaction/agent.py
    uv run python 06-context-compaction/agent.py "read every README here and sum them up"
"""

import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import llm  # noqa: E402

WORKDIR = Path.cwd()
SYSTEM = f"You are a coding agent in {WORKDIR}. Use tools to do the task. Be brief."
THRESHOLD = 50_000
KEEP_RECENT = 3
TRANSCRIPT_DIR = WORKDIR / ".transcripts"


def estimate_tokens(messages: list) -> int:
    """A rough count: about four characters per token."""
    return len(str(messages)) // 4


def micro_compact(messages: list) -> list:
    """Layer 1. Keep the last few tool results. Replace older long ones with a short note."""
    names = {
        call["id"]: call["function"]["name"]
        for message in messages
        if message.get("role") == "assistant"
        for call in message.get("tool_calls") or []
    }
    results = [message for message in messages if message.get("role") == "tool"]
    for message in results[:-KEEP_RECENT]:
        if len(message["content"]) > 100:
            message["content"] = f"[Previous: used {names.get(message['tool_call_id'], 'a tool')}]"
    return messages


def auto_compact(messages: list, focus: str = "") -> list:
    """Layers 2 and 3. Save the full chat to disk, then start again from a summary."""
    TRANSCRIPT_DIR.mkdir(exist_ok=True)
    path = TRANSCRIPT_DIR / f"transcript_{time.time_ns()}.jsonl"
    path.write_text("".join(json.dumps(message, default=str) + "\n" for message in messages))
    print(f"[transcript saved: {path}]")
    prompt = (
        "Sum up this coding session so the work can go on. Say what was done, "
        "where things stand now, and the key choices made. Keep the details that matter."
    )
    if focus:
        prompt += f" Pay most attention to: {focus}"
    chat = json.dumps(messages, default=str)[:80_000]
    summary = llm.chat(f"{prompt}\n\n{chat}", system="You write short, exact summaries.").text
    note = f"[Chat compacted. Full transcript: {path}]\n\n{summary}\n\nGo on from here."
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": note}]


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
}


def function(name: str, description: str, properties: dict, required: list[str]) -> dict:
    """A tool with some optional inputs. llm.tool makes every input required."""
    parameters = {"type": "object", "properties": properties, "required": required}
    spec = {"name": name, "description": description, "parameters": parameters}
    return {"type": "function", "function": spec}


TOOLS = [
    llm.tool("bash", "Run a shell command.", command={"type": "string"}),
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
    function(
        "compact",
        "Summarize the chat so far to free up room.",
        {"focus": {"type": "string", "description": "What the summary must keep"}},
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
        micro_compact(messages)
        if estimate_tokens(messages) > THRESHOLD:
            print("[auto_compact triggered]")
            messages[:] = auto_compact(messages)
        reply = llm.chat(messages=messages, tools=TOOLS)
        messages.append(reply.message)
        if not reply.tool_calls:
            return reply.text
        focus = None
        for call in reply.tool_calls:
            if call.name == "compact":
                focus = call.args.get("focus", "")
                output = "Compacting the chat."
            else:
                output = run_tool(call.name, call.args)
            print(f"\033[33m> {call.name}:\033[0m {output[:200]}")
            messages.append(llm.tool_result(call, output))
        if focus is not None:
            print("[manual compact]")
            messages[:] = auto_compact(messages, focus)


def main() -> None:
    history = [{"role": "system", "content": SYSTEM}]
    if len(sys.argv) > 1:
        history.append({"role": "user", "content": " ".join(sys.argv[1:])})
        print(agent_loop(history))
        return
    print(f"06 context compaction in {WORKDIR}. Type q to quit.")
    while True:
        try:
            task = input("\033[36m06 >> \033[0m").strip()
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
