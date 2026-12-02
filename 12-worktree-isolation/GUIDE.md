# 12 guide: worktree isolation

## The problem
Two agents share one folder. Agent A is halfway through a change to `src/auth.py`. Agent B runs the tests on that same file. The tests fail, and B reports a bug that is not real.

```text
Agent A: edit src/auth.py     (half done)
Agent B: run the tests        (sees the half-done file)
Agent B: "the tests fail!"    (a false alarm)
```

## The fix: git worktrees
A git worktree is a second folder that belongs to the same repo. It has its own branch and its own copy of the files. A change in one worktree does not show up in another.

```text
main folder        .worktrees/auth/          .worktrees/tests/
  src/auth.py        src/auth.py (changed)     src/auth.py (as before)
```

Git does the hard part. The agent runs one command.

```python
self._run_git(["worktree", "add", "-b", branch, str(path), base_ref])
```

## Two parts that work together
The task board is the plan. Each task file in `.tasks/` can name a worktree.

```python
def bind_worktree(self, task_id, worktree, owner=""):
    task = self._load(task_id)
    task["worktree"] = worktree
    if task["status"] == "pending":
        task["status"] = "in_progress"
```

The worktrees are where the work runs. `WorktreeManager` keeps a list of them in `.worktrees/index.json`. Its main methods are these.

| Method | What it does |
| --- | --- |
| `create` | Runs `git worktree add` on a new branch `wt/<name>`. Links the task if you give one. |
| `run` | Runs a shell command with the worktree as its folder |
| `status` | Runs `git status` inside the worktree |
| `keep` | Marks the worktree as kept, to look at later |
| `remove` | Runs `git worktree remove`, unlinks the task and can mark it completed |

`remove` refuses a worktree with changes in it, unless you pass `force`. The branch stays, so no commit is lost.

## Safe names
The model picks the worktree name, and the name becomes a folder. A name like `../../home` could point outside `.worktrees/`. So `_validate_name` allows only letters, numbers, dots, dashes and underscores, up to 40 of them. It also turns away `.` and `..`.

## The event bus
Every step writes one line to `.worktrees/events.jsonl`. Lines are only ever added, never changed.

```python
def emit(self, event, task=None, worktree=None, error=""):
    payload = {"event": event, "ts": time.time(), "task": task or {}, "worktree": worktree or {}}
```

A full run leaves a story you can read with `worktree_events`.
- `worktree.create.before`, then `worktree.create.after` or `worktree.create.failed`
- `worktree.remove.before`, then `worktree.remove.after` or `worktree.remove.failed`
- `task.completed` and `worktree.keep`

## No repo, no worktrees
Worktrees need a git repo with at least one commit. `git_problem` checks both when the agent starts. If one is missing, the agent prints what to do and stops.

## A typical run

```text
1. task_create("add hello")                      -> task 1
2. worktree_create("hello", task_id=1)           -> .worktrees/hello on branch wt/hello
3. worktree_run("hello", "echo hi > hello.txt")  -> runs in .worktrees/hello
4. worktree_run("hello", "git add . && git commit -m hello")
5. worktree_remove("hello", complete_task=True)  -> task 1 is completed
```

## The choices
| Choice | Why |
| --- | --- |
| Git worktrees | Built into git, quick to make, one branch each |
| Name checks | A name can never reach outside `.worktrees/` |
| An event log | You see what happened without filling the task files |
| Keep or remove | Sometimes you want to look at the work before you throw it away |

[Back to README](./README.md) | [Previous guide: autonomous agents](../11-autonomous-agents/GUIDE.md)
