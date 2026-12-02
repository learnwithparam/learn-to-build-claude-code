# 12: Worktree isolation

> Key idea: give each task its own folder. Tasks say what to do. Worktrees are where it gets done.

## What you will learn
- What a git worktree is: a second folder of the same repo, on its own branch.
- How to link a task on the board to one worktree.
- How to run commands inside a worktree, so the main folder stays clean.
- How an event log records each step, so you can see what happened.

## Before you start
- You ran `make setup` and put your key in `.env`.
- You did [11: Autonomous agents](../11-autonomous-agents/README.md) and [07: Task system](../07-task-system/README.md).
- You run it inside a git repo with at least one commit. The workshop folder is one.

To try it in a fresh, empty folder, make a repo first.

```bash
git init && git commit --allow-empty -m start
```

## Run it

```bash
make 12-worktree-isolation
```

Expect: `12 worktree isolation in <your repo>. Type q to quit.`

Then ask for a task that gets its own worktree.

```text
12 >> make a task "add hello", make a worktree named hello for it, and write hello.txt inside it
```

Expect: yellow `>` lines for `task_create`, `worktree_create` and `worktree_run`, then a short answer.

The new folder is `.worktrees/hello`. The file is there, and not in your main folder.

Outside a git repo, the agent stops at once with a message that tells you how to make one.

## What to watch
1. `worktree_create` makes a new branch, `wt/hello`, in a new folder.
2. The task now shows `wt=hello`. The board knows where the work lives.
3. `worktree_run` runs the command in that folder, not in yours.
4. `worktree_events` shows the log: before, after and failed events for each step.

## The idea in one picture

```text
task board (.tasks/)          worktrees (.worktrees/)
  task_1: add hello  ------->   hello/   branch wt/hello
  task_2: add tests  ------->   tests/   branch wt/tests
                                index.json    which worktrees exist
                                events.jsonl  what happened, in order
```

## Files
| File | What it holds |
| --- | --- |
| [agent.py](./agent.py) | `EventBus`, `TaskManager`, `WorktreeManager` and 16 tools |
| [GUIDE.md](./GUIDE.md) | A slower walk through the code |
| [EXERCISES.md](./EXERCISES.md) | Four things to try |

## Where to go next
This is the last module. You built the agent loop, then tools, plans, helpers, memory, tasks, teams and now isolation. Go back to the [course overview](../README.md) to see all twelve steps side by side. Then read the [Claude Code docs](https://code.claude.com/docs) to compare your agent with the real one.

### In the real Claude Code
Claude Code can start a subagent in its own git worktree. Its edits then do not touch your folder. Each subagent also has its own context window and its own system prompt. Read about subagents in the [docs](https://code.claude.com/docs/en/sub-agents).
