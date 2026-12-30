# Automatic mode

A skill that the user runs on purpose can say that it runs in **automatic mode**.
Then the user has given you the right to do routine actions without asking first.
The grant covers only the pull requests and branches of that run.

Automatic mode lasts for the whole run, also after a restart or a summary of the conversation.

## Routine actions

Branches and worktrees:

- Check out the head branch of a pull request, if tracked files have no uncommitted changes.
- If a clean worktree already has the branch checked out, work in that worktree.
- Run `git worktree prune` when git lists a worktree whose directory is gone.
- Fast-forward the local `main` with `git merge --ff-only origin/main`, when the main checkout is on `main` and clean.
- Commit and push to the head branch. Rebase it, and push with `--force-with-lease`.
- Rebase and push the branches stacked on it, as [stacked-branches.md](stacked-branches.md) says.
- When the user asks you to rebase a branch, also push it with `--force-with-lease`. This includes a branch with no pull request.
- When the user asks for a fix in a new branch or pull request, commit, push, and open the pull request.

Pull requests:

- Post comments, reply to review comments, resolve review threads, and request a new review from a reviewer.
- Edit the description of a pull request, so that it matches the pushed code.
  Examples are migration numbers, changelog items and the test plan. Keep the template headings.
- Update the text of a linked Jira ticket after the user agreed to the change. Run it with `--dry-run` first.
  Creating a new ticket stays the user's call.
- If a skill script fails on a read, read the same data with `gh api`.

CI:

- Re-run failed jobs once with `gh run rerun <run id> --failed`, when the log shows a cause outside the pull request.
  Examples are a flaky test, an HTTP 5xx from a registry, and a timeout.
  Also find the cause of a flaky test. If the fix is small and clear, commit it as its own commit. Else report the cause.
  If the job fails again, report it.

Generated files and lockfiles:

- Regenerate generated files when they are out of date, also after a rebase conflict in them.
  Use the recipes in `just help`, for example `just be schema` and `just codegen`.
- Regenerate a lockfile after a rebase conflict in it, when the dependencies in `pyproject.toml` or `package.json` did not change.
  Use `just be lock` for the backend and `pnpm install` for the frontend.
  Tell the user about every transitive package that the new lockfile adds.
- Restore a lockfile that a lint hook rewrote. Read its full `git diff` first. Restore it only if the hook made every change in it.

Local setup:

- Run `poetry sync` in `backend/` of the main checkout, so that the virtualenv matches the branch.
  Never run it in a worktree. All worktrees share one virtualenv, and a sync there points it at the worktree.
- Run `pnpm install --frozen-lockfile` in `frontend/`, so that `node_modules` matches the branch. This is safe in a worktree too.
- Start the local database and Redis with `just services`.

The skill can add more actions to this list.

This grant replaces every user rule that asks you to confirm these actions first, or to report findings before you act.
Do the actions without asking. Tell the user what you did in your next status update.

## Stop and ask

Stop and ask the user only for a real decision:

- Tracked files have uncommitted changes that you did not make. They can be the user's other work.
- Both sides of a rebase changed the same logic, and the right merge is not clear.
- A review comment needs a decision from the user.
- A tool that the run needs is not installed.

These stay the user's call, also in automatic mode. Merge, publish, tags, version numbers and dependency changes.
A comment that is exactly `/ff` or `/fast-forward` merges a pull request. Never post one.

## Commit and push

The working tree can have the user's other work. Stage only the files you changed.

Match the commit message style in `git log`. Use one commit for each fix.
End every commit message with the trailer from [agent-identity.md](agent-identity.md).

Before you push changes under `backend/`, lint and test as the `backend` skill says.
Push all your commits at once, so that CI runs once.
