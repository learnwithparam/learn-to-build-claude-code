# 06 exercises: context compaction

## Exercise 1: watch old results shrink
Goal: see layer 1 at work.

1. In `agent_loop`, add `print(messages)` right after the call to `micro_compact`.
2. Run `make 06-context-compaction` and give it a task with many tool calls.

```text
>> list the Python files here and read the first 10 lines of each
```

3. After five or more tool calls, look at the printed chat.

Check: older long results read `[Previous: used read_file]`. The last three are whole. The agent still did the task.

## Exercise 2: make the summary fire
Goal: see layer 2 at work.

1. Set `THRESHOLD = 2000` in `agent.py`.
2. Run the agent and give it a task that reads a lot.

```text
>> read every README in this folder and tell me what each one is about
```

3. Watch for `[auto_compact triggered]`.
4. Open the `.transcripts/` folder and read the file there.

Check: the agent went on with the task after the summary. The transcript holds the full chat from before.

## Exercise 3: ask for a compact
Goal: see layer 3 at work.

1. Set `THRESHOLD` back to `50_000`.
2. Do some work with the agent first. Then type this.

```text
>> compact the chat and keep what we learned about the folder layout
```

3. Watch for a `> compact:` line, then `[manual compact]`.

Check: the model called the tool itself. Ask it about the folder layout. It can still answer from the summary.

## Exercise 4: tune the layers
Goal: change how hard the agent forgets.

1. Set `KEEP_RECENT = 1`. Now only the last result stays whole.
2. After each model reply, print `[tokens: ~{estimate_tokens(messages)}]`.
3. Add a line to the summary prompt in `auto_compact`. Ask it to list every file the agent changed.
4. Run one long task before and after your changes. Compare the token counts.

Check: you can explain when you would forget more, and when you would keep more.
