# 08: Background tasks

> Key idea: start a slow command and keep working. The result comes back as a note when it is done.

## What you will learn
- Why a slow command stalls the whole agent loop.
- How `background_run` starts a command in a thread and returns at once.
- How a notification queue carries results back from the threads.
- The drain step: before each model call, the loop empties the queue into the chat.

## Before you start
- You ran `make setup` and put your key in `.env`.
- You have read [07: Task system](../07-task-system/README.md).

## Run it

```bash
make 08-background-tasks
```

Expect: `08 background tasks in <your folder>. Type q to quit.` Then type a task, such as `run 'sleep 3 && echo done' in the background, and tell me when it ends`.

You can also pass one task and let it finish on its own.

```bash
uv run python 08-background-tasks/agent.py "use background_run to run: echo READY > done.txt"
```

Expect: a yellow `> background_run:` line that says `Background task <id> started`, then a short answer.

## What to watch
1. The start. `background_run` answers with a task id right away. It does not wait.
2. The other work. The agent can call more tools while the command runs.
3. The note. When the command ends, a `<background-results>` message shows up in the chat before the next model call.
4. The check. `check_background` shows each task as `running`, `completed`, `timeout` or `error`.

## The idea in one picture

```text
loop:  [start A] -> [start B] -> [other work] -> drain queue -> model call
            |            |                            ^
            v            v                            |
         thread A     thread B  ---- notes ---->  queue
```

## Files
| File | What it holds |
| --- | --- |
| [agent.py](./agent.py) | `BackgroundManager`, six tools and the loop |
| [GUIDE.md](./GUIDE.md) | A slower walk through the code |
| [EXERCISES.md](./EXERCISES.md) | Four things to try |

## Where to go next
Next: [09: Agent teams](../09-agent-teams/README.md).

### In the real Claude Code
The Bash tool in Claude Code can run a long command in the background and check on it later. So it can start a test run or a dev server and keep working while it goes. Read the [Claude Code docs](https://code.claude.com/docs) to learn more.
