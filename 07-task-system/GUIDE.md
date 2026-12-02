# 07 guide: a plan on disk

## The problem
Module 06 added compaction. It keeps the chat small, but it has a cost. A plan that lives only in the chat can get lost in the summary.

```text
before the summary:
  "Steps: 1) fix login, 2) add tests, 3) update the docs"
after the summary:
  "We worked on the login code."      (the steps are gone)
```

The to-do list from module 04 had the same weak spot. It lived in a Python object, so it was gone when the program stopped.

## The fix: one file per task
`TaskManager` saves each task as a JSON file in `.tasks/`.

```text
.tasks/
  task_1.json  {"id": 1, "subject": "Fix login",    "status": "completed"}
  task_2.json  {"id": 2, "subject": "Add tests",    "blockedBy": [1], "status": "pending"}
  task_3.json  {"id": 3, "subject": "Update docs",  "blockedBy": [2], "status": "pending"}
```

The chat can be cut down to one line, and the tasks are still there. You can stop the agent, start it again, and ask for the list.

Each task has a status: `pending`, `in_progress` or `completed`. It also has an empty `owner` field. Module 11 fills it in, when agents claim tasks.

## The task graph
Some tasks must wait for others. Tests come after the code they test. Each task keeps two lists.

- `blockedBy`: the tasks it waits on.
- `blocks`: the tasks that wait on it.

When you link two tasks, `_link` writes both ends. So the graph reads the same from either side.

```python
def _link(self, blocker_id: int, blocked_id: int) -> None:
    blocker, blocked = self._load(blocker_id), self._load(blocked_id)
    if blocked_id not in blocker["blocks"]:
        blocker["blocks"].append(blocked_id)
    if blocker["status"] != "completed" and blocker_id not in blocked["blockedBy"]:
        blocked["blockedBy"].append(blocker_id)
```

A task that is done blocks nothing. So `_link` will not add a finished task to a `blockedBy` list.

## Finishing a task
When a task is marked `completed`, `_clear_dependency` removes it from every `blockedBy` list.

```python
def _clear_dependency(self, completed_id: int) -> None:
    for task in self._all():
        if completed_id in task["blockedBy"]:
            task["blockedBy"].remove(completed_id)
            self._save(task)
```

A task with an empty `blockedBy` list is ready to start. Finish task 1, and task 2 is free.

## The task tools
| Tool | What it does |
| --- | --- |
| `task_create` | Make a task with a subject and an optional description |
| `task_update` | Change the status, or add `add_blocked_by` and `add_blocks` links |
| `task_list` | Show every task with `[ ]`, `[>]` or `[x]`, and what blocks it |
| `task_get` | Show one task in full |

Together with `bash`, `read_file`, `write_file` and `edit_file`, that makes eight tools.

## Why one file per task
| Choice | The trouble with it |
| --- | --- |
| A Python dict | Gone when the program stops |
| A database | A lot of setup for a short list |
| One JSON file for all tasks | Two agents writing at once can clash |
| One JSON file per task | Easy to read with `cat`, easy to change one at a time |

Many agents share these files in later modules. Small files keep that simple.

[Back to README](./README.md) | [Next guide: background tasks](../08-background-tasks/GUIDE.md)
