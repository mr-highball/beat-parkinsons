# Round 3 verification

The scientific evidence review closed at 20:17:17 UTC on December 3, 2026. The local research cutoff was 20:30 UTC. The [sealed-input receipt](research-close.json) records the five cohort dispositions, the exact scorecard and assessment proposals, the independent second reads and the central retrieval files. [Recompute the fingerprints](check-sealed-inputs.py) from a checkout of this branch.

The [central coverage check](check-central-coverage.py) reconciles the search plan with every returned record and its claim-specific screening decision. The [receipt](central-coverage.json) covers 1,812 searches, 861 returned query matches, 767 distinct records and 856 distinct claim–record pairs. Sixteen hundred thirty-five queries returned no records.

The [final combined draft receipt](../oracle/final-draft/oracle-draft-checks.tsv) records 256 stock-validated decisions using 1,392 complete family rows. It includes 236 open decisions, 11 Maybe True and 9 Maybe False. The unchanged balance of the original 906 Unknown claims is included in the [complete dispositions](../dispositions.tsv). The [native validator metadata](../oracle/final-draft/verification.json) records the input revision.

The [source provenance check](check-provenance.py) reads dated source notes and rights entries from the specified Git commit. The [round integrity check](../verify-round.py) verifies frozen statements, the baseline directional controls and allowed repository scope.
