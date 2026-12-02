---
name: code-review
description: Review code for bugs, security holes, slow paths and code that is hard to change. Use it when the user asks for a code review, a bug hunt or an audit.
---

# Code review

Use this checklist to review code. Go through the five parts in order. Then write the review in the format below.

## The checklist

### 1. Security (most important)

Look for:
- [ ] **Injection**: user input that ends up in SQL, a shell command, HTML or a template.
- [ ] **Login**: passwords or keys written in the code, or weak login checks.
- [ ] **Access**: a user who can reach data that is not theirs.
- [ ] **Leaks**: secret data in logs or error messages.
- [ ] **Crypto**: weak or home-made code for secrets and keys.
- [ ] **Packages**: known holes in the packages the code uses.

```bash
npm audit                    # Node.js
pip-audit                    # Python
cargo audit                  # Rust
grep -rn "password\|secret\|api_key" --include="*.py" --include="*.js" .
```

### 2. Does it work?

Look for:
- [ ] **Logic**: off by one, a missing null check, an edge case left out.
- [ ] **Races**: two threads that change the same thing with no lock.
- [ ] **Leaks**: files or links that are never closed.
- [ ] **Errors**: errors that are caught and then ignored.
- [ ] **Types**: a value that turns into the wrong type with no warning.

### 3. Speed

Look for:
- [ ] **Queries in a loop**: one database call per item.
- [ ] **Memory**: big objects that are kept for no reason.
- [ ] **Blocking**: slow file or network work inside async code.
- [ ] **Slow steps**: a loop in a loop where one pass would do.
- [ ] **Repeated work**: the same slow result worked out again and again.

### 4. Is it easy to change?

Look for:
- [ ] **Names**: clear and the same style all through.
- [ ] **Size**: long functions, or `if` blocks nested deep.
- [ ] **Copies**: the same block pasted in more than one place.
- [ ] **Dead code**: imports or branches that never run.
- [ ] **Comments**: out of date, or missing where the code is hard to follow.

### 5. Tests

Look for:
- [ ] **Main paths**: the key paths have tests.
- [ ] **Edge cases**: empty, null and limit values.
- [ ] **Fakes**: outside services are swapped for fakes.
- [ ] **Checks**: each test checks something clear.

## How to write the review

```markdown
## Code review: [file or part]

### Summary
[One or two sentences]

### Must fix
1. **[Issue]** (line X): [what is wrong]
   - Impact: [what could go wrong]
   - Fix: [how to fix it]

### Could be better
1. **[Idea]** (line X): [what to change]

### Done well
- [what is good]

### Verdict
[ ] Ready to merge
[ ] Needs small changes
[ ] Needs big changes
```

## Patterns to flag

### Python

```python
# Bad: SQL injection
cursor.execute(f"SELECT * FROM users WHERE id = {user_id}")
# Good:
cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))

# Bad: shell injection
os.system(f"ls {user_input}")
# Good:
subprocess.run(["ls", user_input], check=True)

# Bad: the default list is shared by every call
def append(item, items=[]):
    ...
# Good:
def append(item, items=None):
    if items is None:
        items = []
```

### JavaScript and TypeScript

```javascript
// Bad: eval runs any code the user sends
eval(userCode)
// Good: never pass user input to eval

// Bad: callbacks nested deep
getData(x => process(x, y => save(y, z => done(z))))
// Good:
const data = await getData();
const processed = await process(data);
await save(processed);
```

## Handy commands

```bash
git diff HEAD~5 --stat
git log --oneline -10
grep -rn "TODO\|FIXME\|HACK\|XXX" .
pip install radon && radon cc . -a
npm outdated
pip list --outdated
```

## Steps

1. **Learn the goal**: read the pull request and the issues it links.
2. **Run it**: build it, run the tests, and try it if you can.
3. **Read from the top**: start where the program starts.
4. **Check the tests**: are the changes tested, and do the tests pass?
5. **Scan it**: run the tools above.
6. **Read it closely**: go through the checklist.
7. **Write it up**: be clear, give a fix, and be kind.
