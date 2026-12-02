# 11: Autonomous agents

> Key idea: a good teammate does not wait to be told. When it runs out of work, it looks for more.

## What you will learn
- The WORK and IDLE cycle. A teammate works, then waits, then works again.
- How a teammate scans the task board for open tasks.
- How a lock and an owner check stop two teammates taking the same task.
- How a short name tag, the identity block, reminds a teammate who it is.

## Before you start
- You ran `make setup` and put your key in `.env`.
- You did [10: Team protocols](../10-team-protocols/README.md). This module keeps its inbox and its two protocols.
- You know the task board from [07: Task system](../07-task-system/README.md).

## Run it

```bash
make 11-autonomous-agents
```

Expect: `11 autonomous agents in <your folder>. Type /team, /inbox or /tasks to look around. Type q to quit.`

Then ask the lead for some tasks and one teammate.

```text
11 >> make two tasks on the board, then spawn alice as a coder to do them
```

Expect: yellow `>` lines from the lead, then `[alice]` lines as she claims tasks and works on them.

Type `/tasks` to see who owns what. Type `/team` to see if alice is working, idle or shut down.

## What to watch
1. Alice is never told which task to do. She finds it on the board.
2. When alice has nothing to do, she goes idle. She checks her inbox and the board every 5 seconds.
3. After 60 idle seconds with no work, she shuts down. A teammate cannot wait forever.
4. Each work phase has at most 50 model rounds, so a teammate cannot loop forever either.

## The idea in one picture

```text
spawn -> WORK -> IDLE -> new mail or open task? -> WORK
                  |
                  +-> 60 seconds and nothing -> shutdown
```

## Files
| File | What it holds |
| --- | --- |
| [agent.py](./agent.py) | The lead, the teammates, the WORK and IDLE cycle and the claim lock |
| [GUIDE.md](./GUIDE.md) | A slower walk through the code |
| [EXERCISES.md](./EXERCISES.md) | Four things to try |

## Where to go next
Next: [12: Worktree isolation](../12-worktree-isolation/README.md).

### In the real Claude Code
Claude Code can start subagents. Each one has its own context window and its own system prompt. You can define your own in `.claude/agents/` as Markdown files. Its Bash tool can also run a long command in the background and check on it later. Read the [Claude Code docs](https://code.claude.com/docs) to see what it offers for work that runs side by side.
