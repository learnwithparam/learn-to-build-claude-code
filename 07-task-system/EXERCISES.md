# 07 exercises: task system

## Exercise 1: build a task graph
Goal: make a chain of tasks and watch one free the next.

1. Run `make 07-task-system`.
2. Ask for three linked tasks.

```text
>> create three tasks: "Set up the project", "Build the feature", "Write tests".
>> The feature waits on the setup. The tests wait on the feature.
```

3. In another terminal, run `ls .tasks/` and `cat .tasks/task_2.json`.
4. Ask the agent to mark task 1 as completed. Read `task_2.json` again.

Check: task 2 listed `1` in `blockedBy` before. Now that list is empty.

## Exercise 2: outlast a reset
Goal: prove the tasks do not live in the chat.

1. Make a few tasks with the agent.
2. Type `q` to quit. Start the agent again, so the chat is empty.
3. Ask it to list all tasks.

Check: every task is still there. The agent can pick up the work with no memory of the old chat.

## Exercise 3: add a priority
Goal: grow `TaskManager` with a new field.

1. Add a `priority` field (1 to 5) in `create()`.
2. Add `priority` to the `task_create` tool, and to its handler.
3. In `list_all()`, sort the tasks with the highest priority first.
4. Show `[!]` next to tasks with priority 4 or 5.

Check: the list shows high-priority tasks first, with the `[!]` mark.

## Exercise 4: add a search tool
Goal: find tasks on a big board without listing them all.

1. Add a `task_search` tool that takes a `query`.
2. Match the query against each subject and description. Ignore upper and lower case.
3. Return the tasks that match, in full.
4. Make ten or more tasks, then try a few searches.

Check: the agent finds the right tasks with one call.
