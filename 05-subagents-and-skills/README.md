# 05: Subagents and skills

> Key idea: a subagent keeps the main chat clean. A skill gives the model know-how only when it needs it.

## What you will learn
- Why one long chat gets full of noise on a big job.
- How a subagent runs its own loop with a fresh chat, and hands back only a summary.
- How each kind of subagent gets only the tools it needs.
- How a skill file teaches the model a kind of job, with no training.
- Why the skill text goes in a tool result and not in the system prompt.

## Before you start
- You ran [04: Structured planning](../04-structured-planning/README.md) and know `TodoWrite`.

## This module has two files
This module adds two ideas, so it comes in two steps. Read them in order.

| File | Part | What it adds | Tools |
| --- | --- | --- | --- |
| [subagent.py](./subagent.py) | 1 | The `Task` tool, which starts a subagent | 6 |
| [agent.py](./agent.py) | 2 | Part 1 plus the `Skill` tool, which loads a skill | 7 |

`make 05-subagents-and-skills` runs `agent.py`, the full version.

## Run it
Part 1, subagents only:

```bash
uv run python 05-subagents-and-skills/subagent.py
```

Expect: `05 subagents in <your folder>. Agent types: explore, code, plan. Type q to quit.`

Part 2, subagents and skills:

```bash
make 05-subagents-and-skills
```

Expect: `05 subagents and skills in <your folder>. Type q to quit.` Then a line that starts with `Skills:` and names the skills it found.

You can also pass one task to either file.

```bash
uv run python 05-subagents-and-skills/subagent.py "use an explore subagent to list the files here"
uv run python 05-subagents-and-skills/agent.py "load the code-review skill and list its steps"
```

Expect: a yellow `> Task` or `> Skill` line. A subagent shows its own purple lines, such as `[explore] > bash`. Then you get a short answer.

## What to watch
1. A subagent starts with only two messages: its own system prompt and the job. It never sees your chat.
2. The parent gets back one tool result: the summary. All the files the subagent read stay out of the main chat.
3. An `explore` or `plan` subagent has no write tools. If it asks for one anyway, it gets an error.
4. When a task matches a skill, the model calls `Skill` first. The skill text comes back as a tool result.

## The idea in one picture

```text
main chat:  task -> Task(explore, "find the login code") -> "It is in src/auth.py" -> ...
                       |
subagent:   fresh chat -> bash -> read_file -> bash -> summary

main chat:  task -> Skill("code-review") -> <skill text> -> follows the steps -> ...
```

## The skills
`agent.py` reads every `skills/<name>/SKILL.md` in this repo. It finds that folder from where the file lives, so it works from any folder. These skills ship with the repo.

| Skill | What it is for |
| --- | --- |
| [agent-builder](../skills/agent-builder/SKILL.md) | Building AI agents |
| [code-review](../skills/code-review/SKILL.md) | A step by step code review |
| [mcp-builder](../skills/mcp-builder/SKILL.md) | Building MCP servers |
| [pdf](../skills/pdf/SKILL.md) | Working with PDF files |

## Files
| File | What it holds |
| --- | --- |
| [subagent.py](./subagent.py) | Part 1: `AGENT_TYPES`, the `Task` tool and `run_task` |
| [agent.py](./agent.py) | Part 2: all of part 1, plus `SkillLoader` and the `Skill` tool |
| [GUIDE.md](./GUIDE.md) | A slower walk through both parts |
| [EXERCISES.md](./EXERCISES.md) | Four things to try |

## Where to go next
Next: [06: Context compaction](../06-context-compaction/README.md).

### In the real Claude Code
Claude Code has subagents too. Each one has its own context window and its own system prompt, and you can define your own as Markdown files in `.claude/agents/`. Skills there are folders with a `SKILL.md` file, kept in `.claude/skills/`. Claude loads a skill only when its job comes up. See the docs on [subagents](https://code.claude.com/docs/en/sub-agents) and [skills](https://code.claude.com/docs/en/skills).
