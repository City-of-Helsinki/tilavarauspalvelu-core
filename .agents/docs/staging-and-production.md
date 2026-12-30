# Staging and production

Staging and production are behind the `azurehuolto.hel.fi` VPN. This covers OpenShift and the Django admin.
Dev and test are not behind it.

Ask the user before each action on staging or production. This includes read-only commands and scripts.
A "yes" for one action does not cover the next one. Tell the user what will run and why, then wait.
Dev and test need no question.

If `just infra oc-login` cannot reach the server, or the admin does not load, the VPN is off.
The user can turn it off on purpose, so that an agent cannot act there. Tell the user and stop. Do not retry.

## Scripts

Run a long script as a file with `just infra oc-run-script <env> <file>`. Read the recipe for what it copies back.

Show each script to the user before its first run, on every environment, also on test.

A script that writes data has a `MODE` switch:

- `check` reads only.
- `dry-run` writes in a transaction, then rolls back.
- `apply` writes.

Run `check` first. Ask the user before `apply`. After an `apply`, set `MODE` back to `check`.
A rollback leaves stored files in place. So a script that stores files has only `check` and `apply`.

Before a write, run the same validators as the Django admin: the `clean()` methods and `full_clean()`.

The pods get HTTP 429 from Wikimedia. Embed external files in the script as base64.

## Snippets for shell_plus

The user can paste a short snippet into an interactive `python manage.py shell_plus` on a pod.
The REPL reads it line by line, so check every snippet against these rules:

- An indented block has no empty lines. An empty line ends the block early.
- One empty line follows every top-level block, such as `for`, `if`, `def` or `with`. Without it, the next top-level line is a syntax error.
- Every `print` has a label, such as `print("total:", n)`. The user pastes the whole session back, prompts included.

A script file for `oc-run-script` is plain Python, so these rules do not apply to it.
