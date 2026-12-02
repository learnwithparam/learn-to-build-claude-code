# 11 exercises: autonomous agents

## Exercise 1: watch a teammate claim work
Goal: see a teammate find a task with no one telling it to.

1. Run `make 11-autonomous-agents`.
2. Ask for tasks first.

```text
11 >> make three tasks on the board: write README, add tests, set up CI
```

3. Then start a teammate.

```text
11 >> spawn alice as a coder. Tell her to go idle and wait for work.
```

4. Watch for `[alice] auto-claimed task #...` lines.
5. Type `/tasks` to see which tasks alice owns.

Check: alice took tasks from the board on her own.

## Exercise 2: see the IDLE phase
Goal: watch the WORK, IDLE, WORK cycle.

1. Spawn a teammate with a small job that ends fast.
2. Type `/team` until its status says `idle`.
3. Ask the lead to add a new task to the board.
4. Within a few seconds, the teammate claims it. Type `/team` again.
5. Now wait a full minute with no new task. Type `/team` once more.

Check: the status went working, idle, working, then shutdown.

## Exercise 3: test the identity block
Goal: see that a teammate keeps its name after its chat is cut short.

1. In `_idle`, find the `len(messages) <= 4` check.
2. Before it, cut the chat down to the system prompt and one summary line, like this.

```python
messages[1:] = [{"role": "user", "content": "Summary: you did some tasks."}]
```

3. Run Exercise 1 again. Ask alice in a message what her name and role are.

Check: alice still knows who she is, because the `<identity>` block came back.

## Exercise 4: claim the most important task first
Goal: make auto-claim smarter.

1. Add a `priority` field to tasks, from 1 to 5.
2. Change `scan_unclaimed_tasks()` so the highest priority comes first.
3. Print `[alice] auto-claimed task #3 (priority: 5)` when a task is claimed.
4. Make tasks with mixed priorities and spawn a teammate.

Check: the teammate takes the important tasks first.
