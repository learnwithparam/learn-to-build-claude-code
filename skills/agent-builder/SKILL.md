---
name: agent-builder
description: Design and build an AI agent for any job. Use it when someone asks to make an agent or wants to know how agents work inside.
---

# Agent builder

Use this skill to plan and build an agent. It can be for code, support, research or any other job.

## The core idea

> The model already knows how to act. Your code gives it the chance.

An agent is a loop. Each turn, the model sees the chat and the tools. It picks one of two moves.

```
LOOP:
  the model sees the chat and the tools
  it asks for a tool, or it answers
  tool:   your code runs it, adds the result, and loops
  answer: the loop ends and the user gets the text
```

The loop is small. The smart part is the model.

## The three parts

### 1. Tools: what can it do?

A tool is one small action. It can search, read, write, send or ask.

Start with three to five tools. Add one more only when the agent keeps failing for lack of it.

### 2. Knowledge: what does it know?

This is the know-how for one field. Think of rules, steps, good habits and data shapes.

Keep it close at hand, not in every prompt. Load it when the task needs it.

### 3. Context: what has happened?

The context is the chat so far. It ties each step to the last one.

Guard it well. Send noisy side jobs to a child agent. Cut long tool output short.

## Plan before you build

Answer these first:

- **Goal**: what should the agent get done?
- **Field**: where does it work? Support, research, ops or art?
- **Tools**: which three to five actions does it need?
- **Knowledge**: what must it know, and when?
- **Trust**: which calls can you leave to the model?

Trust the model. Do not write out every step for it. Give it tools and let it think.

## Grow it one step at a time

Add a part only when real use shows the need.

| Level | What to add | When to add it |
|-------|-------------|----------------|
| Basic | 3 to 5 tools | Always start here |
| Planning | A to-do list | Long tasks lose their way |
| Subagents | Child agents with their own chat | Side work fills the main chat |
| Skills | Know-how loaded on demand | The job needs a field's know-how |

Many agents never need more than a to-do list.

## The same loop in every field

| Field | Tools |
|-------|-------|
| Business | CRM lookup, email, calendar, sign-off |
| Research | Database search, reading papers, citations |
| Ops | Alerts, tickets, messages, hand-off to a person |
| Creative | Make, edit, share and review drafts |

Only the tools change. The loop stays the same.

## Mistakes to avoid

| Mistake | What goes wrong | Do this instead |
|---------|-----------------|-----------------|
| Building too much too soon | Hard to change | Start small |
| Too many tools | The model picks the wrong one | Start with 3 to 5 |
| Fixed steps | The agent cannot adapt | Let the model choose |
| All the know-how in the prompt | The chat fills up | Load it on demand |
| Checking every move | You fight the model | Trust it, then test |

## Files in this skill

Read these for more:

- `references/agent-philosophy.md` explains why the loop works.
- `references/minimal-agent.py` is a full agent with three tools.
- `references/tool-templates.py` has tool definitions you can copy.
- `references/subagent-pattern.py` shows a child agent with a fresh chat.
- `scripts/init_agent.py` makes a new agent project. Run `python scripts/init_agent.py my-agent`.

All of them call the model through `llm.chat` from this repo's `llm.py`.

## The right question

Do not ask how to make the system do a task. Ask what the model needs to do it.

Good agent code looks dull. It is a short loop, clear tools and a clean chat.
