# GitHub API budget

GitHub limits API use per account. The user's other tools and sessions share the same quota.

- **GraphQL** has 5000 points per hour. `gh pr view`, `gh pr checks`, `gh pr list`, `gh pr create` and `gh api graphql` spend them.
- **REST** has its own 5000 requests per hour. `gh api repos/...` spends them.

Use REST for reads and replies. Use GraphQL only for what REST cannot do, such as review threads.
Get what you need in one call, and keep the result. Do not read the same data again in a loop.

Check what is left with `gh api rate_limit --jq '.resources | {core, graphql}'`. This call is free.
If GraphQL has fewer than 500 points left, wait until the reset time, so that the user's other work has quota.
