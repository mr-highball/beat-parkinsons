# Article recipe evidence records

Normal articles retain 1-4 explicit recipe IDs from the local catalog and at least
one `[[ingredient]]` mention. A no-match record must not accompany an article with
recipe links. The validator never fills a recipe quota with generic ingredients.

An article may omit recipe links only when its `related_recipes`,
`featured_ingredients`, and parsed ingredient mentions are all empty and a
reviewable MCP no-match record exists at `news/evidence/<slug>.json`.

## Record format

Use a JSON object with these required fields:

| Field | Required value |
| --- | --- |
| `schema` | `parkinsons-cookbook-recipe-evidence-1` |
| `status` | `verified_no_matches` |
| `article_slug` | The article's normalized slug |
| `article_sha256` | SHA-256 of the complete UTF-8 Markdown bytes after CRLF-to-LF normalization |
| `checked_at` | Valid UTC `YYYY-MM-DDTHH:MM:SSZ`, optionally with fractional seconds before `Z` |
| `mcp_revision` | The 40-character hexadecimal revision returned by MCP |
| `topic` | The article's actual main symptom, outcome, or intervention |
| `checks` | At least two distinct topic/synonym query records, including the main topic |

Each item in `checks` has this shape; the response below is a placeholder, not
publishable evidence:

```json
{
  "tool": "oracle_query",
  "arguments": {
    "symptom": "<main topic or close synonym>",
    "scope": "assessed",
    "include_culture": false,
    "limit": 10
  },
  "response": {
    "<retain every field of the actual decoded MCP JSON response>": "<actual value>"
  }
}
```

`response` is the complete decoded JSON object from the tool's text payload, not
its JSON-RPC or MCP `content` wrapper. Preserve it as returned. It must contain
matching `revision`, `scope`, and `symptom`; numeric zero for `total_matches`,
`index_candidates`, `offset`, `identity_excluded`, `hypothesis_excluded`, and
`evidence_excluded`; an empty `options` array; `state` equal to
`no_matching_local_options`; and `no_match_reason` equal to
`no_matching_identity`. A returned `round_filter` must also be zero. Query terms
are compared after lowercasing and collapsing whitespace. The four shown request
arguments are required; additional filters or arguments are rejected.

Missing responses, tool errors, unknown or unreviewed results, filtered-away
matches, and any returned options do not establish a no-match exception. Do not
invent a record when MCP is unavailable. Nonempty ingredient or recipe-ID fields
in a purported no-match record are rejected.

## Capture and validation

1. Identify the article's actual topic and close synonyms, query the local MCP,
   and save each actual request and decoded response. Use the returned relevant
   linkages and their existing labels when there are matches.
2. If all recorded checks genuinely return the required no-match state, remove
   unsupported ingredient metadata, ingredient mentions, and recipe IDs.
3. Hash the entire source file at
   `news/articles/<published>-<slug>.md` using `NewsArticleContentHash`. It validates
   UTF-8 and replaces only each CRLF byte pair with LF, so Git's Windows checkout
   conversion and Linux LF checkout produce the same hash. All other bytes remain
   bound: front matter, text, spaces, standalone CR, trailing newline, and UTF-8 BOM.
   Do not hash a parsed copy or apply any additional normalization.
4. Save the record at its fixed slug-based path. Requery and refresh the record
   and source hash after subsequent article edits. `checked_at` is UTC; the
   article's publication date follows the site's editorial timezone, so their
   calendar dates need not be equal.
5. Run native news validation through `ValidateNewsRecipeLinks`. The normal
   recipe count and catalog-ID checks remain active for linked articles.

This record provides structural validation and a canonical whole-article content binding for review.
It is not a cryptographic authentication of MCP, a signature of the response, or
proof that the local evidence catalog covers all research. A reviewer must still
verify the saved response against the local MCP and judge whether the chosen
query terms represent the article's topic. Never convert an error or an
unrelated query into a claimed absence of evidence.