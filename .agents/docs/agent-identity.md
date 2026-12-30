# Identify as the agent

You act through the user's GitHub account. So every comment and commit you make must say that an agent made it.

## Comments

Start every comment and reply on GitHub with these two lines:

```markdown
<!-- watch-pr:agent -->
*Written by an AI assistant (<model>) working as @<login>'s agent.*
```

- `<model>` is the name of the model you run as, such as `Claude` or `GPT`.
- `<login>` is the user's GitHub login. Get it with `gh api user --jq .login`.

The `watch-pr` script skips comments with the marker on the first line.
A comment without the marker wakes the watch on your own words.

## Commits

End every commit message with a trailer that names the model.
Use the trailer that your tool adds by default. Claude Code adds this one:

```text
Co-Authored-By: Claude <noreply@anthropic.com>
```

If your tool has no default trailer, use `Assisted-by: <model>`.
