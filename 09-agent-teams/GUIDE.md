# 09 guide: agent teams

## From helpers to teammates
In module 05, a subagent got one task, did it, and gave back a short answer. Then it was gone. You could not send it a second note, and it could not talk to anyone else.

```text
Subagent (05):  start -> work -> answer -> gone
Teammate (09):  spawn -> work -> idle -> spawn again -> work -> idle
```

A teammate has a name and a role. It runs its own loop in its own thread. The lead can send it notes while it works. It can send notes back.

## The inbox
Each agent has one file in `.team/inbox/`, such as `alice.jsonl`. Each line in the file is one message, written as JSON. This is what `.jsonl` means.

```python
def send(self, sender, to, content, msg_type="message", extra=None):
    msg = {"type": msg_type, "from": sender, "content": content, "timestamp": time.time(), **(extra or {})}
    with self.lock:
        self.dir.mkdir(parents=True, exist_ok=True)
        with open(self.dir / f"{to}.jsonl", "a") as inbox:
            inbox.write(json.dumps(msg) + "\n")

def read_inbox(self, name):
    path = self.dir / f"{name}.jsonl"
    with self.lock:
        if not path.exists():
            return []
        lines = path.read_text().splitlines()
        path.write_text("")
    return [json.loads(line) for line in lines if line.strip()]
```

Senders add a line to the end. The owner reads all the lines and clears the file. So each message is read once.

There is one catch. Many threads touch the same files. Say alice adds a line after the lead reads the file but before it clears it. That line would be lost.

The `lock` stops this. Only one thread can be inside a `with self.lock:` block at a time.

`broadcast` sends one message to every teammate but the sender.

## The team list
`TeammateManager` keeps the team in `.team/config.json`. Each member has a name, a role and a status.

| Status | Meaning |
| --- | --- |
| `working` | Its loop is running in a thread |
| `idle` | Its loop has ended. The lead can spawn it again with a new task |

`spawn` adds the member, sets it to `working`, and starts a thread. It refuses a name that is still working.

When the program starts, it reads the old list from the file. Any member still marked `working` is set to `idle`. Its thread died with the last run, so it can not be working now.

## The teammate loop
Here is the loop each teammate runs. It is the loop from module 01 with two changes.

```python
for _ in range(MAX_STEPS):
    for msg in BUS.read_inbox(name):
        messages.append({"role": "user", "content": json.dumps(msg)})
    reply = llm.chat(messages=messages, tools=TEAMMATE_TOOLS)
    messages.append(reply.message)
    if not reply.tool_calls:
        break
    for call in reply.tool_calls:
        output = run_tool(handlers, call)
        messages.append(llm.tool_result(call, output))
```

1. Before each model call, it reads its inbox. New notes go into its chat as user messages.
2. It runs at most `MAX_STEPS` times. A teammate runs with no person watching. A model that keeps asking for tools would loop forever and spend money. The limit is the brake.

When the loop ends, the status goes back to `idle`. If the model call fails, the thread prints why and goes idle too.

## The lead
The lead runs the normal loop with nine tools. Four of them are the file and shell tools from module 03. The other five are for the team.

| Tool | What it does |
| --- | --- |
| `spawn_teammate` | Start a teammate with a name, a role and a task |
| `list_teammates` | Show the team list |
| `send_message` | Add a message to one inbox |
| `read_inbox` | Read and clear the lead's inbox |
| `broadcast` | Send one message to the whole team |

Before each model call, the lead also checks its own inbox. Any news goes into its chat inside an `<inbox>` tag.

## A typical run

```text
You: build a small web page and test it

Lead:  spawn_teammate("alice", "coder", "write index.html")
Lead:  spawn_teammate("bob", "tester", "wait for alice, then check index.html")
alice: writes index.html, sends "done" to bob and to lead
bob:   reads his inbox, checks the page, sends "looks good" to lead
Lead:  reads its inbox and tells you the result
```

## Why files?
| Choice | Trouble |
| --- | --- |
| Shared Python objects | Hard to see, and easy to get wrong across threads |
| A database | One more thing to install |
| Network sockets | A lot of setup |
| Inbox files | Easy to read with `cat .team/inbox/alice.jsonl` |

[Back to README](./README.md) | [Next guide: team protocols](../10-team-protocols/GUIDE.md)
