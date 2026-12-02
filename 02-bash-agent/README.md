# 02: Bash agent

> Key idea: one tool and clear parts make a solid agent. The agent can even start a copy of itself as a helper.

## What you will learn
- How to split the agent into small parts: the tool, the loop and the prompt.
- Why a time limit and an output limit keep the agent safe from runaway commands.
- Two ways to run one file: a chat you type into, and a one-shot run for a single task.
- How a subagent works. The agent calls itself through `bash` with a new task.

## Before you start
- You finished [01: The agent loop](../01-agent-loop/README.md).
- You ran `make setup` and put your key in `.env`.

## Run it

```bash
make 02-bash-agent
```

Expect: `02 bash agent in <your folder>. Type q to quit.` Then type a task, such as `list the files here`.

Now give it one task on the command line. This is subagent mode.

```bash
uv run python 02-bash-agent/agent.py "list the Python files here and say what each one does"
```

Expect: no yellow `$` lines, only the final answer. This mode is quiet on purpose. Its output is what a parent agent reads.

## What to watch
1. The tool text tells the model how to start a subagent. Look for the `Subagent:` line in `TOOLS`.
2. Ask the chat to "use a subagent to count the lines of Python here". You see one yellow `$` line that runs `agent.py` with a task.
3. The subagent starts with an empty chat. Only its short answer comes back to the parent.

## The idea in one picture

```text
main agent (its chat: task 1, answer 1, task 2 ...)
  |
  +- bash: python agent.py "find the auth files"
       |
       subagent (a new process, an empty chat)
         +- bash: find . -name "*auth*"
         +- bash: cat src/auth.py
         +- prints: "Auth lives in src/auth.py ..."
       |
  <- the parent reads that one line as a tool result
```

A new process means a new chat. The operating system keeps the two apart for you.

## Files
| File | What it holds |
| --- | --- |
| [agent.py](./agent.py) | The tool, the loop, the chat and the subagent mode |
| [GUIDE.md](./GUIDE.md) | A slower walk through the code |
| [EXERCISES.md](./EXERCISES.md) | Three things to try |

## Where to go next
Next: [03: Tool design](../03-tool-design/README.md).

### In the real Claude Code
Claude Code has subagents too. Each one has its own context window and its own system prompt, like the copy you start here. You can write your own as Markdown files in `.claude/agents/`. You can also run one task with `claude -p "task"`, much like the one-shot mode here. Read about [subagents](https://code.claude.com/docs/en/sub-agents) in the docs.
