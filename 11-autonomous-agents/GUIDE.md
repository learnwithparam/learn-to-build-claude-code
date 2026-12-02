# 11 guide: autonomous agents

## The problem
In modules 09 and 10, a teammate only works when the lead gives it a job. When the job is done, it stops. Now say new tasks land on the board. Someone has to notice them and hand them out. That someone is the lead, and the lead is busy.

## The fix: WORK, then IDLE
A teammate now has two phases. In the WORK phase it runs the normal agent loop. In the IDLE phase it looks for more work. Here is the top of the cycle in `TeammateManager._loop`.

```python
while True:
    if self._work(name, messages) == "shutdown":
        break
    self._set_status(name, "idle")
    if self._idle(name, role, team_name, messages) == "shutdown":
        break
    self._set_status(name, "working")
self._set_status(name, "shutdown")
```

The WORK phase ends when the model stops asking for tools. It also ends when the model calls the `idle` tool. It runs at most `MAX_WORK_ROUNDS` model calls, which is 50.

## The IDLE phase
`_idle` waits `POLL_INTERVAL` seconds, then looks around. It does this until `IDLE_TIMEOUT` seconds have passed.

```python
for _ in range(max(1, int(IDLE_TIMEOUT / POLL_INTERVAL))):
    time.sleep(POLL_INTERVAL)
    news = self._take_inbox(name, messages)
    if news:
        return news
    for task in scan_unclaimed_tasks():
        if claim_task(task["id"], name).startswith("Claimed"):
            ...
            return "work"
return "shutdown"
```

1. New mail? Go back to work. A `shutdown_request` ends the teammate.
2. An open task? Claim it, add it to the chat and go back to work.
3. Nothing for the whole wait? Shut down.

So every teammate stops on its own in the end. No thread waits forever.

## Scanning the board
A task is open when three things are true.

```python
if task.get("status") == "pending" and not task.get("owner") and not task.get("blockedBy"):
    unclaimed.append(task)
```

It is pending. Nobody owns it. It waits on no other task.

## Claiming with a lock
Two idle teammates can scan the board at the same time. Both can see the same open task. A lock alone is not enough. The second teammate would get the lock after the first and take the task again.

```python
with _claim_lock:
    task = json.loads(path.read_text())
    if task.get("owner") and task["owner"] != owner:
        return f"Error: task {task_id} is already owned by {task['owner']}"
    task["owner"] = owner
    task["status"] = "in_progress"
```

The lock makes the check and the write happen as one step. The owner check turns the late teammate away. It then tries the next open task.

## The identity block
Module 06 showed how a long chat gets squeezed into a short summary. After that, a teammate can forget its own name. A short chat is a hint that this has happened. So before new work starts, the teammate gets a reminder.

```python
if len(messages) <= 4:
    messages.insert(1, make_identity_block(name, role, team_name))
    messages.insert(2, {"role": "assistant", "content": f"I am {name}. Continuing."})
```

The block is a user message in `<identity>` tags. It says the name, the role and the team.

## How the lead makes tasks
The lead has no task tool. Its system prompt shows the shape of a task file. So the lead writes tasks with `write_file` into `.tasks/`, and teammates find them there.

## The choices
| Choice | Why |
| --- | --- |
| Poll every 5 seconds | Quick to react, but not busy all the time |
| Stop after 60 idle seconds | An idle thread should not live forever |
| 50 rounds per work phase | A confused model cannot loop forever |
| A lock and an owner check | One task, one owner |
| The identity block | A summary can wipe out who the teammate is |

[Back to README](./README.md) | [Next guide: worktree isolation](../12-worktree-isolation/GUIDE.md)
