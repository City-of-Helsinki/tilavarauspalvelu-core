---
name: watch-pr
description: Watch a pull request, or all of the user's open pull requests, until each one is ready for review. Fix failed CI checks, answer comments, and rebase onto the base branch as they come in.
disable-model-invocation: true
argument-hint: <PR number or URL, or "all">
---

The user ran this skill on purpose. It runs in automatic mode, as `.agents/docs/automatic-mode.md` says.
This skill adds one routine action: wait for CI runs that are queued or not created yet.

Read these before you start:

- `.agents/docs/agent-identity.md`
- `.agents/docs/pr-comments.md`
- `.agents/docs/stacked-branches.md`
- `.agents/docs/github-api-budget.md`

A script does all the polling. It wakes you only with news: a check failed, the required checks passed,
someone commented or reviewed, or the branch fell behind its base or started to conflict. Between wakes, end your turn.
The script spends about 30 GraphQL points per hour on an active pull request.

If the user's environment has `WATCH_PR_EVENTS=1`, the script waits for GitHub events instead of a pass every 2 minutes.
A pass still runs every 10 minutes, for plain comments and a base branch that moved.
The user sets this variable to test the mode. Do not set it yourself.
The limits of events are in "Event subscriptions" in `github-api-budget.md`.

## When a pull request is done

A pull request is done when all of these are true:

- The required checks passed.
- If the user asked for a CodeRabbit review, CodeRabbit reviewed it or hit its review limit.
- Every comment so far is done, as `pr-comments.md` says.

Then stop the watch as "Stop the watch" says. The merge, reviews from people, and answers to your questions can come much later.
Do not wait for them. Tell the user which questions and reviews are still open.
The user can run the `address-pr-comments` skill for comments that come later.

## CodeRabbit

CodeRabbit does not review on its own. Before you start the watch, ask the user if they want a CodeRabbit review.
For a run on all open pull requests, ask once, and list the pull requests.

If yes, post a comment with the lines from `agent-identity.md`, and `@coderabbitai review` on its own line.
No one in the project has a CodeRabbit seat, so CodeRabbit often answers "Review limit reached".
Then skip the CodeRabbit review. Do not wait for the limit to reset, and do not ask CodeRabbit for a new review.

## 1. Start the watch

Check `gh auth status`. If it fails, stop and ask the user to run `gh auth login`.

For one pull request, check out its head branch. For all pull requests, follow "Run on all open pull requests" first.

Run the script from the repository root:

```bash
.agents/skills/watch-pr/watch-pr start <number or URL>
```

The watch counts comments from this moment. Post the CodeRabbit comment after this.
An old watch of the same pull request is from a session that ended. `start` replaces it and stops its `wait` process.

## 2. Read the context

Read the context as `pr-comments.md` says.

Done when you have read the description and every linked ticket.

## 3. Handle what is already there

Older comments and failures do not wake you, so handle them now. Every comment that has no answer yet is an item.

The first wait in step 4 reports checks that already failed or passed. Leave checks to that wake.

Done when every older item is done.

## 4. Wait for news

Run this with the Bash tool and `run_in_background: true`:

```bash
.agents/skills/watch-pr/watch-pr wait <number or URL>
```

Tell the user in two or three lines what you did since the last wake. Then end your turn. The command exits and wakes you:

- **Exit 0**: news. The output lists each item. Handle each item, push, and run `wait` again.
  If the pull request is done, stop the watch instead, and go to the next pull request of the run.
- **Exit 3**: the watch ended. The output says why. Report to the user and go to the next pull request of the run.
- **Other**: an error. If it says that another `wait` already runs, run `start` and then `wait` again.
  For any other error, show the user the output and stop.

## Run on all open pull requests

The user can ask to rebase and watch all of their open pull requests. Include drafts. Any order is fine.

List them with `gh pr list --author @me --state open --limit 100 --json number,headRefName,baseRefName,isDraft`.
Keep each stack together. Rebase the bottom branch of each stack onto `origin/main`,
and move its descendants with it, as `stacked-branches.md` says.

Handle one pull request at a time, and one stack at a time:

1. Rebase and push the pull request or the stack.
2. Watch each of its pull requests with steps 1 to 4 until it is done.
3. Go to the next pull request or stack.

## Handle an item

Comment snippets are cut at 200 characters. Read the full text with the `github-pr` skill before you act.

- **Failed check.** Get the log with the `github-job` skill. Fix the cause, then run the same check locally before you push.
  A check can fail for a reason outside the pull request, such as a flaky job or an infrastructure problem.
  Then re-run it as `automatic-mode.md` says. A `cancelled` check is usually replaced by a newer push.
- **Required checks passed.** Tell the user. If the pull request is done, stop the watch.
- **Comment or review.** Handle it as `pr-comments.md` says. A comment marked `(you)` is from the user.
- **Behind or conflict.** If tracked files have uncommitted changes, stop and ask the user. They can be the user's other work.
  Else rebase at once onto `origin/<base branch>`, and resolve any conflicts.
  If you resolved conflicts, run the tests for the files you changed.
  If both sides changed the same logic and the right merge is not clear, stop and ask the user.

## Push

Push once for each wake, so that CI runs once.
If the branch has stacked descendants, rebase and push them in the same push, as `stacked-branches.md` says.
The watch does not cover the descendants. Tell the user which branches you moved.

## Stop the watch

The watch ends on its own in these cases:

- The pull request merges or closes.
- 10 wakes in a row bring only comments.
- Reading the pull request fails 8 times in a row.

To stop a watch yourself, or when the user asks you to stop, stop the background task with the TaskStop tool. Then run:

```bash
.agents/skills/watch-pr/watch-pr stop <number or URL>
```
