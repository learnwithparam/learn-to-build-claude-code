# 05 exercises: subagents and skills

## Exercise 1: add a test agent type
Goal: make a subagent that runs tests but cannot change code.

1. Add a new type to `AGENT_TYPES` in `subagent.py`.

```python
"test": {
    "description": "Runs the tests and reports what passed and what failed.",
    "tools": ["bash", "read_file"],
    "prompt": "Run the tests. Say which passed, which failed, and why.",
},
```

2. The `Task` tool reads its list of types from `AGENT_TYPES`, so it picks up the new one.
3. Run `subagent.py` and ask: "run the Python tests here and tell me which pass".

Check: you see a purple `[test]` line, and no file changes.

## Exercise 2: write your own skill
Goal: write a `SKILL.md` and watch the agent load it.

1. Make the file `skills/git-workflow/SKILL.md` in the repo.

```markdown
---
name: git-workflow
description: Good habits for git. Use when committing, branching or reading git history.
---

# Git workflow

## Commit messages
Start with a type: feat, fix, docs, refactor or test.

## Before you commit
1. Run the tests.
2. Read the diff.
3. Stage only the files that belong together.
```

2. Run `make 05-subagents-and-skills`. Look for `git-workflow` in the `Skills:` line.
3. Ask: "help me commit my recent changes".

Check: you see a yellow `> Skill` line, and the agent follows your steps.

## Exercise 3: run subagents side by side
Goal: start more than one subagent at the same time.

1. In `agent_loop`, find the `Task` calls in one reply.
2. Run them at the same time with a thread pool.

```python
from concurrent.futures import ThreadPoolExecutor

with ThreadPoolExecutor(max_workers=3) as pool:
    outputs = list(pool.map(lambda call: run_tool(call, TOOL_HANDLERS), task_calls))
```

3. Ask for three jobs at once: "look at the folder layout, sum up the README, and check for secrets in the code".
4. Time it, then time the old way.

Check: the subagents run at the same time, and the total time goes down.

## Exercise 4: one full job
Goal: see every idea so far work together.

1. Give `agent.py` this task.

```text
Make a small Python calculator with add, subtract, multiply and divide in main.py.
Add tests in test_calc.py and a README.md. Run the tests and fix any that fail.
```

2. Watch for these things.
   - Does it make a to-do list first?
   - Does it start a subagent to look or to write code?
   - Does it load a skill?
   - Does it tick items off as it goes?
3. Give the same task to the 03 agent and compare.

Check: you can point to each idea from 04 and 05 in what you saw.
