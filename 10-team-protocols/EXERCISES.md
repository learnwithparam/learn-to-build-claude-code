# 10 exercises: team protocols

## Exercise 1: shut a teammate down
Goal: see a teammate stop when asked.

1. Run `make 10-team-protocols`.
2. Ask the lead to spawn alice as a coder with a slow task, such as writing five files.
3. While she works, ask the lead to shut her down.
4. Type `/team` to watch her status go from `working` to `shutdown`.
5. Ask the lead to check the request with `shutdown_response`.

Check: alice said yes and stopped on her own. The tracker shows `approved`.

## Exercise 2: approve a plan
Goal: see a teammate wait for a yes.

1. Spawn a teammate and tell it to send a plan before it writes any code.
2. Watch for the `plan_approval_request` in the lead's inbox. Note its `request_id`.
3. Ask the lead to approve or reject the plan.
4. Watch what the teammate does next.

Check: the teammate did no work until the answer came. A rejected plan made it change course.

## Exercise 3: count rejections
Goal: stop a plan from being rejected forever.

1. Add a `rejections` count for each teammate.
2. Add one each time `handle_plan_review` rejects a plan from that teammate.
3. On the third rejection, approve the next plan from that teammate and add a warning to the feedback.
4. Tell the teammate in its `system` text to change its plan when it is rejected.

Check: a plan that is rejected twice still gets through on the third try, with a warning.

## Exercise 4: build a vote
Goal: make a new protocol from the same pattern.

1. Add two new message types, `vote_request` and `vote_response`.
2. Give the lead a tool that sends a `vote_request` with a new id to every teammate.
3. Give teammates a tool that answers with the same id and yes or no.
4. Keep the votes in a `vote_requests` tracker. When everyone has voted, tell the lead the result.

Check: you built a new protocol with an id, a tracker and matched answers, the same as shutdown and plan approval.
