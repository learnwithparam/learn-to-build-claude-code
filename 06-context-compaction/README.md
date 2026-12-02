# 06: Context compaction

> Key idea: the agent can forget on purpose. It drops old details, keeps a summary, and goes on working.

## What you will learn
- Why a long chat stops working. The model can only read so much at once.
- Three layers that keep the chat small: `micro_compact`, `auto_compact` and the `compact` tool.
- Why the agent saves the full chat to disk before it throws it away.

## Before you start
- You ran `make setup` and put your key in `.env`.
- You have read [05: Subagents and skills](../05-subagents-and-skills/README.md).

## Run it

```bash
make 06-context-compaction
```

Expect: `06 context compaction in <your folder>. Type q to quit.` Then type a task, such as `read every README here and sum them up`.

You can also pass one task and let it finish on its own.

```bash
uv run python 06-context-compaction/agent.py "make notes.txt that lists the files here"
```

Expect: yellow `> bash:` or `> write_file:` lines, then a short answer.

The chat must pass 50,000 tokens before the summary kicks in. To see it sooner, set `THRESHOLD = 2000` in `agent.py` and give it a task that reads many files.

Expect: `[auto_compact triggered]`, then `[transcript saved: .../.transcripts/transcript_<number>.jsonl]`.

## What to watch
1. Old tool results shrink. After a few tool calls, older long results turn into `[Previous: used read_file]`.
2. The size check. When the chat gets too big, the agent saves it and starts again from a summary.
3. The `compact` tool. Ask the agent to compact the chat, and it calls this tool itself.
4. The `.transcripts/` folder. Every full chat lands there before it is cut.

## The idea in one picture

```text
before each model call:
  layer 1  micro_compact   old tool results -> "[Previous: used bash]"
  layer 2  too big?        save chat -> summary -> chat = [system, summary]
after the tools run:
  layer 3  compact tool    same as layer 2, but the model asks for it
```

## Files
| File | What it holds |
| --- | --- |
| [agent.py](./agent.py) | Five tools, the three layers and the loop |
| [GUIDE.md](./GUIDE.md) | A slower walk through the code |
| [EXERCISES.md](./EXERCISES.md) | Four things to try |

## Where to go next
Next: [07: Task system](../07-task-system/README.md).

### In the real Claude Code
Claude Code has the same problem, and a fix much like this one. Type `/compact` and it sums up the chat to free room. It also compacts on its own when the context window gets full. Your `CLAUDE.md` file is read at the start of every session, so rules you keep there do not depend on any summary. See the [memory docs](https://code.claude.com/docs/en/memory).
