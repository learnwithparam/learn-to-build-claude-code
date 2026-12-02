# 10 guide: team protocols

## The problem
In module 09, teammates work on their own. Two things go wrong.
- You want a teammate to stop, but it is in the middle of a task. Killing the thread could leave a file half written.
- A teammate is about to make a big change. You want to see its plan first.

The lead needs a way to ask and wait for an answer. A plain message is not enough. If two requests are open at once, which answer goes with which request?

## The fix: a request id
Each request gets a short random id. The answer must carry the same id. The lead keeps a small table, called a tracker, of every open request.

```python
shutdown_requests = {}  # {request_id: {"target": name, "status": "pending"}}
plan_requests = {}      # {request_id: {"from": name, "plan": text, "status": "pending"}}
_tracker_lock = threading.Lock()
```

Each request moves through a few states. It starts as `pending`. Then it becomes `approved` or `rejected`. A fixed set of states with fixed moves is called a state machine.

The lead thread and the teammate threads all touch these tables. `_tracker_lock` lets only one thread change them at a time.

## Shutdown
The lead asks. The teammate decides.

```text
lead:   shutdown_request("alice")
          -> new id "abc", tracker says pending
          -> message in alice's inbox
alice:  reads it at the start of her next step
alice:  shutdown_response(request_id="abc", approve=true, reason="done")
          -> tracker says approved
          -> message in the lead's inbox
alice:  her loop ends, status is shutdown
```

Here is the lead side.

```python
def handle_shutdown_request(teammate):
    if TEAM.status_of(teammate) != "working":
        return f"'{teammate}' is not running, so there is nothing to stop."
    request_id = new_request_id()
    with _tracker_lock:
        shutdown_requests[request_id] = {"target": teammate, "status": "pending"}
    BUS.send("lead", teammate, "Please finish up and shut down.", "shutdown_request", {"request_id": request_id})
```

An idle teammate has no loop running. Nobody would ever read the request, so the lead does not send it.

On the teammate side, `answer_shutdown` checks that the id is real and that the request was for this teammate. Then it sets the state and tells the lead. If the answer is yes, the teammate loop ends after that step.

The lead's `shutdown_response` tool reads the tracker. It shows the state of one request by its id.

## Plan approval
This one goes the other way. The teammate asks, and the lead decides.

```python
def submit_plan(sender, plan):
    request_id = new_request_id()
    with _tracker_lock:
        plan_requests[request_id] = {"from": sender, "plan": plan, "status": "pending"}
    BUS.send(sender, "lead", plan, "plan_approval_request", {"request_id": request_id})
    other_messages = []
    deadline = time.monotonic() + PLAN_WAIT_SECONDS
    while time.monotonic() < deadline:
        for msg in BUS.read_inbox(sender):
            if msg["type"] == "plan_approval_response" and msg.get("request_id") == request_id:
                return json.dumps({"answer": msg, "other_messages": other_messages})
            other_messages.append(msg)
        time.sleep(0.2)
```

The teammate's `plan_approval` tool does not return at once. It checks the inbox again and again for an answer with its own id. Other mail that comes in meanwhile is kept and handed back with the answer, so nothing is lost. If the lead does not answer in time, the tool says so and the teammate goes on.

On the lead side, `handle_plan_review` finds the request by id, sets `approved` or `rejected`, and sends the answer with the same id. A wrong id gets an error.

## One pattern, two jobs

| Step | Shutdown | Plan |
| --- | --- | --- |
| Who asks | The lead | A teammate |
| Who answers | The teammate | The lead |
| Tracker | `shutdown_requests` | `plan_requests` |
| States | pending, approved, rejected | pending, approved, rejected |

Make an id, write it down, send it, and match the answer by it. You can build new protocols the same way. Exercise 4 asks you to build a vote.

## The one-task run
With a task on the command line, the lead does not stop after its first answer. It waits while any teammate thread is alive. Each time mail lands in its inbox, it runs its loop again. So a plan that arrives late still gets a review.

[Previous guide: agent teams](../09-agent-teams/GUIDE.md) | [Back to README](./README.md) | [Next guide: autonomous agents](../11-autonomous-agents/GUIDE.md)
