# GitHub API budget

GitHub limits API use per account. The user's other tools and sessions share the same quota.

- **GraphQL** has 5000 points per hour. `gh pr view`, `gh pr checks`, `gh pr list`, `gh pr create` and `gh api graphql` spend them.
- **REST** has its own 5000 requests per hour. `gh api repos/...` spends them.

Use REST for reads and replies. Use GraphQL only for what REST cannot do, such as review threads.
Get what you need in one call, and keep the result. Do not read the same data again in a loop.

Check what is left with `gh api rate_limit --jq '.resources | {core, graphql}'`. This call is free.
If GraphQL has fewer than 500 points left, wait until the reset time, so that the user's other work has quota.

## Event subscriptions

`gh event listen` waits for events on a pull request, so you do not have to poll. It is a preview feature.
Use it to wait for a pull request instead of a loop of reads. Changes made before the listener attaches are not reported,
so read the pull request after the line "Listening for events".

It has events for these changes:

- A review is submitted.
- The pull request merges, closes, reopens, or changes between draft and ready.
- The head branch changes, for example after a push.
- The pull request has a merge conflict.
- A check suite on the head commit completes.

There is no event for a plain comment, or for a base branch that moves without a conflict. Read those yourself.

These limits were measured on 2026-12-17 with gh 2.106.0:

- An account can have 100 subscriptions. Then `gh event subscription create` fails with HTTP 422 "Subscription limit exceeded".
- A subscription expires 24 hours after it is made. Delete it with `gh event subscription delete <id>` when you are done.
- `gh event subscription create` costs 1 REST request. For the same pull request and event types, it returns the existing subscription.
- `gh event listen --subscription <id>` costs 1 REST request to connect. `--resource` costs 2 REST requests and 1 GraphQL point.
- An open listener spent 3 REST requests in 5 minutes, and no GraphQL points. Other sessions can have caused a part of it.
- An event arrives within seconds.
- If the subscription is deleted, `gh event listen` exits with status 1 and says so.
- Events during a lost connection are not delivered, and an event can come twice. So read the current state after each event.

Since gh 2.106.0, `gh api` reads of the reviews or review comments of a pull request print a hint on stderr.
The hint suggests `gh event listen`. Leave it out of output that an agent reads.
