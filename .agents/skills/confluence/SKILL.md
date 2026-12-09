---
name: confluence
description: >-
  Fetch, list and search Confluence pages and spaces through the Confluence Cloud REST API.
  Use when the user references a Confluence page or space with a URL, page ID or space key,
  or asks to find something in Confluence.
---

How to navigate Confluence, either to show pages or to use them as a source.

## 1. Authentication

The credentials are the Atlassian email and a classic API token from https://id.atlassian.com/manage-profile/security/api-tokens.
Do not use a token with scopes. The scripts call the site URL with basic auth, and a token with scopes works only through `api.atlassian.com`.

If `ATLASSIAN_PROXY_SOCKET` and `ATLASSIAN_PROXY_KEY` are set, the scripts send their requests through the Atlassian proxy.
An app or wrapper that runs the agent and provides the Atlassian proxy sets them. The proxy adds the login,
so nothing asks the user and the scripts never see the credentials.
The key works only during the turn it was given to. If a script fails with "The proxy key is missing or no longer valid",
the command was started in an earlier turn. Run it again. If the proxy says it could not read the Atlassian login, stop and tell the user.

Otherwise, if the directory `/run/secrets/jira` exists, the scripts next to this file read the credentials from the files
`/run/secrets/jira/username` and `/run/secrets/jira/token`. Use this in a container. Mount both files there as secrets.
`username` is the Atlassian email. `token` is the API token. If one of the files is missing, the scripts fail.
Nothing asks the user before the scripts read the files. In the container's Claude settings, add `Read(//run/secrets/**)`
to `permissions.deny`. The `skill-script-guard` hook blocks shell commands that name `/run/secrets/jira`.

If neither is set up, the scripts read the credentials from 1Password with `op read`.
1Password asks the user to unlock. Wait for it.

The 1Password setup is as follows. If a call fails because of it, stop and tell the user which part is missing:

- `op` (1Password CLI) is installed.
- The 1Password desktop app has Settings → Developer → "Integrate with 1Password CLI" turned on.
- The 1Password vault has an "API Credential" item. `username` is the Atlassian email. `credential` is the API token.
  The same token works for Jira and Confluence.
- The user's shell profile sets these variables:

| Variable                | Meaning                                               |
|-------------------------|-------------------------------------------------------|
| `ATLASSIAN_OP_ACCOUNT`  | 1Password account, for example `vincit.1password.eu`. |
| `ATLASSIAN_OP_VAULT`    | Vault that has the item, for example `Private`.       |
| `ATLASSIAN_OP_ITEM`     | Name of the item, for example `Jira API key`.         |

Never print the credentials or the proxy key, read the credential files, call the proxy or call `op` for them yourself. Use only the scripts.

## 2. Run a script

Run the scripts from the repository root. Give them the ID, key or URL from the user as is.
Put URLs and search text in single quotes. A hook blocks the command if it is in any other form.
Run each script as a single command, without pipes.

Varaamo's own pages are under [Tilavarauspalvelu / Varaamo](https://helsinkisolutionoffice.atlassian.net/wiki/spaces/KAN/pages/887029864/Tilavarauspalvelu+Varaamo)
in the `KAN` space. Start there unless the user names another page or space.

Pages are often in Finnish. Tiny links like `/wiki/x/...` are not supported. Ask the user for the full URL.

### Fetch a page

```bash
.agents/skills/confluence/confluence-page 887029864
.agents/skills/confluence/confluence-page 'https://helsinkisolutionoffice.atlassian.net/wiki/spaces/KAN/pages/887029864/Tilavarauspalvelu+Varaamo'
```

Prints the page with its ancestors, child pages and all footer comments as JSON.
The body and comments are Confluence storage format, which is XHTML with `ac:` macro tags.
Use the IDs in `ancestors` and `children` to move up and down the page tree.

### List spaces or the pages in a space

```bash
.agents/skills/confluence/confluence-space
.agents/skills/confluence/confluence-space KAN
.agents/skills/confluence/confluence-space 'https://helsinkisolutionoffice.atlassian.net/wiki/spaces/KAN/overview'
```

With no argument, prints one line per space as `<key>  <name>`.
With a space, prints its page tree as `<page ID>  <title>`, indented by depth.

### Search

```bash
.agents/skills/confluence/confluence-search 'varaamo'
.agents/skills/confluence/confluence-search 'varaamo' KAN
```

Full-text search for pages, optionally in one space. Prints the first 50 matches as JSON, with an excerpt of each.
