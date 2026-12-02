# 05 guide: subagents and skills

This module adds two ideas. Part 1 is in `subagent.py`. Part 2 is in `agent.py`, which holds all of part 1 too.

## Part 1: subagents

### The problem: a noisy chat
Say you ask the agent to find the login code and then change it. First it reads many files. Each file goes into the chat as a tool result.

```text
main chat:
  read src/app.py      -> 500 lines
  read src/db.py       -> 300 lines
  ... 15 more files ...
  now change the login code: "Where was it again?"
```

By the time it starts the real work, the chat is full of text it no longer needs.

### The fix: a helper with its own chat
A subagent is a second agent loop with a fresh chat. The main agent starts one with the `Task` tool. The subagent does the reading in its own chat. Only its last answer, a short summary, comes back.

```text
main chat:
  Task(explore, "find the login code")  -> "It is in src/auth.py, in login()."
  now change the login code, with a clean chat
```

### Agent types
`AGENT_TYPES` lists the kinds of subagent. Each kind has its own short prompt and its own tools.

| Type | Tools | Job |
| --- | --- | --- |
| `explore` | `bash`, `read_file` | Read and search. Never change files. |
| `code` | `bash`, `read_file`, `write_file`, `edit_file` | Make a change. |
| `plan` | `bash`, `read_file` | Write a numbered plan. Never change files. |

No subagent gets `Task`, so a subagent cannot start another one. No subagent gets `TodoWrite` either. The to-do list belongs to the main agent.

### How run_task works
`run_task` is the same loop as before, with three changes.

```python
messages = [
    {"role": "system", "content": f"You are a {agent_type} subagent ..."},
    {"role": "user", "content": prompt},
]
for _ in range(MAX_SUBAGENT_TURNS):
    reply = llm.chat(messages=messages, tools=tools)
    messages.append(reply.message)
    if not reply.tool_calls:
        return reply.text
    for call in reply.tool_calls:
        messages.append(llm.tool_result(call, run_tool(call, kind["tools"])))
```

1. The message list is new. It holds a system prompt and the job, and nothing from the main chat.
2. The model sees only the tools for its type. `run_tool` also checks the name, so a call to a tool outside the list gets an error.
3. The loop stops after `MAX_SUBAGENT_TURNS` rounds, so a stuck subagent cannot run forever.

The return value of `run_task` is the tool result the main agent sees. Everything else in the subagent chat is thrown away.

Since the subagent sees none of the main chat, the main agent must put all it needs in `prompt`. That is why the `Task` tool text says so.

## Part 2: skills

### The problem: know-how
Tools let the model act. But some jobs need know-how too. A good code review follows a checklist. A PDF job needs to know which program to run.

You could put all of this in the system prompt. Then every request would carry every skill, even when the task needs none of them.

### The fix: a skill file
A skill is a folder with a `SKILL.md` file. The file starts with a short header between two `---` lines. Then comes the body.

```markdown
---
name: code-review
description: Review code for bugs and risks. Use when asked to review code.
---

# Code review
1. Read the change.
2. ...
```

To teach the agent a new kind of job, you write a file. There is no training.

### Three layers
The agent loads a skill a bit at a time.

| Layer | What | When the model sees it |
| --- | --- | --- |
| 1 | `name` and `description` | Always. They sit in the system prompt and in the `Skill` tool text. |
| 2 | The body of `SKILL.md` | Only after the model calls `Skill` |
| 3 | Files in `scripts/`, `references/` or `assets/` | Only if the model reads or runs them |

So ten skills cost ten short lines up front. The long text comes in only for the one skill in use.

### The SkillLoader
`SkillLoader` reads each `skills/<name>/SKILL.md` once, at start. It finds the `skills` folder from the place `agent.py` lives, not from the folder you run it in. `parse_skill_md` reads `name` and `description` from the header and keeps the rest as the body. A description may run over more than one line.

### Why the skill goes in a tool result
`run_skill` sends the skill text back as a tool result. It does not change the system prompt.

```python
def run_skill(skill: str) -> str:
    content = SKILLS.get_skill_content(skill)
    ...
    return f'<skill-loaded name="{skill}">\n{content}\n</skill-loaded>...'
```

The model provider can keep the start of a chat in a cache. A cache is a saved copy it can reuse, which costs less and runs faster. That only works while the start of the chat stays the same. If you put the skill in the system prompt, the start would change and the cache would miss. A tool result goes at the end, so the start stays the same.

The rule to take away: treat the chat as a log you add to, not a page you edit.

## Where this leaves the agent
| Module | What it added |
| --- | --- |
| 01 | The loop |
| 02 | Bash and some structure |
| 03 | Four tools that cover most jobs |
| 04 | A visible plan |
| 05 | Helpers with a clean chat, and know-how on demand |

[Back to README](./README.md) | [Previous guide: structured planning](../04-structured-planning/GUIDE.md)
