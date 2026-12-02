# 02 guide: the bash agent

## Same loop, clearer parts
Module 01 proved the idea. This module keeps the same loop and gives each job its own place.

| Part | Name in `agent.py` | Job |
| --- | --- | --- |
| The tool | `TOOLS` and `bash` | Run one shell command |
| The prompt | `SYSTEM` | Tell the model how to work |
| The loop | `chat` | Call the model and run tools until it stops |
| The entry | `main` | Pick chat mode or subagent mode |

## Limits on each command
Here is the problem. A command such as `sleep 9999` would hang the agent forever. A `cat` of a huge log would fill the model's memory.

So `bash` has two limits.

```python
def bash(command: str) -> str:
    try:
        done = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return f"Error: the command ran for more than {TIMEOUT} seconds."
    return (done.stdout + done.stderr)[:MAX_OUTPUT] or "(no output)"
```

1. `timeout=TIMEOUT` stops a command after 300 seconds. The model gets an error it can read.
2. `[:MAX_OUTPUT]` keeps the first 50,000 characters and drops the rest.

Both turn a crash into plain text. The model reads it and tries something else.

## The loop

```python
def chat(prompt: str, history: list | None = None, show: bool = True) -> str:
    if history is None:
        history = [{"role": "system", "content": SYSTEM}]
    history.append({"role": "user", "content": prompt})
    while True:
        reply = llm.chat(messages=history, tools=TOOLS)
        history.append(reply.message)
        if not reply.tool_calls:
            return reply.text
        for call in reply.tool_calls:
            output = bash(call.args["command"])
            history.append(llm.tool_result(call, output))
```

This is the loop from 01, plus two small things. The default for `history` is `None`, not `[]`. A list default would be shared by every call, so old tasks would leak into new ones. The `show` flag turns the yellow `$` lines on or off.

## Two modes in one file

```python
def main() -> None:
    if len(sys.argv) > 1:
        print(chat(" ".join(sys.argv[1:]), show=False))
        return
    ...
```

With a task on the command line, the agent runs it once, quietly, and prints only the answer. With no task, you get the chat.

## How a subagent works
The tool text tells the model how to start a helper.

```python
SUBAGENT = f"{shlex.quote(sys.executable)} {shlex.quote(str(Path(__file__).resolve()))}"
```

`sys.executable` is the Python that runs the agent now. `Path(__file__).resolve()` is the full path of `agent.py`. So the command works from any folder.

```text
main agent
  +- bash: <python> <path>/agent.py "find the auth files"
       subagent: a new process with an empty chat
         +- bash: find . -name "*auth*"
         +- bash: cat src/auth.py
         +- prints the answer
  <- that answer is the tool result
```

Why this helps:
- No framework. It is one more shell command.
- A new process means a new chat. The parent's long history stays out.
- The parent sees only the short answer, so its own chat stays small.
- A subagent can start its own subagent the same way.

## What is still missing
| Missing piece | Where it comes in |
| --- | --- |
| Tools for files | [03: Tool design](../03-tool-design/) |
| A check before risky commands | [03: Tool design](../03-tool-design/) |
| A to-do list | [04: Structured planning](../04-structured-planning/) |
| Helper types with their own tools | [05: Subagents and skills](../05-subagents-and-skills/) |

[Previous guide: agent loop](../01-agent-loop/GUIDE.md) | [Back to README](./README.md) | [Next guide: tool design](../03-tool-design/GUIDE.md)
