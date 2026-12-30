# Address pull request comments

How to answer the comments and reviews on a pull request.
Start every comment you post with the lines from [agent-identity.md](agent-identity.md).

## Read the context

Read the pull request and its comments with the `github-pr` skill.

The description follows the pull request template, and its sections can be unfilled.
The "Tickets" section can link Jira tickets. A link to `TILA-` with no number is the unfilled template, not a ticket.
Read every linked ticket in full with the `jira` skill, including all its comments.
The ticket tells you the intent behind the change. Use it to judge if a review comment is correct and in scope.

A ticket can have only a title. Then the implementer decided the details, and the code in the pull request is the intent.

## Handle a comment

A comment from the user is an instruction to you. For other comments, choose one:

- It is correct: fix it, push, then reply with what you changed and the commit SHA. Resolve the thread.
  A small extra request is also correct, if it is in the scope of the ticket. Do it in the same pull request.
- It is unclear: reply with a question.
- It is wrong or out of scope: reply with the reason, and leave the code as is. Resolve the thread.
  If the ticket or the code gives the reason, do this without asking the user. Name the source in the reply.
- It needs a decision from the user: ask the user in the session.

Resolve a review thread when you think its issue is resolved. This includes threads that the user started.
Keep a thread open while you wait for an answer to your question.

A comment is done when it has a fix, a reply, or a question to the user.

## Request a new review

When every thread that a person started is resolved, request a new review from that person.
Do this also when they left a review with "Changes requested".
Skip the user, the author of the pull request, and bots such as CodeRabbit.

## Commands

Use REST where you can, as [github-api-budget.md](github-api-budget.md) says. Write the body to a file first.

Reply to a review comment:

```bash
gh api repos/City-of-Helsinki/tilavarauspalvelu-core/pulls/<number>/comments/<comment id>/replies -F body=@<file>
```

Post a general comment:

```bash
gh pr comment <number> --body-file <file>
```

Read the review threads once with `gh api graphql`, and keep the result:

```graphql
query {
  repository(owner: "City-of-Helsinki", name: "tilavarauspalvelu-core") {
    pullRequest(number: <number>) {
      reviewThreads(first: 100) {
        nodes { id isResolved comments(first: 1) { nodes { databaseId author { login } } } }
      }
    }
  }
}
```

The first comment of a thread tells who started it. Its `databaseId` is the comment ID in the REST API.
Resolve a thread with the `resolveReviewThread` mutation and the thread `id`.

Request a new review:

```bash
gh api -X POST repos/City-of-Helsinki/tilavarauspalvelu-core/pulls/<number>/requested_reviewers -f 'reviewers[]=<login>'
```
