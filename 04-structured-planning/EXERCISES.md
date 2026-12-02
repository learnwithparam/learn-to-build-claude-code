# 04 exercises: structured planning

## Exercise 1: add a priority
Goal: let each item say how much it matters.

1. Add a `priority` field to `TODO_ITEM` in `agent.py`. Allow `high`, `medium` or `low`.
2. In `TodoManager.update`, check that the value is one of the three.
3. In `TodoManager.render`, show it at the start of each line.

```text
[>] (high) Fix the login bug <- Fixing the login bug
[ ] (medium) Add tests
[ ] (low) Update the docs
```

4. Tell the model about priorities in `SYSTEM`.
5. Give the agent a task with a few parts and watch the order it picks.

Check: the agent sets a priority on each item and starts with a high one.

## Exercise 2: undo the last change
Goal: let the agent go back after a bad update.

1. In `TodoManager.update`, save the old list before you keep the new one.

```python
def update(self, items):
    ...
    self.previous = self.items
    self.items = checked
    return self.render()

def undo(self):
    if not getattr(self, "previous", None):
        return "Nothing to undo."
    self.items, self.previous = self.previous, None
    return self.render()
```

2. Add a `TodoUndo` tool to `TOOLS` and `TOOL_HANDLERS`.
3. Ask the agent to make a list, change it, then undo the change.

Check: the list on screen goes back to the one before.

## Exercise 3: time each step
Goal: see how long the agent spends on each item.

1. When an item moves to `in_progress`, save the time with `time.time()`.
2. When it moves to `completed`, save how many seconds it took.
3. Show the time in `render`.

```text
[x] Fix the login code (2.3s)
[>] Add tests (1.5s so far) <- Adding tests
[ ] Update the docs
```

4. Show the total time at the bottom.

Check: the times you see match how long each step took on screen.
