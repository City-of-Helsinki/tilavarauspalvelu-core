# Stacked branches

The repository requires linear history. A branch must be on top of its base branch to merge.

A pull request with a base other than `main` is stacked on the pull request that has that head branch.
A branch can have more than one child. Then the stack is a tree, not a line.
The **descendants** of a branch are its children, their children, and so on.

Always rebase onto `origin/<base>` after `git fetch`. Never onto the local copy of the base branch.

## Find the descendants

List the open pull requests once:

```bash
gh pr list --state open --limit 100 --json number,headRefName,baseRefName,author
```

Start from the branch you changed. Its children are the pull requests with that branch as their base.
Follow the children until no branch has more.

Stop and ask the user before you change a branch of another author.

## Rebase the descendants

Do this every time you rebase or commit to a branch that has descendants.
After it, every descendant is again on top of its new parent.

1. Run `git fetch origin` before you change the branch.
   Until you push, `origin/<branch>` keeps the old tip of each branch.
2. Change the branch. Commit or rebase.
3. For each descendant, parents before children, check that it was on top of its old parent:

   ```bash
   git merge-base --is-ancestor origin/<parent> origin/<child>
   ```

   If not, the child was already behind. Then find the commit where it left its parent.
   If you are not sure which commits belong to the child, stop and ask the user.
4. If the local `<child>` branch differs from `origin/<child>`, stop and ask the user. It can have unpushed work.
5. Move the child onto its new parent. This keeps only the commits of the child:

   ```bash
   git rebase --onto <parent> origin/<parent> <child>
   ```

   Use the commit from step 3 in place of `origin/<parent>` if the child was behind.
6. Push all branches that you changed in one command:

   ```bash
   git push --force-with-lease --atomic origin <branch> <child> <grandchild> ...
   ```

Git cannot check out a branch that is checked out in another worktree.
If that worktree is clean, rebase the branch there. Else stop and ask the user.

For a stack that is a line, one rebase moves all of it. Check out the top branch and run
`git rebase --update-refs --onto <new base> <old base> <top>`.

Never push the commits of a child into its parent branch. GitHub then marks the child as merged.

## GitHub stacks

GitHub can also group stacked pull requests into a **GitHub stack**, with a stack number.
The `gh stack` extension manages it. If `gh stack` is not installed, stop and ask the user.

When you open a pull request on top of another one, also add it to the GitHub stack. Do not ask first.
Skip this only when the user says so.

A GitHub stack is a line. If a branch has two children, only one of them can be in the stack.
The other child stays a plain pull request, with the branch as its base.

Read the stack of a pull request with `gh api graphql`. A `stack` of null means that the pull request is in no stack.

```graphql
query {
  repository(owner: "City-of-Helsinki", name: "tilavarauspalvelu-core") {
    pullRequest(number: <number>) {
      stack { number entries(first: 50) { nodes { pullRequest { number baseRefName } } } }
    }
  }
}
```

Run each `gh stack` command alone, without `&&`, and read its output.
A command can fail in the middle of a chain while the chain looks like a success.
After each change, read the stack again and check the bases.

### Add a pull request to the top

```bash
gh stack link <stack number> <new pull request>
```

Always give the stack number, not the number of a pull request.
With a pull request number, `link` fails if that pull request has others below it in the stack.

### Make a new stack

```bash
gh stack link <bottom pull request> <next> ... <top>
```

List the full chain, from the bottom up. Do this only when the base of the bottom pull request is `main`.
If it is not, `link` changes that base to `main` and still reports success. Then stop and ask the user.

### Change the order or a base

A pull request can only go on the top of a stack. GitHub also blocks base changes for a pull request in a stack,
with the error "Cannot change the base branch because the pull request is part of a stack".

To change the order or a base, run `gh stack unstack <stack number>`. Change the bases, then link the full chain again.
This makes a new stack number, so links to the old stack stop working. Ask the user before you unstack.

### Commands to avoid

`gh stack view`, `sync`, `rebase` and `push` work only on stacks with local tracking.
`gh stack checkout <stack number>` adds the tracking, but it also makes local branches for the pull requests of other people,
and it switches your branch. Rebase and push with plain git as this doc says.
`gh stack modify` is interactive, so an agent cannot use it.

## Few CI runners

Every pushed branch starts CI. The repository has few runners, so push as few branches at once as you can.
After a large push, some heads show no workflow runs for a long time, only "Auto approve PRs by bots".
The runs are queued and come later. Leave the pull request as it is, with no empty commits and no reopen.
