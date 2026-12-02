# 12 exercises: worktree isolation

## Exercise 1: make and use a worktree
Goal: see that a worktree keeps changes apart.

1. Run `make 12-worktree-isolation` inside a git repo.
2. Ask for a task and a worktree.

```text
12 >> make a task "add hello feature" and a worktree named hello for it
```

3. Ask the agent to make a file inside the worktree.
4. Look in `.worktrees/hello`. Then look in your main folder.
5. Ask for `worktree_status` on `hello`.

Check: the file is in the worktree, and not in the main folder.

## Exercise 2: two tasks side by side
Goal: run two tasks in two worktrees.

1. Make two tasks: "add feature A" and "add feature B".
2. Make one worktree for each task.
3. Write a different file in each worktree.
4. Check that each worktree has only its own file.
5. Ask for `worktree_list` and `task_list`.

Check: the two tasks never touched each other's files.

## Exercise 3: the full life of a worktree
Goal: go from create to remove and read the log.

1. Make a task and a worktree for it.
2. Do some work inside the worktree. Commit it there.
3. Remove the worktree with `complete_task` set to true.
4. Ask for `task_list`. The task should be completed.
5. Ask for `worktree_events`.

Check: the log shows the create events, the remove events and `task.completed`.

## Exercise 4: add a merge tool
Goal: bring the work back into the main branch.

1. Add a `worktree_merge` tool. It runs `git merge wt/<name>` in the main folder.
2. If the merge fails, return the git message so the model can see the conflict.
3. Emit `worktree.merge.before` and `worktree.merge.after` events.
4. Try the full flow: create, work, commit, merge, remove.

Check: you can go from branch to merge to cleanup with tools alone.
