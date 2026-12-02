# 03 exercises: tool design

## Exercise 1: add a `grep_file` tool
Goal: design and build a new tool.

1. Add a fifth tool to `TOOLS`.

```python
llm.tool(
    "grep_file",
    "Find the lines in a file that hold some text.",
    path={"type": "string", "description": "File to search"},
    pattern={"type": "string", "description": "Text to find"},
)
```

2. Write `run_grep(path, pattern)`. Use `safe_path`, read the lines, and keep the ones that hold `pattern`.
3. Add it to `TOOL_HANDLERS`.
4. Ask the agent: `find every function in agent.py`.

Check: the agent picks `grep_file` over `bash` with `grep`. If it does not, make the tool text clearer.

## Exercise 2: change the agent's style
Goal: see how the system prompt shapes what the agent does.

1. Change `SYSTEM` to one of these.
   - Careful: "Before each step, say what you will do."
   - Chatty: "Explain why you chose each tool."
   - Short: "Use as few tool calls as you can."
2. Give each one the same task: `add a LICENSE file for the MIT license`.
3. Compare. How many tool calls? In what order? How much talk?

Check: same code, same tools, a new style. Only the prompt changed.

## Exercise 3: handle big files
Goal: make `read_file` safe for large files.

1. The model does not always pass `limit`. Change `run_read` so it helps on its own.
   - Count the lines first.
   - Over 200 lines, return the first 50, a line that says how many were skipped, then the last 20.
2. Make a big file: `python -c "for i in range(1000): print(f'line {i}')" > big.txt`.
3. Ask the agent to read `big.txt`.

Check: the agent gets the top and the end, not all 1,000 lines.

## Exercise 4: colors for each kind of line
Goal: make the output easy to scan.

1. Use these codes: yellow `\033[33m`, green `\033[32m`, red `\033[31m`, cyan `\033[36m`, reset `\033[0m`.
2. Print the tool name in cyan, a good result in green, and any result that starts with `Error` in red.
3. Print `thinking...` before each `llm.chat` call.

Check: you can tell tools, results and errors apart at a glance.

## Exercise 5: tune the permission gate
Goal: decide what counts as risky.

1. In a throwaway folder, run `make 03-tool-design`.
2. Ask: `make a.txt, then rename it to b.txt`. Answer `n` at the prompt.
3. Watch what the model does with `Denied by the user.` Does it ask you, stop, or try another way?
4. Add a pattern to `RISKY` for a command you would want to see first, such as `git commit` or `docker`.
5. Find one harmful command that gets past every pattern. Write down why.

Check: a no comes back to the model as a tool result, and the loop goes on. You can say why a pattern list helps but cannot catch everything.
