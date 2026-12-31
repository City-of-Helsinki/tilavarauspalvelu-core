---
name: backend-review
description: Use before reviewing backend code in backend/**.
---

The target for the review is determined in this order (first match wins):

1. Anything the user said when invoking the skill
2. Uncommitted changes (on the working tree or staging area)
3. Committed changes on this branch up to its merge base

If nothing matches, stop and ask the user what they want to review.

Code should follow the conventions as described in these docs:

- `.agents/docs/code-style.md`
- `.agents/docs/backend-code-style.md`
- `.agents/docs/backend-architecture.md`
- `.agents/docs/backend-testing.md`

Check that the test data covers the change, as described in `.agents/docs/backend-test-data.md`.

Also invoke the `backend-orm-review` skill for the same target.

Run `backend/.venv/bin/python .agents/hooks/review-lint` from the repository root. It checks the added lines for rules that ruff does not have.
For a pull request, give it `--base <merge_base> --head <head_ref>`.
For another branch, give it `--head <branch>`. For a commit range, give it `--base <first>^ --head <last>`.
For uncommitted changes, give it `--base HEAD`.
Without `--head`, it checks the local working tree, not the target of the review. Report each match as a finding.

Flag any inconsistency with the conventions, even if there is a precedent
for ignoring the convention in the codebase. The goal is to align the codebase
with the conventions, not to take shortcuts or follow bad practices from the past.

Number each finding (`#1`, `#2`, `#3`, ...). Do not use sub-headings like `1.1.` or `1.a.`.
State one issue per finding. Link to file and line when the finding applies to a specific location.
Order findings by importance, most important first. Do not add a summary at the end.
