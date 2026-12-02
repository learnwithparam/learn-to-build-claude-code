# 09: Agent teams

> Key idea: teammates are agents with names. Each one runs its own loop, and they talk through inboxes.

## What you will learn
- How a lead agent starts named teammates that keep their own chat.
- How a file inbox works. Senders add a line. The owner reads it and clears it.
- How `TeammateManager` keeps track of who is on the team.
- How `MessageBus` carries messages between agents.
- Why each teammate loop needs a step limit.

## Before you start
- You did [08: Background tasks](../08-background-tasks/README.md). There, work ran in a thread and sent back a note.
- You ran `make setup` and put your key in `.env`.

## Run it

```bash
make 09-agent-teams
```

Expect: `09 agent teams in <your folder>. Type /team, /inbox, or q to quit.` Then ask for a team, such as `spawn alice to write hello.py and tell me when she is done`.

Type `/team` to see each teammate and what it is doing.

Expect: `Team: default` and one line per teammate, such as `alice (coder): working`.

Type `/inbox` to read the messages sent to the lead.

Expect: a JSON list of messages, or `[]` when the inbox is empty.

You can also pass one task. The lead waits for its team, reads their messages, and then stops.

```bash
uv run python 09-agent-teams/agent.py "spawn alice to write done.txt that says READY"
```

Expect: yellow `>` lines from the lead, lines such as `[alice] write_file: ...` from the teammate, then the team list.

## What to watch
1. Each teammate prints its own lines with its name in front. They run at the same time as the lead.
2. Look in `.team/inbox/`. Each agent has one file. A message stays there until the owner reads it.
3. Look in `.team/config.json`. It lists each teammate with its role and status.
4. A teammate stops when its model has nothing more to do, or after 30 steps.

## The idea in one picture

```text
lead --spawn--> alice (own loop, own chat)
lead --spawn--> bob   (own loop, own chat)

send_message("alice", ...)  -> add a line to .team/inbox/alice.jsonl
alice reads her inbox       -> gets every line, file is cleared
```

## What changed from 08

| Part | 08 | 09 |
| --- | --- | --- |
| Agents | One agent with helper threads | A lead and named teammates |
| Talk | A note queue back to the agent | An inbox file for each agent |
| Life | Start, run, report | Spawn, work, idle, spawn again |
| Name | No name | A name and a role, such as alice the coder |

The message types are `message` (to one agent) and `broadcast` (to the whole team). Module 10 adds more types for its protocols.

## Files
| File | What it holds |
| --- | --- |
| [agent.py](./agent.py) | The lead loop, `MessageBus`, `TeammateManager` and the teammate loop |
| [GUIDE.md](./GUIDE.md) | A slower walk through the code |
| [EXERCISES.md](./EXERCISES.md) | Four things to try |

## Where to go next
Next: [10: Team protocols](../10-team-protocols/README.md).

### In the real Claude Code
Claude Code can hand work to subagents. Each subagent has its own context window and its own system prompt. You can write your own as Markdown files in `.claude/agents/`. Read the [Claude Code docs](https://code.claude.com/docs) to see how it runs more than one agent.
