---
name: sentry
description: >-
  Fetch a Sentry issue and its events, list or search issues, resolve issues, link issues to Jira,
  and drive a Seer autofix run up to the code changes, list or delete releases, and list, create or delete alerts,
  through the Sentry REST API.
  Use when the user references a Sentry issue with a URL or an issue ID, asks to list or search Sentry issues,
  asks to resolve Sentry issues or link them to a Jira issue,
  asks to run or continue Seer or autofix on an issue, asks to list or delete releases,
  or asks to list, create or delete alerts.
---

How to fetch a Sentry issue to find the cause of an error, how to list issues, how to link them to Jira,
how to take an issue through Seer, how to list and delete releases, and how to manage alerts.

## 1. Authentication

If the directory `/run/secrets/sentry` exists, the scripts next to this file read the token from the file
`/run/secrets/sentry/token`. Use this in a container. Mount the token there as a secret.
If the file is missing, the scripts fail.
Nothing asks the user before the scripts read the file. In the container's Claude settings, add `Read(//run/secrets/**)`
to `permissions.deny`. The `skill-script-guard` hook blocks shell commands that name `/run/secrets/sentry`.

If the directory does not exist, the scripts read the token from 1Password with `op read`.
1Password asks the user to unlock. Wait for it.

The token is a personal token from https://city-of-helsinki.sentry.io/settings/account/api/auth-tokens/.
Set "Issue & Event" to Read & Write, "Organization" to Read, "Project" to Read, "Release" to Admin
and "Alerts" to Read & Write.
Only `sentry-autofix`, `sentry-resolve`, `sentry-cleanup` and `sentry-link` need the write permission of "Issue & Event".
Only `sentry-releases delete` needs the admin permission of "Release".
Only `sentry-alerts create` and `sentry-alerts delete` need the write permission of "Alerts".

The 1Password setup is as follows. If a call fails because of it, stop and tell the user which part is missing:

- `op` (1Password CLI) is installed.
- The 1Password desktop app has Settings → Developer → "Integrate with 1Password CLI" turned on.
- The 1Password vault has an "API Credential" item. `credential` is the token.
- The user's shell profile sets these variables:

| Variable                  | Meaning                                               |
|---------------------------|-------------------------------------------------------|
| `SENTRY_ISSUE_OP_ACCOUNT` | 1Password account, for example `vincit.1password.eu`. |
| `SENTRY_ISSUE_OP_VAULT`   | Vault that has the item, for example `Private`.       |
| `SENTRY_ISSUE_OP_ITEM`    | Name of the item, for example `Sentry API PAT`.       |

Never print the token, read the token file or call `op` for it yourself. Use only the scripts.

## 2. Run a script

Run the scripts from the repository root. The shell can be in another directory after an earlier command.
Give them the issue ID or the URL from the user as is. Put a URL or a free text argument in single quotes.
A free text argument cannot have a single quote inside.
A hook blocks the command if it is in any other form. Run each script as a single command, without pipes.

### Fetch an issue

```bash
.agents/skills/sentry/sentry-issue 153768154
.agents/skills/sentry/sentry-issue 'https://city-of-helsinki.sentry.io/issues/153768154/?project=4511422016192592'
```

The script fetches the issue and one event. The event is the one in the URL, or the latest event.
`comments` has the comments on the issue, oldest first. Read them. A team member can tell there why the issue
was resolved or what to do if it comes back.

Stack frames are oldest first. Only in-app frames have code context.
`extra` has the data that the client added to the event, such as the `extra` of `Sentry.captureMessage`.
The list of events from `--events` also has `extra` for each event.
Use the `release` and `environment` tags to find the code version the error came from.
Performance issues, such as N+1 queries, have no exceptions. Their `evidence` field has the repeated queries.

The `trace` field has the trace ID, the span IDs and the sample rate of the client that sent the event.
Every event has a trace ID, also when the trace was not sampled. `spans` is the number of spans in the trace.
If it is 0, the trace was not sampled, and the trace view in Sentry shows only the errors.
The script counts the spans one day before and after the event. Sentry keeps spans for a shorter time than errors,
so an old event can show 0 even if its trace was sampled.
Do not use the `trace` tag. The API does not return it.

### Check all events with tag counts

One event can mislead. To see if a pattern holds for all events of the issue, add tag keys after the issue.
The keys are the same as in the event `tags`, for example `browser.name`, `os.name`, `url` or `release`:

```bash
.agents/skills/sentry/sentry-issue 153768154 browser.name os.name
```

The `tags` field then has the top values of each key over all events, with a count for each.
Sentry gives only the top 9 values of a key. If `unique` is larger, some values are missing. Then list the events.

### List all events

To get a value from each event, such as the ID in each URL, add `--events` before the issue:

```bash
.agents/skills/sentry/sentry-issue --events 153768154
.agents/skills/sentry/sentry-issue --events 153768154 environment url user.id
```

Each event has its ID, its time, the values of the tag keys, its trace ID and its message.
The list does not count the spans of each trace. To check one trace, fetch its event with the event ID in the URL.
Without tag keys, the script shows `environment`, `url`, `transaction` and `release`.
`exception` is the outermost exception that has a message. It often has the ID of the failed request.
The script stops after 2000 events and then sets `truncated` to true.

### List the spans of a trace

To see what the client and the backend did around one event, add `--spans` before the issue.
Give the issue URL with the event ID, or the script uses the latest event:

```bash
.agents/skills/sentry/sentry-issue --spans 'https://city-of-helsinki.sentry.io/issues/163098412/events/271f36d51af44b4db70d24877ab221bb/'
```

The script lists the spans in the trace of the event, oldest first, one day before and after the event.
Each span has its start time, duration, project, transaction, op and description.
The backend names a GraphQL transaction after its operation, for example `/graphql/ ListInProgressReservations`.
A gap between a span and its first child span is time that no span covers.
The output is long. Read it from the saved file with `jq`, for example only the `http.client` and `http.server` spans.
The list works only when the trace was sampled. Then `spans` in the event is more than 0.
`spans` in the event can be larger than the count in the list. In one trace it was 341 and the list had 107.

### Search spans in a time window

To find slow requests or other spans across traces, use `sentry-spans`. Give the start and the end in UTC
and a query in the Sentry search syntax. The default sort is `-span.duration`, the slowest first:

```bash
.agents/skills/sentry/sentry-spans --environment production 2026-11-29T10:30:00 2026-11-29T12:30:00 'project:tilavarauspalvelu-core span.op:http.server span.duration:>1s'
.agents/skills/sentry/sentry-spans --sort precise.start_ts 2026-11-29T11:07:00 2026-11-29T11:08:00 'trace:5f653e38c85a4106bcf5a7963b052d4f span.duration:>50ms'
```

| Option                 | Value                                                           |
|------------------------|-----------------------------------------------------------------|
| `--environment <name>` | Use only the spans of this environment, for example production. |
| `--sort <field>`       | Sort by this field. A minus sorts down. Default `-span.duration`. |
| `--limit <n>`          | The largest number of spans, at most 1000. Default 100.         |

Each span has its start time, duration, environment, project, transaction, op, description and trace ID.
Only sampled traces have spans. The backend and the frontend sample 10 %, so the real count is about ten times larger.
Useful filters are `span.op:http.server` for backend requests, `transaction:"/graphql/ <operation>"`,
`trace:<id>` or `trace:[<id>,<id>]`, and `span.description:"SENTINEL SLAVES*"`.
To find one span by its ID, use `id:<span ID>`.

### Show the attributes of one span

The list of spans has only a few fields. To see all attributes of one span, such as `http.request.header.*`,
`url.full`, `release` or `client_sample_rate`, add `--attributes`. Give the trace URL from the web UI with
`node=span-<span ID>` in it, or the trace ID and the span ID:

```bash
.agents/skills/sentry/sentry-spans --attributes 'https://city-of-helsinki.sentry.io/explore/traces/trace/35cce20fef644475ad1368c70d9564bd/?node=span-a8d4059b75aaa034'
.agents/skills/sentry/sentry-spans --attributes 35cce20fef644475ad1368c70d9564bd a8d4059b75aaa034
```

The script finds the project of the span in the last 30 days, then prints the attributes sorted by name.
Sentry stores some attributes as `tags[<name>,<type>]`. The script shows them by the name only.
Header values are lists. A value that the SDK or Sentry scrubbed shows as `[Filtered]`.

### Use only one environment

An issue can have events from many environments, for example `testing` and `production`.
To use only the events of one environment, add `--environment` before the issue:

```bash
.agents/skills/sentry/sentry-issue --environment production 153768154 release
.agents/skills/sentry/sentry-issue --events --environment production 153768154
```

The option works with one event, with tag counts and with `--events`.
The script does not read `environment=` from a URL. Use the option instead.

- The latest event, the tag counts, `first_seen` and `last_seen` are for that environment only.
- `event_count` and `user_count` stay the totals over all environments, because Sentry does not filter them.
  To get the count in the environment, add the tag key `environment`.
- An event ID in the URL selects that event, also when it is from another environment.

### List and search issues

```bash
.agents/skills/sentry/sentry-issues
.agents/skills/sentry/sentry-issues --project core --period 90d --limit 200
.agents/skills/sentry/sentry-issues --project customer-ui --project staff-ui --query 'is:unresolved level:error' --sort date
```

| Option              | Value                                                                              |
|---------------------|------------------------------------------------------------------------------------|
| `--project <name>`  | `core`, `customer-ui` or `staff-ui`. Repeat for more. Default all three.           |
| `--query <search>`  | Sentry search, the same as in the web UI. Default `is:unresolved`.                 |
| `--period <period>` | Time window, for example `24h`, `14d` or `90d`. Default `14d`.                     |
| `--sort <sort>`     | `freq` (events), `date` (last seen), `new` (first seen) or `user`. Default `freq`. |
| `--limit <count>`   | Most issues to print, 1 to 1000. Default 100.                                      |

The script prints JSON with a list of `issues`. Each issue has its ID, short ID, project, level, status,
event and user counts, first and last seen, title, culprit and URL.
If more issues match than the limit, `truncated` is true.

`count`, `user_count` and `first_seen` are for the period only, not for the whole life of the issue.
An issue that started a month ago shows a `first_seen` inside a `24h` period.
To get the totals of one issue, use `sentry-issue`.

Free text in `--query` also matches the culprit and other fields, so check the titles in the result.

### Resolve issues

```bash
.agents/skills/sentry/sentry-resolve --dry-run TILAVARAUSPALVELU-STAFF-UI-12 153768154
.agents/skills/sentry/sentry-resolve --in-next-release --dry-run TILAVARAUSPALVELU-STAFF-UI-12
```

Give one or more issues. Each can be an issue ID, a URL or a short ID such as `TILAVARAUSPALVELU-STAFF-UI-12`.
The script looks up all issues before it changes any, so a wrong argument changes nothing.
It skips an issue that is already resolved and prints a "Skipped" line for it.

- `--in-next-release` resolves the issue when the next release of the project comes in.
  Use it for a fix that is merged but not deployed. If the error comes back in a later release,
  Sentry marks the issue as a regression.
- Without it, the issue is resolved now. Use it for old issues that have stopped, such as test errors.

`sentry-resolve` writes to Sentry. Run it with `--dry-run` first.
Show the preview to the user. Run the same command without `--dry-run` only after the user approves it.

To resolve an issue from a pull request instead, put `Fixes <short ID>` in the pull request description.
The GitHub integration of Sentry then links the issue and resolves it when the release comes in.

### Link issues to a Jira issue

```bash
.agents/skills/sentry/sentry-link --dry-run TILA-123 TILAVARAUSPALVELU-CORE-5 162563421
.agents/skills/sentry/sentry-link --dry-run 'https://helsinkisolutionoffice.atlassian.net/browse/TILA-123' TILAVARAUSPALVELU-CORE-5
```

Give the Jira issue first, as a key or a URL. Then give one or more Sentry issues, in the same forms as for `sentry-resolve`.
The script links each Sentry issue to the Jira issue through the Jira integration of the Sentry organization.
This is "Link Jira issue" in the web UI. The Jira issue must exist. To create one, use the `jira-issue` skill.

The script looks up all issues before it changes any, so a wrong argument changes nothing.
It skips an issue that is already linked to the Jira issue and prints a "Skipped" line for it.
If an issue is also linked to another Jira issue, the script prints a note. It does not remove that link.
If the organization has no active Jira integration, or more than one, the script stops.

`sentry-link` writes to Sentry. Run it with `--dry-run` first.
Show the preview to the user. Run the same command without `--dry-run` only after the user approves it.

### Run Seer autofix

`sentry-autofix` does the same as the buttons in the Seer panel of the web UI.
Use it even if the Sentry MCP server is connected. The MCP can start a run and read its result,
but it cannot accept a step, rethink a step or open a pull request.

```bash
.agents/skills/sentry/sentry-autofix state 158537513
.agents/skills/sentry/sentry-autofix wait 158537513
.agents/skills/sentry/sentry-autofix start 158537513
.agents/skills/sentry/sentry-autofix plan 158537513
.agents/skills/sentry/sentry-autofix code 158537513 'Also cover a user with no social auth row in the test'
.agents/skills/sentry/sentry-autofix rethink 158537513 root_cause 'The N+1 is in X, not in Y'
```

- `state` shows the run. `sections` has the steps in the run. Each step has its result in `artifacts`,
  such as the root cause or the plan. The code changes step has the diffs in `file_patches`.
  `last_message` is the last text from Seer in the step. Read it. It tells what Seer did not do,
  such as tests it could not run, and it can have an error that is not in the artifacts.
- `wait` polls until `status` is not `processing` and no pull request is still being created.
  It gives up after 9 minutes. Then run it again.
  Give the shell command a timeout of 10 minutes.
- `start` starts a new run that stops after the root cause. It refuses if the issue already has a run.
- `plan` accepts the root cause and makes a plan. This is "Yes, make a plan" in the web UI.
- `code` accepts the plan and writes the code changes.
- `plan` and `code` take an optional instruction. Use it for small changes, instead of a rethink.
- `rethink` redoes `root_cause` or `solution` with your reason. This removes the later steps.
- `pr` opens a pull request on GitHub with the code changes. Run it only when the user asks for a pull request.
  After it, run `wait`. The link is in `pull_requests`.

Seer runs cost money, so do not start or rethink without a reason.

### Resolve old issues from non-browser clients

```bash
.agents/skills/sentry/sentry-cleanup --dry-run --verbose
.agents/skills/sentry/sentry-cleanup --days 3
.agents/skills/sentry/sentry-cleanup --days 0 --dry-run --verbose
```

The script resolves the unresolved issues of the three projects that have had no events for 7 days, or for `--days`.
It resolves an issue only if every event is from a non-browser client such as curl,
or if the issue is a `?throw=` test error of the frontend. The list of clients is in the script.
`--verbose` also shows the issues that stay unresolved, with the reason.
Each line has the link to the issue.

Use it in one of two ways:

- Old issues. The user asks to clean up issues from curl, scripts or test errors.
  Run it with `--days` from 1 to 7, or without `--days` for 7. The rules make sure that only such issues change.
  So run it without `--dry-run` and do not ask the user first.
- Recent issues. Use `--days 0` only if the user asks for recent issues or for issues that still get events.
  The script then accepts only `--dry-run`. Show the user the list of issues to resolve.
  Run `sentry-resolve` with the short IDs that the user approves.

After a run that changes Sentry, tell the user which issues are resolved.
Give the short ID, the title, the reason and the link of each issue, and the total.
If nothing is resolved, say so.

### List and delete releases

```bash
.agents/skills/sentry/sentry-releases list '-merge'
.agents/skills/sentry/sentry-releases delete 'tilavarauspalvelu-staff-ui@2791-merge' 'tilavarauspalvelu-customer-ui@2791-merge'
```

- `list` shows the open and archived releases of all projects, newest first. With a text, it shows only the versions that contain the text.
  `count` is the number of releases. `last_event` and `new_issues` tell if events refer to a release.
- `delete` deletes the releases with the exact versions. Give many versions in one command.
  Put each version in single quotes, because a version has `@` in it.
- `delete` cannot be undone. Run `list` first. Show the user the count and some versions.
  Delete only after the user agrees.
- Sentry does not delete a release that issues, events or health data refer to. Such a release is in `failed`
  with the reason. The script then exits with 1, but it still deletes the other releases.
- A delete can time out with an empty `error`, but Sentry can still delete the release. Run `list` again to check.

### List, create and delete alerts

```bash
.agents/skills/sentry/sentry-alerts scopes
.agents/skills/sentry/sentry-alerts list
.agents/skills/sentry/sentry-alerts show 878723
.agents/skills/sentry/sentry-alerts create /path/to/alert.json
.agents/skills/sentry/sentry-alerts delete 1514703
```

Sentry calls an alert a "workflow" and a monitor a "detector" in the API.
The older alert rule endpoints, such as `projects/<org>/<project>/rules/`, return 404. Do not use them.

- `scopes` shows the scopes of the token and the access of the user in the organization.
  To write alerts, `organization_access` must have `alerts:write`.
- `list` shows the alerts and the monitors of the three projects of this service.
  An alert that is shared by many projects shows once for each project.
- `show` shows one alert. Use an existing alert as an example for the request body of `create`.
- `create` takes a file with the request body. Write the file in the temporary directory of the job.
  `detectorIds` links the alert to the monitors of a project. Use the `id` of the "Error Monitor" of the project from `list`.
  Put `"enabled": false` in the body until the user has checked the alert in the web UI.
- `delete` cannot be undone. Run `show` first, and delete only after the user agrees.

An example body. The alert fires on the first event of a new issue in `tilavarauspalvelu-core`.
It has no actions yet, so it does not notify anyone:

```json
{
  "name": "New issue in core",
  "enabled": false,
  "environment": null,
  "config": {"frequency": 30},
  "triggers": {
    "logicType": "any-short",
    "conditions": [{"type": "first_seen_event", "comparison": true, "conditionResult": true}],
    "actions": []
  },
  "actionFilters": [],
  "detectorIds": ["1232471"]
}
```

`config.frequency` is the minimum number of minutes between two notifications for one issue.
Actions go in `actionFilters[].actions`. See `show 878723` for an email action.

## 3. Seer workflow

1. Run `state`. If there is no run, run `start`. Then run `wait`.
2. Judge the root cause against the code in this repository at the `release` of the issue.
   Use `sentry-issue` for the event data. Check each claim in the root cause in the code.
3. Tell the user what you found. Then run `rethink` with a precise reason, or run `plan`. Then run `wait`.
4. Judge the plan in the same way, against the docs in `.agents/docs/` for the code it changes.
   Then run `rethink` on `solution`, or run `code`. Then run `wait`.
5. Judge the code changes. Look for scratch files that Seer left in `file_patches`. See section 4.
   Then stop and give the user the result and the issue URL.
6. The user checks the changes. If the user asks for a pull request, run `pr` and then `wait`.
   If a pull request has `status` `error`, its `error` field has the reason. Tell the user.

If `status` is `error` or `awaiting_user_input`, stop and tell the user.
After two rethinks of the same step, stop and ask the user.

## 4. Known problems

### A scratch file makes the pull request fail

Seer can leave a scratch file in the code changes, such as `backend/_check_tmp.py`.
It shows in `file_patches` with `type` `M` and an empty `diff`, but the file is not in the repository.
Then `pr` fails with the error "File contents must be provided for modify or delete operations."
The "Retry PR" button in the web UI fails in the same way.

- Look for such a file before you run `pr`. Tell the user about it.
- Running `code` again with an instruction to leave out the file does not help.
  The file stays in `file_patches`, because the new code step adds to the old one.
- `rethink` on `solution` removes the code step and the file with it.
  Then run `code` with an instruction to write no scratch file in the repository, and run `pr` again.

### Seer changes the plan in a rethink

A `rethink` makes a new plan. Seer can change the approach even when the reason says to keep the plan.
Read the new plan before you run `code`. If it is worse, give `code` an instruction that names the approach.
Seer followed such an instruction over the plan in the first test.

### Seer cannot run the backend tests

The sandbox of Seer has no GDAL or PostGIS, so Django does not start there. Seer runs only `ruff`.
The code changes are not tested. Tell the user, and let CI on the pull request run the tests.
