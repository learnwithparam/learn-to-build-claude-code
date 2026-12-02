# 04 guide: structured planning

## The problem: the plan fades
The agent in 03 can plan. But the plan lives only in its chat. Say you ask for three things: fix the login code, add tests, and update the docs.

```text
Model: "I will do A, then B, then C."
... ten tool calls later, with long file dumps in between ...
Model: "What was I doing?"
```

Each tool result pushes that first plan further back. The model may skip a step, or do one twice. We call this context fade.

## The fix: one new tool
`TodoWrite` lets the model write its plan down as a list. Each item has three fields.

| Field | What it holds | Example |
| --- | --- | --- |
| `content` | The step | `Add the tests` |
| `status` | `pending`, `in_progress` or `completed` | `in_progress` |
| `activeForm` | The step as it runs | `Adding the tests` |

The model sends the whole list each time. The new list replaces the old one. The tool sends back the list as text, so the newest plan is always near the end of the chat.

```text
[x] Fix the login code
[>] Add the tests <- Adding the tests
[ ] Update the docs
(1/3 completed)
```

## The TodoManager
`TodoManager` in `agent.py` holds the list. Its `update` method checks each new list before it keeps it.

| Rule | Why |
| --- | --- |
| At most 20 items | A list that never ends is no plan at all |
| Only one item `in_progress` | The model works on one thing at a time |
| Each item needs `content` and `activeForm` | You and the model can both read each step |
| Status must be one of three words | The marks on screen stay clear |

If a rule fails, `update` raises an error. The loop catches it and sends the error text back as the tool result. The model reads it and tries again. The old list stays as it was.

These rules do not hold the model back. They give it a shape to work in.

## Two reminders
A rule can force a shape. It cannot make the model use the tool. For that, the agent adds short notes to the chat.

- `INITIAL_REMINDER` goes with your first task. It asks for a plan first.
- `NAG_REMINDER` goes in when the model has gone `NAG_AFTER` rounds with no `TodoWrite` call. A round is one reply with tool calls.

The nag check sits inside `agent_loop`, so it can fire in the middle of a long job. After a nag, the count starts again from zero.

```python
if any(call.name == "TodoWrite" for call in reply.tool_calls):
    rounds_without_todo = 0
else:
    rounds_without_todo += 1
if rounds_without_todo >= NAG_AFTER:
    messages.append({"role": "user", "content": NAG_REMINDER})
    rounds_without_todo = 0
```

## When a list helps
Not every task needs one. Asking what is in a file needs no plan. A list helps when a job has many steps, touches many files, or runs for many tool calls. A good rule of thumb: if you would write a checklist for it, so should the agent.

[Back to README](./README.md) | [Next guide: subagents and skills](../05-subagents-and-skills/GUIDE.md)
