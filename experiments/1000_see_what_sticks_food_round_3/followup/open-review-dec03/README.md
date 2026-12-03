# Round 3 evidence review, December 3, 2026

The December 3 follow-up reviewed all 906 baseline Unknown claims. 11 moved to Maybe True, 9 moved to Maybe False and 886 retained Unknown (Researched). The new leans comprise 19 toward easing and 1 toward worsening.

The 94 previously directional decisions and the frozen statements were preserved. Additional provisional-only candidates total 0 Maybe True and 0 Maybe False.

The follow-up added 145 dated source records and amended 22. It added 411 claim-study assessments, revised 43 and retired 0 across 256 claims. It added 383 source-family rows, revised 49 and retired 0 across 256 claims. The decision rationale or tier changed on 256 scorecards.

[Claim-by-claim results](dispositions.tsv) · [Directional decisions](decisions.md) · [Source inventory](source-records.md) · [Rubric second reads](second-reads.tsv) · [Oracle receipts](oracle/README.md)

## Coverage

The central Europe PMC pass recorded 1,812 query receipts. 1,812 reached the provider's reported total, 0 were partial and 0 were unavailable. The returned records produced 861 query-to-study matches and 767 distinct bibliographic records. Search hits identify material to screen. They carry no efficacy weight.

[Exact search dates and query URLs](europepmc-searches.tsv) · [Study identifiers](europepmc-records.tsv) · [Claim-to-study retrievals](europepmc-hit-map.tsv)

| Review group | Claims | Maybe True | Maybe False | Retained Unknown | Per-claim evidence |
| --- | ---: | ---: | ---: | ---: | --- |
| A | 184 | 2 | 3 | 179 | [Dispositions](cohorts/a/dispositions.tsv) |
| B | 174 | 6 | 3 | 165 | [Dispositions](cohorts/b/dispositions.tsv) |
| C | 180 | 0 | 0 | 180 | [Dispositions](cohorts/c/dispositions.tsv) |
| D | 193 | 2 | 2 | 189 | [Dispositions](cohorts/d/dispositions.tsv) |
| E | 175 | 1 | 1 | 173 | [Dispositions](cohorts/e/dispositions.tsv) |

## Scientific baseline and reproducibility

This review starts from public revision `b5f30272582763c91365d45b4f356f9f53dd67b2`. The frozen Round 3 contains 1,000 ingredient–symptom claims. Joining the frozen statements, current verdicts, research status and version 1 scorecards yields **906 baseline Unknown (Researched)** claims across 37 ingredients. The remaining 94 are directional controls, 53 Maybe True and 41 Maybe False. The eligible claims include 443 frozen easing hypotheses and 463 worsening hypotheses. The previous review had already recorded 3,184 assessments and 3,385 source-family rows for these 906 claims.

The [eligibility queue](baseline.tsv) retains each frozen preparation, symptom, assigned direction, prior searches and open evidence gap. The [controls](directional-controls.tsv) retain their baseline classifications. Run [prepare-cohort.py](prepare-cohort.py) from the repository root to reconstruct these tables from the pinned Git objects.

The [search plan](europepmc-plan.tsv) contains one Parkinson-specific search and one comparative-study search per eligible ID. The [exposure terms](exposure-terms.tsv) distinguish named food terms from terms used to find related preparations or constituents. Inclusion of a search term supplies no evidence for transferring an effect. [discover.py](discover.py) retrieves all reported Europe PMC pages, caches individual query results and exports identifiers and bibliographic metadata. Eligibility and search-plan coverage do not count as completed claim adjudications.

The stock draft validator uses each entire submitted family set. The native scorecard and assessment tools stage the ledgers, and the reconciliation checks decision, family and assessment identity. The final coverage report distinguishes query matches, scientific decisions and remaining evidence gaps.

[Proposal staging](stage-proposals.py) · [Native tools](stage-native.ps1) · [Validated reconciliation](reconcile-validated.py) · [Disposition builder](finalize-review.py) · [Frozen-field and control audit](verify-round.py)
