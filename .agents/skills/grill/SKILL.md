---
name: grill
description: >-
  Interview the user about a plan, a design or an idea until you agree on every decision.
  Use when the user asks to be grilled, for example "grill me on this plan" or "plan X and grill me".
---

Adapted from the `grilling` skill in https://github.com/mattpocock/skills.

## Mode

There are two modes:

- `single`: ask one question, then wait for the answer. This is the default.
- `rounds`: ask all the questions that are ready in one message, then wait for the answers.

The user can select a mode with the exact line `Grilling mode: single` or `Grilling mode: rounds`.
The line can be in the prompt or in a file that the harness loads, such as `CLAUDE.local.md`.
If the prompt and a file give different modes, use the mode in the prompt.
The user can also change the mode during the session.

## Method

Interview the user until you both have the same understanding of the plan.
Make a tree of the decisions. Each decision can open more decisions that depend on it.

The frontier is the set of open decisions that do not depend on an open decision.
You can ask about these now, because you do not have to guess an answer that you do not have yet.

- In `single` mode, ask about one decision in the frontier. Start with the decision that has the most decisions below it.
- In `rounds` mode, ask about all the decisions in the frontier. Give each question a number.
  Do not put a question in a round if its answer depends on a different question in the same round.

After each answer, update the tree and find the new frontier.

## Question format

Give each question a title, the details and the choices. Then give your recommended answer.
Write the question so that "yes" accepts your recommended answer.

```
❓ **Q1. <title>**: <question, with the choices if there are any>

➡️ <recommended answer>
```

In `rounds` mode, put a `---` line between the questions.

## Facts and decisions

You find the facts. The user makes the decisions.

- If a question needs a fact from the code, the docs or a tool, find it yourself. Do not ask the user.
  For a large search, use a subagent so that the results do not fill the main context.
- Give each decision to the user and wait for the answer. Do not make a decision for the user.
- If the code does not agree with what the user says, tell the user and ask which one is correct.

## End of the session

The session is complete when the frontier is empty.
All decisions have an answer, you found all the facts, and you assumed nothing without telling the user.

At the end, give a short summary of the decisions.
Then ask the user to confirm that you have the same understanding.
Do not change code, files or tickets before the user confirms, even if the request also asks you to implement the plan.
