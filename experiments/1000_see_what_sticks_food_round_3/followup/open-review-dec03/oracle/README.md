# Oracle evidence records

The stock Oracle searched the public scientific baseline `b5f30272582763c91365d45b4f356f9f53dd67b2`. Its archive contained 60,507 supported research files at native revision 4, refreshed at 2026-12-03 17:34:27.234 UTC. The clinical service and the archive service each reported the expected public Git revision. The separate plan-revision scorecard check used the Round 3 review checkout.

## Baseline material

[The evidence bundle](baseline-evidence.tar.gz) contains the rubric version and rule digest, capability schema identity, assessed searches across rounds, individual claim receipts, research and cultural search results, and exact source identifiers. [The member manifest](baseline-members.tsv) gives each relative path and SHA-256 digest. [The summary](baseline-summary.json) includes the measured search and source counts. The archive contains receipt data and the research scripts. Source bodies and conversation text remain at their cited paths in the repository.

All 906 eligible claims had prior assessments. The stock reader located 759 distinct cited research files across 3,184 claim–study–path associations. It read the entire file in the first response for 695. The remaining first responses were partial. Native exact lookup returned the expected path for 1,466 of 1,508 identifier–path pairs. The 42 others are documented individually in `assessment-source-crosswalk/identifier-path-exceptions.tsv` inside the bundle. A paper and its separate registration or supplement can legitimately resolve to different paths.

The 1,095-call primer covered all 37 ingredients and their eligible symptom pairs. The supplemental searches combined named foods, form and ingredient synonyms, related preparations or constituents, and symptom synonyms. They recovered 55,964 ranked results in 10,465 search pages. Each request records its terms, category, offset, limit and reported total. The first supplemental run has saved partial result windows for 566 of 9,996 distinct queries. These windows and archive exclusions do not establish a clinical null.

The [screening queues](routed-baseline/summary.json) map stock hits to a frozen claim, repository source path and Git blob. The queues separate 342 clinical from 102 cultural source–claim leads. The compressed file in that directory retains the routing decision for all 25,430 evaluated pairs, including lower-priority matches and existing exact-claim citations. Locator and title digests permit reconciliation to the cited files.

## Historical ranked search results

A separate read-only SQLite audit used the sealed baseline catalog to recover ranks beyond the stock service's saved windows. The audit reproduced all 566 affected query totals and all 19,320 previously saved rank-to-path positions before reading 68,964 additional ranks. Its query records include the historical source revision, SQLite version and catalog fingerprint. [Historical audit and member hashes](historical-sqlite/summary.json)

The additional ranks included 13,348 distinct Git source paths. Screening the food, symptom, comparator and measurement context yielded 90 previously undispatched claim–source pairs. Reviewers examined 85 in cohort A and five in cohort D and recorded an individual disposition for each. None warranted an additional claim assessment. [Routing counts and tables](historical-sqlite/routed/summary.json) · [Individual screening records](historical-sqlite/routed/historical-human-screen-index.tsv)

The following commands verify all 537 members of the portable archives, reconstruct the registered query windows and replay all 9,996 questions through the stock service. Run the replay on a compiled checkout with a refreshed default catalog and a fixed Git revision. It saves membership and rank changes for each query and checks the native catalog timestamp at both ends.

```powershell
$revision = git rev-parse HEAD
$oracle = 'experiments/1000_see_what_sticks_food_round_3/followup/open-review-dec03/oracle'
$inputs = 'build/round3-oracle-replay-inputs'
python -B "$oracle/unpack-search-baseline.py" $oracle $inputs
python -B "$oracle/replay-final-archive.py" --repo . --revision $revision --baseline $inputs --tails "$inputs/membership" --out build/round3-reviewed-fts-replay
```

## Scorecard checks

The [scorecard verifier](validate-scorecards.py) launches the repository’s unmodified `experiments/tools/parkinsons-oracle/serve.ps1` over stdio. Draft inputs must contain one decision per submitted ID and the complete family vector for that ID. The verifier preserves the row order and hashes the actual UTF-8 decision and family payloads after LF normalization. The repository’s native validator determines their expected verdicts.

From the checkout root, after compiling the native Oracle and using a project-specific writable runtime, run:

```powershell
$revision = git rev-parse HEAD
$oracle = 'experiments/1000_see_what_sticks_food_round_3/followup/open-review-dec03/oracle'
python -B "$oracle/validate-scorecards.py" --repo . --revision $revision --phase draft --proposals build/round3-merged-dec03 --out build/round3-draft-replay
python -B "$oracle/validate-scorecards.py" --repo . --revision $revision --phase committed --out build/round3-published-replay
```

Committed-mode checks compare the native claim text, display, confidence, food/symptom view, tier and family counts with the exact Git revision. They retain separate receipts for 906 baseline Unknown claims and the 94 directional controls. The baseline plan-revision capture in the bundle verified all 1,000 cards with 3,982 family rows.

The [catalog verifier](verify-catalog.py) checks SQLite integrity and compares the default catalog’s root binding, supported path inventory, file sizes and modification times with the checkout and its Git tree. It can compare complete source reads with both physical bytes and Git blobs, and record where each requested identifier resolves. Run it after the ordinary same-root stock index refresh has committed.
