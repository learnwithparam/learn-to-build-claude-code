# 01 guide: the smallest agent

## The loop
Every coding agent runs on the same loop. Here it is from `agent.py`.

```python
def agent_loop(messages: list) -> str:
    while True:
        reply = llm.chat(messages=messages, tools=TOOLS)
        messages.append(reply.message)
        if not reply.tool_calls:
            return reply.text
        for call in reply.tool_calls:
            output = bash(call.args["command"])
            messages.append(llm.tool_result(call, output))
```

Read it line by line.
1. Send the whole chat and the list of tools to the model.
2. Keep the reply in the chat, so the model can see what it asked for.
3. If the reply asks for no tool, the model is done. Return its text.
4. Otherwise run each tool call and add the result to the chat.
5. Go round again.

Your code never decides what to do next. The model does. Your code only runs tools and carries results.

## Where the model call lives
All model calls go through `llm.py` at the top of the repo. `llm.chat` sends one request and gives back a `Reply`. The parts used here are `text`, `tool_calls` and `message`. Each tool call has an `id`, a `name` and `args`.

`llm.tool` writes the tool description the model reads. The model never sees your Python. It only sees the name, the short text and the inputs.

## Why bash is enough
The shell can already do most jobs.

| You need | Shell command |
| --- | --- |
| Read a file | `cat`, `head`, `grep` |
| Write a file | `echo '...' > file` |
| Search | `find`, `grep` |
| Run code | `python`, `npm`, `make` |
| A helper agent | `python 01-agent-loop/agent.py "task"` |

The last row matters. The agent can start a copy of itself with a new task. That copy has its own fresh chat. It prints a short answer, and the first agent reads it as a tool result. Module 02 shows this on purpose.

## What is missing
| Missing piece | Where it comes in |
| --- | --- |
| More tools than bash | [03: Tool design](../03-tool-design/) |
| A to-do list | [04: Structured planning](../04-structured-planning/) |
| Helper agents and skills | [05: Subagents and skills](../05-subagents-and-skills/) |

You do not need any of these for a working agent. Each one makes it better at long jobs.

[Back to README](./README.md) | [Next guide: bash agent](../02-bash-agent/GUIDE.md)
