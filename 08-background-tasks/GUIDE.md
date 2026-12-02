# 08 guide: work while you wait

## The problem
In modules 01 to 07, every tool call blocks the loop. The model asks for a command. The loop waits for it to end. Only then does the model get to think again.

```text
one after another:
  [tests 30s] -> wait -> [lint 10s] -> wait -> [build 20s]     60s, the agent sits idle

all at once:
  [tests 30s]
  [lint 10s]      all three start at once
  [build 20s]                                                   30s, the agent keeps going
```

## The fix: BackgroundManager
`BackgroundManager` runs each command in its own thread. A thread is a second line of work inside the same program.

```python
def run(self, command: str) -> str:
    task_id = uuid.uuid4().hex[:8]
    self.tasks[task_id] = {"status": "running", "result": None, "command": command}
    threading.Thread(target=self._execute, args=(task_id, command), daemon=True).start()
    return f"Background task {task_id} started: {command[:80]}"
```

`run` returns at once with a short task id. The thread runs `_execute`, which runs the command. When it ends, `_execute` saves the result. It also puts a note in `_notification_queue`.

## The drain step
The notes wait in the queue. Before each model call, the loop drains it. That means it takes every note out and adds them to the chat as one user message.

```python
def agent_loop(messages: list) -> str:
    while True:
        notes = BG.drain_notifications()
        if notes:
            lines = "\n".join(f"[bg:{n['task_id']}] {n['status']}: {n['result']}" for n in notes)
            messages.append({"role": "user", "content": f"<background-results>\n{lines}\n</background-results>"})
        reply = llm.chat(messages=messages, tools=TOOLS)
        ...
```

So the model hears about a finished command on its next turn. It never gets cut off in the middle of one. The note holds the first 500 characters of the output. The model can call `check_background` with the task id to read all of it.

One catch: the drain only runs inside the loop. If the model ends its turn while a command still runs, the note waits for your next task.

## The lock
Two threads touch the queue. A background thread adds notes. The main thread drains them. If both act at the same moment, a note could be lost. `_lock` makes them take turns.

```python
def drain_notifications(self) -> list:
    with self._lock:
        notes = list(self._notification_queue)
        self._notification_queue.clear()
    return notes
```

## Choices in the code
| Choice | Why |
| --- | --- |
| Daemon threads | They stop when the program stops, so they never keep it open |
| Short random task ids | No shared counter to guard |
| A queue of notes | The thread that runs a command does not need to know about the chat |
| Drain before each model call | The model sees fresh results on every turn |
| A 300 second limit | A stuck command ends as `timeout` and does not hang forever |

[Back to README](./README.md) | [Next guide: agent teams](../09-agent-teams/GUIDE.md)
