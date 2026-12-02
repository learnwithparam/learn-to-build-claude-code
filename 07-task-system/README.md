# 07: Task system

> Key idea: keep the plan outside the chat. A summary can lose it, but a file cannot.

## What you will learn
- Why a plan that lives in the chat is at risk once the chat is compacted.
- How tasks saved as JSON files in `.tasks/` outlast any summary, and any restart.
- How tasks wait on each other with `blockedBy` and `blocks`.
- How finishing one task frees the tasks that waited on it.

## Before you start
- You ran `make setup` and put your key in `.env`.
- You have read [06: Context compaction](../06-context-compaction/README.md).

## Run it

```bash
make 07-task-system
```

Expect: `07 task system in <your folder>. Type q to quit.` Then type a task, such as `plan three tasks for a small web page, each one after the last`.

You can also pass one task and let it finish on its own.

```bash
uv run python 07-task-system/agent.py "make a task to write done.txt, then write it and mark the task done"
```

Expect: yellow `> task_create:` and `> task_update:` lines, then a short answer. The folder now holds `.tasks/task_1.json`.

## What to watch
1. The `.tasks/` folder. Each task is one small JSON file you can open with `cat`.
2. The links. When task 2 waits on task 1, task 2 lists `1` in `blockedBy`, and task 1 lists `2` in `blocks`.
3. The unblock. Mark task 1 `completed`, and task 1 drops out of every `blockedBy` list.
4. Restart the agent. Ask it to list the tasks. They are still there.

## The idea in one picture

```text
.tasks/
  task_1.json  {"id": 1, "status": "completed", "blocks": [2]}
  task_2.json  {"id": 2, "status": "pending",   "blockedBy": [],  "blocks": [3]}
  task_3.json  {"id": 3, "status": "pending",   "blockedBy": [2]}

task 1 -> task 2 -> task 3
 done     free now   still waits
```

## Files
| File | What it holds |
| --- | --- |
| [agent.py](./agent.py) | `TaskManager`, eight tools and the loop |
| [GUIDE.md](./GUIDE.md) | A slower walk through the code |
| [EXERCISES.md](./EXERCISES.md) | Four things to try |

## Where to go next
Next: [08: Background tasks](../08-background-tasks/README.md).

### In the real Claude Code
Claude Code keeps a to-do list for long tasks and shows it to you as it works. It also reads `CLAUDE.md` at the start of every session, which is one more way to keep facts outside the chat. Read the [Claude Code docs](https://code.claude.com/docs) to learn more.
