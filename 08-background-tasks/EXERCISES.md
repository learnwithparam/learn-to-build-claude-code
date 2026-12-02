# 08 exercises: background tasks

## Exercise 1: run commands side by side
Goal: see three commands run at once.

1. Run `make 08-background-tasks`.
2. Ask for three slow commands in the background.

```text
>> run these three in the background: "sleep 3 && echo done1", "sleep 2 && echo done2", "sleep 1 && echo done3"
```

3. Watch the three `> background_run:` lines. They come one right after the other.
4. Ask the agent to check on the tasks.

Check: all three started at once. The shortest one ended first.

## Exercise 2: see the drain step
Goal: learn when a note reaches the model.

1. Ask for one long command in the background.

```text
>> run "sleep 5 && echo LONG_DONE" in the background
```

2. Ask a quick question right away. The agent answers without a wait.
3. Wait a little over five seconds. Ask another question.
4. Add `print(messages[-1])` right after the drain step, to see the note when it lands.

Check: the `<background-results>` note with `LONG_DONE` came in at the start of a turn, not in the middle of one.

## Exercise 3: show progress
Goal: let the model see how long a task has run.

1. In `run`, save the start time in the task with `time.time()`.
2. In `check`, show the seconds since the start for each running task.
3. Start a long command and check it a few times.

Check: the seconds go up while the task runs.

## Exercise 4: cancel a task
Goal: stop a background command early.

1. In `_execute`, use `subprocess.Popen` in place of `subprocess.run`. Keep the process in the task.
2. Add a `cancel_background` tool that calls `process.kill()`.
3. Put a `cancelled` note in the queue when you kill one.
4. Start `sleep 30` in the background, then cancel it.

Check: the task stops, and the agent keeps working.
