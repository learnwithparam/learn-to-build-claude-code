# 04: Structured planning

> Key idea: a plan the model can see is a plan it can keep. Rules on that plan keep it short and on track.

## What you will learn
- Why a plan that lives only in the chat fades on a long job.
- How one new tool, `TodoWrite`, puts the plan on screen for you and the model.
- How a few firm rules make the list more useful, not less.
- How a short reminder nudges the model back to its plan.

## Before you start
- You ran [03: Tool design](../03-tool-design/README.md) and know its four tools.

## Run it

```bash
make 04-structured-planning
```

Expect: `04 structured planning in <your folder>. Type q to quit.` Then type a task with a few steps.

You can also pass one task and let it finish on its own.

```bash
uv run python 04-structured-planning/agent.py "make a to-do list, then make done.txt that says READY"
```

Expect: yellow `> TodoWrite` lines, each followed by the list with `[ ]`, `[>]` and `[x]` marks, then a short answer.

## What to watch
1. The model writes the list before it starts the work.
2. Only one item has the `[>]` mark at a time. That is the item it is on now.
3. Each time it calls `TodoWrite`, it sends the whole list again. The list it gets back is the one it reads next.
4. On a long task, you may see a purple line. That is the reminder to update the list.

## The idea in one picture

```text
task -> TodoWrite (plan) -> tools -> TodoWrite (tick one off) -> tools -> ... -> answer

[x] Read the code
[>] Add the tests   <- Adding the tests
[ ] Update the docs
(1/3 completed)
```

## Files
| File | What it holds |
| --- | --- |
| [agent.py](./agent.py) | The four tools from 03, plus `TodoManager` and the `TodoWrite` tool |
| [GUIDE.md](./GUIDE.md) | A slower walk through the code |
| [EXERCISES.md](./EXERCISES.md) | Three things to try |

## Where to go next
Next: [05: Subagents and skills](../05-subagents-and-skills/README.md).

### In the real Claude Code
Claude Code keeps a to-do list too. On a long task, it writes the steps down and shows you the list as it works. This module builds a small copy of that idea. Read the [Claude Code docs](https://code.claude.com/docs) to learn more.
