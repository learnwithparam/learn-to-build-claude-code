# 03: Tool design

> Key idea: the model is the agent. Your code gives it good tools, keeps it in its folder, and asks you before a risky step.

## What you will learn
- Four tools that cover most coding work: `bash`, `read_file`, `write_file` and `edit_file`.
- How to design a tool. The model sees only the name, the short text and the inputs.
- Path safety. The file tools cannot leave the work folder.
- A permission gate. The agent asks you before it runs a risky shell command.

## Before you start
- You finished [02: Bash agent](../02-bash-agent/README.md).
- You ran `make setup` and put your key in `.env`.

## Run it

```bash
make 03-tool-design
```

Expect: `03 tool design in <your folder>. Type q to quit.` Then type a task, such as `make notes.txt that lists three fruits`.

Now try a task that needs a risky command. Do it in a throwaway folder.

```text
>> delete notes.txt
```

Expect: a red line `The agent wants to run: rm notes.txt` (or a close command), then `Run this? [y/N]`. Type `n` and the agent is told `Denied by the user.`

To say yes to every risky command, set the flag. Only do this in a throwaway folder.

```bash
AGENT_AUTO_APPROVE=1 uv run python 03-tool-design/agent.py "delete notes.txt"
```

Expect: a red `Auto-approved (AGENT_AUTO_APPROVE=1):` line, then the command runs with no question.

## What to watch
1. Each tool call prints in yellow with its name and inputs. Watch the model pick `edit_file` for a small change.
2. Ask it to read `../../etc/passwd`. The tool sends back an error, not the file.
3. Ask for a risky step, such as `rm`, `git push` or `pip install`. The agent stops and asks you first.

## The idea in one picture

```text
model -> tool call
           |
           +- read_file / write_file / edit_file -> safe_path -> file
           |
           +- bash -> blocked?  -> "Error: this command is blocked."
                   -> risky?    -> ask you -> no  -> "Denied by the user."
                                           -> yes -> run
                   -> otherwise -> run
           |
         result -> model
```

A no is not a crash. It is a tool result, so the model reads it and goes on.

## Files
| File | What it holds |
| --- | --- |
| [agent.py](./agent.py) | Four tools, path safety, the permission gate and the loop |
| [GUIDE.md](./GUIDE.md) | A slower walk through the code |
| [EXERCISES.md](./EXERCISES.md) | Five things to try |

## Where to go next
Next: [04: Structured planning](../04-structured-planning/README.md).

### In the real Claude Code
Claude Code has the same kinds of tools. It runs shell commands, and it reads, writes, edits and searches files. By default it asks before it runs most shell commands or edits files, like the gate here. Permission rules and permission modes in your settings files change what it asks about. Read the [settings docs](https://code.claude.com/docs/en/settings) to set your own rules.
