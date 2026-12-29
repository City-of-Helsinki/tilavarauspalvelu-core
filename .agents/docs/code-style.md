# Shared code style

Rules for both the backend and the frontend.
The [backend code style](./backend-code-style.md) and the [frontend code style](./frontend-code-style.md) add their own rules.

## General

- Accept what the formatter and linter want. If a formatter rewrites imports or other code, keep the rewrite.
  Do not revert an autofix for any reason.

## Names

- Name a thing for the work it does, so a reader who knows the module can guess the body from the name.
- Check the names already in the module before adding one. Make sure the reader can tell two similar names apart.

## Code comments

These rules are strict. They cover every comment you write, including comments in migrations, in JSX and in tests.

- Never comment what the code clearly says. If a reader gets it from the code in a few seconds, delete the comment.
- Only add one when the code is complex or surprising without context. Say why, not what.
- Comment on the current state of the code, and only on facts you can point at.
- Never write about how the code used to work or what it replaced.
- Never write about what the code might become, unless that really matters, like future proofing work that is going to happen.
- Never claim that something will never happen or never change.
- Never praise or defend the code. Do not explain that a choice is clever, careful, or better than another one.
- Keep a comment to one or two plain sentences. If it needs a paragraph, change the code instead.
- State a thing once. Two copies of one note drift apart, and then one of them is a lie.
- A comment that implies something the code no longer does is worse than no comment at all.

Before you call the work done, read every comment you added again and delete the ones these rules do not allow.
