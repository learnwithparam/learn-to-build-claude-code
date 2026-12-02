# Why agents work

> The model already knows how to act. Your code gives it the chance.

## The main point

Take away every framework and every library. What is left?

A loop, a model, and a chance to act.

The agent is not the code. The agent is the model. It learned from a huge amount of human work. It has seen how people solve problems, use tools and make plans. The code only lets it act on what it knows.

## Why this matters

Many agents fail from too much code, not too little. They box the model in. They spell out each step. They doubt the very skill they want to use.

Your job is not to teach the model to think. Your job is to give it a way to act.

## The three parts

### 1. Tools

Tools answer one question: what can the agent do?

Tools are the model's hands. With no tools, the model can only talk. With tools, it can change things.

**How to design them**: make each tool small, clear and well named. The model must know what a tool does. It does not need to be told the order to use them in.

**A common mistake**: too many tools. The model gets lost or picks the wrong one. Start with three to five. Add more only when the agent keeps failing for lack of one.

### 2. Knowledge

Knowledge answers a second question: what does the agent know?

This is know-how for one field. A support agent needs the company rules. A research agent needs to know how to check a source. A writing agent needs the style guide.

**How to design it**: load it when the task needs it, not up front. The model does not need to know it all at once. Show it a little at a time, and the chat keeps room for what counts.

**A common mistake**: putting all the know-how in the system prompt. It wastes room, it mixes up the model, and each turn costs more.

### 3. Context

Context is the memory of the chat. It holds what was said, what was tried and what was learned.

**How to design it**: guard it. Send noisy side jobs elsewhere. Cut tool output that is too long. Sum up the chat when it grows.

**A common mistake**: letting the chat grow with no limit. It fills with failed tries and long output. In the end the model cannot find what matters.

## The pattern under every agent

Every good agent runs the same loop, in any field.

```
LOOP:
  the model sees the chat and the tools
  it asks for a tool, or it answers
  tool:   your code runs it, adds the result, and loops
  answer: the loop ends
```

This is the real design, not a sketch of it. The rest makes it faster or safer.

## Design for the model

### Trust the model

This is the most important rule. Trust the model.

Do not try to plan for every odd case. Do not build big decision trees. Do not fix the order of steps.

Your if-else rules will miss odd cases. The model can think its way through them.

### Limits help

Limits do not hold an agent back. They keep it on track.

A to-do list that allows one task in progress keeps it on one thing. A child agent that can only read cannot break files. A limit of 100 words makes it get to the point.

Good limits keep the model from getting lost. They do not tell it each move.

### Grow it step by step

Do not build it all at once.

```
Level 0: model + one tool
Level 1: model + 3 to 5 tools
Level 2: model + tools + a to-do list
Level 3: model + tools + to-do list + child agents
Level 4: model + tools + to-do list + child agents + skills
```

Start at the lowest level that might work. Move up when real use shows the need. Many agents stop at level 2.

## A new way to think

**From**: "How do I make the system do X?"
**To**: "How do I let the model do X?"

**From**: "What should happen when the user says Y?"
**To**: "Which tools would help with Y?"

**From**: "What are the steps for this task?"
**To**: "What does the model need to find the steps?"

Good agent code looks dull. It is a short loop, clear tools and a clean chat. The smart part is the model.

## In short

The agent is the model. The code is the loop.

Give it clear tools. Load know-how when it is needed. Keep the chat clean. Then trust the model with the rest.
