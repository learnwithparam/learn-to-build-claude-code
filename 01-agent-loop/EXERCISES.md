# 01 exercises: the agent loop

## Exercise 1: read the code
Goal: know what each part of `agent.py` does.

1. Open `agent.py` and find these parts.
   - The loop. It is the `while True` in `agent_loop`.
   - The tool. It is the `TOOLS` list.
   - The place where the model stops. It is the check for `reply.tool_calls`.
2. Write one line about each part in your own words.

Check: you can say the flow out loud. Task, model, tool, result, model again.

## Exercise 2: run it and watch
Goal: see the loop at work.

1. Run `make 01-agent-loop`.
2. Try these tasks and watch the yellow `$` lines.

```text
>> list the files here
>> what language is this project written in?
>> make hello.txt that says Hello from the agent
```

3. For each task, count the commands. Did they come in a sensible order? When did it stop?

Check: the model chose every command and chose when to stop.

## Exercise 3: change the system prompt
Goal: see how the prompt shapes what the agent does.

1. Find `SYSTEM` in `agent.py`.
2. Try a new prompt, one at a time.
   - "Before each command, say in one line why you run it."
   - "Use only one command per task."
3. Run the same task again and compare.

Check: the code did not change, but the agent acted in a new way.
