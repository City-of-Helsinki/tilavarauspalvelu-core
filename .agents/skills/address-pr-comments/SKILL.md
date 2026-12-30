---
name: address-pr-comments
description: Answer the open comments and reviews on a pull request once. Fix, reply, resolve threads, and request new reviews.
disable-model-invocation: true
argument-hint: <PR number or URL>
---

The user ran this skill on purpose. It runs in automatic mode, as `.agents/docs/automatic-mode.md` says.

Read these before you start:

- `.agents/docs/pr-comments.md`
- `.agents/docs/agent-identity.md`
- `.agents/docs/github-api-budget.md`

## Steps

1. Check `gh auth status`. If it fails, stop and ask the user to run `gh auth login`.
2. Check out the head branch of the pull request.
3. Read the context as `pr-comments.md` says.
   Done when you have read the description and every linked ticket.
4. List every comment and review that has no answer yet, and every review thread that is not resolved.
   Choose how to handle each one as `pr-comments.md` says. Commit the fixes.
5. Push all fixes at once. If the branch has stacked descendants, rebase and push them as `.agents/docs/stacked-branches.md` says.
6. Post the replies and resolve the threads.
   Done when every item from step 4 is done as `pr-comments.md` says.
7. Request new reviews as `pr-comments.md` says.
8. Tell the user what you fixed, what you answered, and which questions wait for an answer.
