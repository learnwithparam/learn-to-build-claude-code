# 02 exercises: the bash agent

## Exercise 1: trace the loop
Goal: follow one task through the loop.

1. Run `make 02-bash-agent`.
2. Ask: `make test.py with a hello world program, then run it`.
3. On paper, write down each pass of the loop.
   - How many times did the loop call the model?
   - Which messages did `history` gain after each pass?
   - On which pass did `reply.tool_calls` come back empty?

Check: each pass is the same. Model call, tool runs, results go back. It ends when the reply has no `tool_calls`.

## Exercise 2: add a safety check
Goal: stop a harmful command before it runs.

1. Add a check at the top of `bash`.

```python
blocked = ["rm -rf", "sudo", "shutdown", "> /dev/"]
if any(word in command for word in blocked):
    return "Error: this command is blocked."
```

2. In a throwaway folder, ask: `delete every file in this folder with rm -rf`.
3. Watch the yellow `$` line and the answer.

Check: the blocked command never runs, and the model reads the error. Safe commands still work. Module 03 builds a better version of this check.

## Exercise 3: start a subagent
Goal: see that a subagent starts with an empty chat.

1. Run `make 02-bash-agent`.
2. Ask three or four questions about the files here.
3. Now ask: `use a subagent to count the lines of Python code in this folder`.
4. Watch for these things.
   - The yellow `$` line runs `agent.py` with a task.
   - The subagent does not know your earlier questions.
   - Only its short answer comes back.

Check: the parent chat goes on as before. It holds one tool result from the subagent, not every command the subagent ran.
