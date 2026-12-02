# 09 exercises: agent teams

## Exercise 1: spawn a team of two
Goal: see two teammates work at once.

1. Run `make 09-agent-teams`.
2. Ask the lead for a team.

```text
>> spawn alice as a coder to write hello.py, and bob as a reviewer to check her work
```

3. Type `/team` a few times and watch the status of each teammate.
4. Type `/inbox` to see what they sent the lead.

Check: the `[alice]` and `[bob]` lines mix together, because both run at the same time.

## Exercise 2: follow one message
Goal: see a message go in and come out.

1. Spawn a teammate with a slow task, such as writing three files.
2. While it works, ask the lead to send it a note.
3. Before the teammate reads it, run `cat .team/inbox/alice.jsonl` in a second terminal.
4. Run the same command after the next `[alice]` line.

Check: the note is in the file at first. After the teammate reads it, the file is empty.

## Exercise 3: answer a broadcast
Goal: make every teammate reply to a broadcast.

1. Find the teammate `system` text in `_teammate_loop`.
2. Add this line: "When you get a broadcast, send 'got it' to lead."
3. Spawn two teammates with slow tasks. Then ask the lead to broadcast a note.
4. Type `/inbox`.

Check: the lead got one `got it` from each teammate that was still working.

## Exercise 4: a team dashboard
Goal: see the whole team in one view.

1. Add a `/dashboard` command to `main`.
2. For each teammate, show its name, role and status.
3. Also show how many messages wait in its inbox. Count the lines in the file, but do not clear it.

Check: one command shows the whole team, and running it does not empty any inbox.
