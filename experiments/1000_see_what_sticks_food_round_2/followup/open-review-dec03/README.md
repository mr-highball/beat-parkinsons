# December 3 Round 2 evidence review

All 886 baseline Unknown claims received an individual disposition. The review identified 4 Maybe True and 6 Maybe False decisions. 876 remained Unknown (Researched). The baseline also contained 57 Maybe True and 57 Maybe False claims outside this cohort.

The reviewers added 123 dated source notes and revised 9 existing notes. They added 254 claim–study comparisons and revised 13 existing comparisons across 152 claims. A single paper can contribute separate assessments to several frozen claims. Multiple reports from one cohort do not supply independent replication.

[Decisions and scientific rationale](decisions.md) · [All 886 dispositions](dispositions.tsv) · [New and revisited source records](source-records.md) · [Validation and limits](verification.md)

## Baseline and archive

The [pinned queue builder](baseline.py) joins the freeze, verdict, research-status and scorecard tables from revision `cfd091baea45e595f08a715b40ddd5591bdb0aac`. Every eligible claim was researched, Unknown, and scored open at 50 under rubric v1. The [baseline queue](baseline.tsv) preserves the four-digit ID, food preparation, symptom, assigned direction, prior studies and families.

The [Oracle baseline receipts](oracle-baseline.tsv) record the claim records and validated open scorecards. The [all-round ingredient results](oracle-all-round-ingredients.tsv) and [related claim assessments](oracle-other-claim-assessments.tsv) identify nearby studies without changing another round’s claims. The [full pinned archive inventory](git-archive-inventory.tsv) covers 60,384 text files. The [compressed claim–path ledger](git-archive-candidates.tsv.gz) preserves all 14,048 lexical matches, and the [prioritized title screen](git-archive-title-leads.tsv) identifies the indexed leads sent for closer review. The verification record distinguishes the initially unavailable full-text index, the pinned archive scan and the native indexed catalog at the reviewed revision.

## Independent searches

| Search | Completed record | Screening |
| --- | --- | --- |
| PubMed, neutral ingredient aliases plus Parkinson disease | [36 searches](pubmed-queries.tsv), [414 unique titles](pubmed-records.tsv) | [Title decisions](pubmed-title-screen.tsv), [category definitions](title-screen-key.tsv) and [47 priority records](pubmed-priority-screen.tsv) |
| ClinicalTrials.gov, Parkinson disease and named intervention | [36 searches](registry-queries.tsv), [19 unique registrations](registry-records.tsv) | [Inspected outcomes and posted-results status](registry-screen.tsv) |
| Europe PMC, ingredient, named symptom and Parkinson disease | [886 attempts](epmc-queries.tsv), 883 returned results or an explicit zero on the first pass. [Retries](epmc-retries.tsv) recovered 3, leaving 0 unavailable | [Returned records](epmc-records.tsv) and [source-specific screens](epmc-title-screen.tsv) |
| Public discussions and traditional-use searches | [72 searches](cultural-searches.tsv) | [16 inspected public pages](cultural-page-screen.tsv) with privacy-safe dispositions |

The [exposure vocabulary](exposure-terms.tsv) includes botanical names, food forms and aliases. The [search program](search.py) records exact terms, provider, date, result IDs, total and retrieved counts, and exceptions. The [Europe PMC worker](parallel-epmc.py) preserves per-query receipts across interruptions. Processes launched on December 3 enforced the session’s search cutoff. The recorded queries can be rerun directly at the listed providers. Bibliographic hits can include medical acronyms, device brands, odor stimuli, plant parts and different species.

The cohort files record complementary searches, often without a Parkinson population restriction, to locate indirect primary studies and their comparators. Each cohort’s disposition file links the ingredient and symptom to its follow-up searches and source assessments.

| Eligible IDs | Claims | Detailed review |
| --- | ---: | --- |
| 0001–0193 | 179 | [A dispositions](a/dispositions.tsv) |
| 0195–0399 | 186 | [B dispositions](b/dispositions.tsv) |
| 0400–0612 | 188 | [C dispositions](c/dispositions.tsv) |
| 0614–0828 | 188 | [D dispositions](d/dispositions.tsv) |
| 0831–1000 | 145 | [E dispositions](e/dispositions.tsv) |

## Replay

From the repository root, run the baseline builder to reproduce the eligibility join. The [staging program](prepare-review.py) resolves the dated assessment and family proposals against the pinned original rows. It writes the complete family sets for the native draft check under the ignored build directory. The [scorecard replay](replay-oracle-scorecards.ps1) uses the real MCP server. The [native-result reconciliation](reconcile-native.py) checks exact decision and family payloads and preserves the Round 2 assessment-role vocabulary. The [disposition builder](checkpoint.py) checks each proposed decision against the native canonical tables in final mode. The [immutable-input check](verify-frozen.py) compares the original Git objects, the series-wide reservations and the physical Round 2 statement prefixes.

These records summarize evidence about the frozen claims. Dose, food form, model, clinical population and outcome transfer are recorded individually. Inaccessible sources and empty searches retain their own status. Registrations without results, null comparisons and adverse observations remain distinguishable. The [per-source provenance audit](source-provenance-audit.tsv) records first-publication precision, inspected scope, source rights, participant overlap and corrections. New notes contain original factual summaries. The two corrected FINS notes retain their six existing attributed, licensed excerpts. The source register documents the access and reuse basis for each file.

## Scientific and technical audit

The Round 1 guidance and comprehensive follow-up supply the benchmark for source lineage, exposure and outcome transfer, subject counts and the five v1 anchors. The eligibility join and study-level judgments follow the Round 2 rules. [Root guidance](../../../../AGENTS.md) · [Round 2 guidance](../../AGENTS.md) · [Round 1 comprehensive follow-up](../../../1000_see_what_sticks_food/followup/README.md) · [Round 1 rubric and worked examples](../../../1000_see_what_sticks_food/EVIDENCE-SCORECARD.md)

The [change ledger](merge-audit.tsv) identifies each study and family addition, replacement or retirement. The [complete-draft MCP receipt](oracle-integrated-draft.tsv) includes a digest of each decision payload and of the complete family set actually submitted for that claim. The [Oracle audit](ORACLE.md) documents the source index and assessed-claim queries.

From the repository root, run the [native ledger replay](replay-native-ledgers.ps1) in PowerShell. It compiles the checked-in Free Pascal tools, reconstructs the proposed comparisons from the original revision, reruns both native mergers in the ignored build directory, checks the saved draft receipt and verifies the installed ledgers and statements. A precompiled binary directory can be passed explicitly. The separate [live MCP replay](replay-oracle-scorecards.ps1) can submit the decisions to the native server again.

The [cultural screening index](native-cultural-screen-index.tsv) links every native food and source pair to its reviewer assessment. The [native clinical search records](oracle-scoped_pairs-searches.tsv) retain the queries for each eligible question. The [source-to-claim index](source-claim-map.tsv) maps the inspected records to assessed comparisons and their distinct outcome families.

The [full native archive search](oracle-refresh-per-claim.tsv) covers all 886 frozen questions at the first scientific revision. The [full-corpus source screen](full-fts-screen-index.tsv) joins the 267 prioritized claim–source pairs to their inspected source blobs and individual reviewer records. The [subsequent evidence changes](full-archive-transfers.tsv) list the studies and outcome families added after that search. [Reproduce the comparison](compare-full-archive-transfers.py).

The [scientific source register](source-provenance-audit.tsv) records additions and revisions from the original baseline. The [header audit](b/header-repair-independent-review.md) distinguishes single-paper identifier inserts from sources that need a different lookup. The [FINS-TEENS review](b/fins-source-correction-independent-review.md) documents the bibliographic corrections, separate outcome samples, source license and retention of the existing excerpts.

Three of the five original Round 2 assessment roles require translation for the native merger. The staging step translates supporting, opposing and contextual to the verbs accepted by the shared Round 1 assessment merger. Reconciliation verifies every field and restores the Round 2 values and claim order. Round 2 follow-up TSVs use LF as required by the native scorecard merger on Windows.

## Full archive and source totals

The complete archive pass added 23 claim–study rows and 22 source-family keys across 21 affected claims relative to the first scientific revision. Existing rows amended during this pass included 0 study rows and 0 family rows. The ten weakest-tier directional verdicts and their confidence anchors survived this pass. [Exact keyed changes](full-archive-transfers.tsv) · [Draft before these transfers](oracle-integrated-draft-before-full-corpus.tsv) · [Complete reviewed decisions](oracle-integrated-draft.tsv).

Of the 123 new source-note files, 114 primarily describe 118 original research reports. Of the other nine, four document public accounts, one a patent case narrative, two protocols, one a registry and manufacturer result account, and one a companion dataset. Eight of the 114 files concern papers explicitly matched in the earlier archive. Four files each describe two original reports. Nine existing notes were amended. Shared participants, reports from the same trial and previously filed primary papers prevent interpreting 118 as a count of new independent studies. [Classification and method](b/source-register-report-types.md) · [Source-by-source classifications](b/source-register-report-types.tsv).
