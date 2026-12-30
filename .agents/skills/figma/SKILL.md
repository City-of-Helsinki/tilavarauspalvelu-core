---
name: figma
description: >-
  Fetch a Figma design node as JSON and as a rendered PNG through the Figma REST API, with a local cache.
  Use when the user references a Figma design with a figma.com URL, or asks what a view looks like in Figma.
---

How to read one node of a Figma file. The API has very low rate limits for most users, so every call counts.

## 1. Rate limits

Figma puts the endpoints in tiers. The script uses only Tier 1: one call to read the node JSON and one call to render the PNG.
The limits are from the [Figma rate limits page](https://developers.figma.com/docs/rest-api/rate-limits).

| Seat                | Tier 1 limit                                             |
|---------------------|----------------------------------------------------------|
| View, Collab, Guest | Up to 20 per month. Figma says it can be lower, as low as 6. |
| Dev, Full           | 20 per minute or more.                                   |

The City's Figma is on the Enterprise plan. A Guest seat gets the `low` limit, like a View seat.
In December 2026, a Guest seat got 8 Tier 1 calls. The 9th call failed with a `Retry-After` of about 4.6 days.

Most developers have a View or Guest seat. The designer has a Full seat.
With a View or Guest seat, the API is enough for a few looks per month, not for frontend work.
A developer who builds views from the designs needs a Dev or Full seat. Tell the user this when the limit stops them.
The limit is per user. A successful response does not show the seat or the limit.

When the limit is hit, Figma returns HTTP 429 with the body `{"status":429,"err":"Rate limit exceeded"}` and these headers:

| Header                    | Example                                      | Meaning                                  |
|---------------------------|----------------------------------------------|------------------------------------------|
| `Retry-After`             | `399330`                                     | Seconds until the next call can work.    |
| `X-Figma-Rate-Limit-Type` | `low`                                        | `low` for View, Collab and Guest. `high` for Dev and Full. |
| `X-Figma-Plan-Tier`       | `enterprise`                                 | The plan of the file.                    |
| `X-Figma-Upgrade-Link`    | `https://www.figma.com/files?api_paywall=true` | Where to ask for a higher seat.        |

The script prints these headers. Tell the user the time when the limit ends, from `Retry-After`. Do not try again before it.

Keep the calls few:

- Fetch only the nodes the user names. Never fetch a page or a whole file to explore. A page is huge and slow.
- The script caches each node. A fetch of a cached node makes no call. Use `--refresh` only when the user says the design changed.
- Use `--image-only` or `--json-only` when one is enough. Each costs 1 call. Both cost 2.
- The script prints `tier1_calls_this_month`. Tell the user the count after each fetch.
  The count is from this machine only. It cannot see calls from other tools or computers.

## 2. Authentication

The script reads the personal access token with `op read` from 1Password. 1Password asks the user to unlock. Wait for it.

By default, it reads the `credential` field of the item `Figma API Key` in the `Employee` vault.
The variables `FIGMA_OP_VAULT` and `FIGMA_OP_ITEM` change these.
If the user has more than one 1Password account, `FIGMA_OP_ACCOUNT` selects the account, for example `example.1password.eu`.
The token needs the scope `file_content:read`. The user makes it in Figma under Settings → Security → Personal access tokens.
If the read fails or the token is not valid, stop and tell the user. Never print the token or call `op` for it yourself.

## 3. Fetch a node

Run the script from the repository root as a single command. Put the URL in single quotes.
Each fetch can take a minute. It is fine for the shell to move to the background.

```bash
.agents/skills/figma/figma-node 'https://www.figma.com/design/s987FF5VRRUNhDBvZJFPs9/HEL-Varaamo?node-id=10353-13686'
.agents/skills/figma/figma-node 'https://www.figma.com/design/s987FF5VRRUNhDBvZJFPs9/HEL-Varaamo?node-id=10353-13686' --image-only --scale 2
```

| Option          | Meaning                                                       |
|-----------------|---------------------------------------------------------------|
| `--json-only`   | Fetch only the node JSON. 1 call.                             |
| `--image-only`  | Fetch only the PNG. 1 call.                                   |
| `--scale <n>`   | Scale of the PNG, from 0.01 to 4. Default 1. Each scale is a separate cache file. |
| `--refresh`     | Fetch again, also when the node is in the cache.              |

The cache is in `~/.cache/figma/<file key>/`, or `$FIGMA_CACHE_DIR`. `calls.log` in that directory lists every API call.
A call that timed out or failed on the network has the status `000` in the log. It counts in `tier1_calls_this_month`.
For a branch URL (`/design/<file key>/branch/<branch key>/...`), the script uses the branch key.

If the PNG download fails, the script keeps the render response. Run it again to retry the download with no new call.

The script prints JSON with the file paths, `from_cache`, `tier1_calls_this_month` and a summary of the node:
the name, type, size, counts of node types, component names, style names and all texts.
Read the PNG to see the layout. Read the JSON file for details, such as the layout of one frame or the design tokens (`boundVariables`).

## 4. What a node gives

- A UI design, such as a `FRAME`, gives the full picture. The PNG shows the whole frame.
  The JSON has the real texts, the HDS components (for example `Button`, `Status label`, `.Table.Cell`), text styles, colors and sizes.
- A document in Figma, made of `SPEC_BLOCK` nodes, gives no text in the JSON. The PNG shows only the first page of the document.
  For a document, use `--image-only` and tell the user that the rest is cut off. Ask them to export the text from Figma instead.
