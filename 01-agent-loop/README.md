# 01: The agent loop

> Key idea: a coding agent is a loop. The model asks for a tool, your code runs it, and the result goes back.

## What you will learn
- The agent loop, the pattern under every coding agent.
- Why one tool, `bash`, is enough to get real work done.
- Who decides when to stop. The model does, not your code.

## Before you start
- You ran `make setup` and put your key in `.env`.

## Run it

```bash
make 01-agent-loop
```

Expect: `01 agent loop in <your folder>. Type q to quit.` Then type a task, such as `list the files here`.

You can also pass one task and let it finish on its own.

```bash
uv run python 01-agent-loop/agent.py "make hello.txt that says hi"
```

Expect: one or more yellow `$` lines, then a short answer.

## What to watch
1. The loop. The agent keeps calling `bash` until it has an answer.
2. The model picks the commands. You never tell it which one to run.
3. One tool reaches everything. Files, search and programs all go through the shell.

## The idea in one picture

```text
you -> model -> [bash -> result]* -> answer
                  ^____________|
```

The star means "repeat until done". That is the whole trick.

## Files
| File | What it holds |
| --- | --- |
| [agent.py](./agent.py) | The tool, the loop and a small prompt for you to type into |
| [GUIDE.md](./GUIDE.md) | A slower walk through the code |
| [EXERCISES.md](./EXERCISES.md) | Three things to try |

## Where to go next
Next: [02: Bash agent](../02-bash-agent/README.md).

### In the real Claude Code
Claude Code runs the same kind of loop. It has a Bash tool too, next to tools that read, write and search files. It also asks you before it runs most shell commands. You can change that with its permission settings. Read the [Claude Code docs](https://code.claude.com/docs) to see the full tool list.
