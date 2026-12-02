# 06 guide: forget on purpose

## The problem
Each turn of the loop adds to the chat. The model's reply goes in. Each tool result goes in. A model can only read so much at once. That limit is called the context window.

```text
turn 1     task + reply + one result        small
turn 50    fifty file reads later           big
turn 200   more than the model can read     the call fails
```

A long job, such as a big refactor, can make hundreds of tool calls. Most old results no longer matter. The file you read an hour ago has changed since then anyway.

## Counting the size
The code does not count tokens for real. It makes a rough guess.

```python
def estimate_tokens(messages: list) -> int:
    return len(str(messages)) // 4
```

A token is a small piece of text, about four letters long. The guess is rough, but it is fine for one choice: is the chat too big yet?

## Layer 1: micro_compact
Before every model call, `micro_compact` looks at the tool results. The last three stay whole. Each older result longer than 100 characters becomes a short note.

```python
# before
{"role": "tool", "tool_call_id": "call_7", "content": "import os\n... 2,000 characters ..."}
# after
{"role": "tool", "tool_call_id": "call_7", "content": "[Previous: used read_file]"}
```

It finds the tool name from the call that asked for the result. This layer costs nothing. It needs no model call.

## Layer 2: auto_compact
When the guess passes `THRESHOLD` (50,000 tokens), the loop calls `auto_compact`.

```python
def auto_compact(messages: list, focus: str = "") -> list:
    path = TRANSCRIPT_DIR / f"transcript_{time.time_ns()}.jsonl"
    path.write_text(...)                       # 1. save the full chat
    summary = llm.chat(f"{prompt}\n\n{chat}", system=...).text   # 2. ask for a summary
    note = f"[Chat compacted. Full transcript: {path}]\n\n{summary}\n\nGo on from here."
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": note}]   # 3. start again
```

The summary is a plain `llm.chat` call with one prompt. It has no tools. The new chat ends with a user message, so the model knows it should carry on. The file path is in that message too. If the model needs an old detail, it can read the transcript with `read_file`.

## Layer 3: the compact tool
The model can ask for a summary itself. It calls `compact`, and it can pass a `focus`, such as "the login bug". The loop runs the tools in that turn first. Then it calls `auto_compact` with the focus, so the summary keeps what the model asked for.

This helps when the model knows a phase of work is over. It can clear the deck before the next phase.

## Why three layers
| Layer | When it runs | Cost |
| --- | --- | --- |
| `micro_compact` | Before every model call | None |
| `auto_compact` | When the chat passes `THRESHOLD` | One summary call |
| `compact` tool | When the model asks | One summary call |

The cheap layer runs all the time and keeps the chat lean. The costly layer runs only when it must. The tool lets the model pick a good moment.

## What is still missing
A summary can drop a plan. If the agent had a list of steps, a summary might keep only some of them. The next module keeps the plan in files, outside the chat, so no summary can lose it.

[Back to README](./README.md) | [Next guide: task system](../07-task-system/GUIDE.md)
