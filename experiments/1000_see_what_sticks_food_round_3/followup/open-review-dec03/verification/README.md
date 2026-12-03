# Round 3 verification

The scientific evidence review closed at 20:17:17 UTC on December 3, 2026. The local research cutoff was 20:30 UTC. The [sealed-input receipt](research-close.json) records the five cohort dispositions, the exact scorecard and assessment proposals, the independent second reads and the central retrieval files. [Recompute the fingerprints](check-sealed-inputs.py) from a checkout of this branch.

The [central coverage check](check-central-coverage.py) reconciles the search plan with every returned record and its claim-specific screening decision. The [receipt](central-coverage.json) covers 1,812 searches, 861 returned query matches, 767 distinct records and 856 distinct claim–record pairs. Sixteen hundred thirty-five queries returned no records.

The [final combined draft receipt](../oracle/final-draft/oracle-draft-checks.tsv) records 256 stock-validated decisions using 1,392 complete family rows. It includes 236 open decisions, 11 Maybe True and 9 Maybe False. The unchanged balance of the original 906 Unknown claims is included in the [complete dispositions](../dispositions.tsv). The [native validator metadata](../oracle/final-draft/verification.json) records the input revision.

The [source provenance check](check-provenance.py) reads dated source notes and rights entries from the specified Git commit. The [round integrity check](../verify-round.py) verifies frozen statements, the baseline directional controls and allowed repository scope.

## Verification of the scientific commit

The [Oracle verification report](../oracle/final-native/summary.json) covers scientific commit `56990b93ac5115d11c2f8fdfbae4d42db279fd5b`. Stock MCP replayed all 1,000 committed scorecards against 4,365 source-family rows. The refreshed catalog contained 60,652 documents. The [lookup exceptions](../oracle/final-native/requested-lookup-exceptions.tsv) document incomplete accession and title matches.

All 14 stock fixture suites passed. The [native and freeze checks](stock-native-and-freeze-tests.tsv) cover 6,930 frozen claims across seven rounds. The [source integrity](source-integrity.json), [provenance](source-provenance.json) and [privacy and scope](source-privacy-scope.json) receipts identify their exact scientific revision.

The [local site verification](site/README.md) compares the complete generated model with Git. Edge confirmed two representative claim details. The site packet identifies the remaining browser checks, along with the separate static HTTP and native MCP results.
