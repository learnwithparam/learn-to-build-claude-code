# 10: Team protocols

> Key idea: one pattern, two jobs. Send a request with an id, keep track of it, and match the answer by the same id.

## What you will learn
- The shutdown protocol. The lead asks a teammate to stop, and the teammate says yes or no.
- The plan protocol. A teammate sends a plan, and waits until the lead approves or rejects it.
- How a request id ties each answer to its request.
- How a small table of states (`pending`, `approved`, `rejected`) tracks each request.

## Before you start
- You did [09: Agent teams](../09-agent-teams/README.md). You know how inboxes and teammates work.
- You ran `make setup` and put your key in `.env`.

## Run it

```bash
make 10-team-protocols
```

Expect: `10 team protocols in <your folder>. Type /team, /inbox, or q to quit.` Then try `spawn alice to plan and then write hello.py`.

When alice sends a plan, it lands in the lead's inbox. Ask the lead to approve it.

Expect: a yellow `> plan_approval: Plan approved for 'alice'` line, then `[alice]` lines as she does the work.

To stop a teammate, ask the lead to shut it down while it works.

Expect: `> shutdown_request: Shutdown request <id> sent to 'alice' (status: pending)`. Once she says yes, `/team` shows a line such as `alice (coder): shutdown`.

You can also pass one task. The lead keeps going until the team is done.

```bash
uv run python 10-team-protocols/agent.py "spawn alice to write done.txt that says READY"
```

Expect: yellow `>` lines from the lead, `[alice]` lines from the teammate, then the team list.

## What to watch
1. Each request gets a short id, such as `a1b2c3d4`. The answer carries the same id.
2. A plan waits. The teammate does nothing else until the lead answers, or two minutes pass.
3. A shutdown is a question, not an order. The teammate can say no and keep working.

## The idea in one picture

```text
Shutdown:
  lead  --shutdown_request  {request_id: "abc"}--> alice
  lead <--shutdown_response {request_id: "abc", approve: true}-- alice
  shutdown_requests["abc"] = {"target": "alice", "status": "approved"}

Plan:
  alice --plan_approval_request  {request_id: "xyz", plan: "..."}--> lead
  alice <--plan_approval_response {request_id: "xyz", approve: true}-- lead
  plan_requests["xyz"] = {"from": "alice", "status": "approved"}
```

## What changed from 09

| Part | 09 | 10 |
| --- | --- | --- |
| Stopping | A teammate stops when its task ends | The lead can ask it to stop early |
| Planning | Teammates act at once | A teammate can wait for a yes on its plan |
| Talk | Plain messages | Requests and answers tied by an id |
| Lead tools | 9 | 12, adding `shutdown_request`, `shutdown_response` and `plan_approval` |

## Files
| File | What it holds |
| --- | --- |
| [agent.py](./agent.py) | The team from 09, plus both protocols and their trackers |
| [GUIDE.md](./GUIDE.md) | A slower walk through the code |
| [EXERCISES.md](./EXERCISES.md) | Four things to try |

## Where to go next
Next: [11: Autonomous agents](../11-autonomous-agents/README.md).

### In the real Claude Code
Claude Code asks you before it runs most shell commands or edits files. That is the same idea as plan approval. The work waits for a yes. Permission rules and modes in the settings files change when it asks. Read the [settings docs](https://code.claude.com/docs/en/settings) and the [Claude Code docs](https://code.claude.com/docs) for more.
