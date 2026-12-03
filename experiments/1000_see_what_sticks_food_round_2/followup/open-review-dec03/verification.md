# Round 2 verification

The eligible set consists of 886 of the 1,000 frozen Round 2 claims at `cfd091baea45e595f08a715b40ddd5591bdb0aac`. Each had a researched status, an Unknown verdict, a v1 open scorecard at 50 and no claim-level effect sign. The comparison group contains 57 Maybe True and 57 Maybe False claims. [Pinned eligibility and original evidence gaps](baseline.tsv) · [Local checkpoint history](checkpoint-history.tsv).

## Scientific decisions and native validation

| Check | Verified result |
| --- | --- |
| Individual dispositions | 886 reviewed, 0 remaining |
| Independently rechecked minimum-tier decisions | 4 Maybe True and 6 Maybe False at 50.005, supported by nine distinct signed experiments |
| Further provisional candidates | 0 Maybe True and 0 Maybe False |
| Remaining open | 876 Unknown (Researched) |
| Full Round 2 tables | 61 Maybe True, 63 Maybe False, 876 Unknown, 0 True, 0 False |
| Combined native draft check | 144 of 144 valid, including 134 retained open cards, with 733 complete family rows |
| Research-status completeness | 1,000 researched, 0 partial, 0 unreviewed, 0 Unknown without a completed research record |
| Keyed claim-study changes | 231 additions and 13 revisions in 144 claims, resulting in 3,569 assessments |
| Keyed family changes | 229 additions, 6 revisions and 8 retired keys, resulting in 3,547 rows across 1,000 scorecards |
| Dated research material | 122 newly authored source records and 6 revised records, each audited by its local file checksum |

The two annatto outcomes use the same rats. The additional beetroot experiment comes from the same laboratory and has a different protocol. The four Maybe True claims and the six Maybe False claims all carry an indirect easing sign. The original culinary exposure, named symptom and diagnosed human Parkinson population were never all tested together in the qualifying comparison. [Claim-level reasons](decisions.md) · [Ten-claim second read](a/ten-minimal-second-read.tsv) · [Per-source provenance](source-provenance-audit.tsv) · [Committed source fingerprints](source-content-fingerprints.tsv).

Native MCP validated the complete decision and family payload for every changed card. The integrated receipt has SHA-256 `6abd5ffeb58ac1c8a1678fe712fc83abeb11e69c77bd7fcf2f38c6630e737f00`. Earlier receipts preserve the originally submitted comparisons. The informative comparison includes 18 rats for 0212, 60 people for 0363, 30 rats for 0508 and nine mice per assay for 0755. The 2024 beetroot abstract and fecal figure disagree on how the researchers administered loperamide. Both identify oral beetroot juice. [Final receipt](oracle-integrated-draft.tsv) · [Before the additional source transfers](oracle-integrated-draft-before-cultural-transfer.tsv) · [Before comparison sizes were corrected](oracle-integrated-draft-before-comparison-n.tsv) · [Beetroot source locators](c/0508-comparison-counts.tsv).

## Search coverage

The first-pass Oracle coverage ledger records 883 partial local leads and three unavailable questions at catalog revision zero. Repeated lookups after refresh belong to those same questions. The independent pinned-Git scan processed 60,384 text files and recorded 14,048 eligible claim–document matches. These matches supplied leads for source review. [Oracle and archive methods](ORACLE.md) · [First-pass receipts](oracle-baseline.tsv) · [Prioritized archive screen](git-archive-title-leads.tsv).

The PubMed exposure searches returned 414 unique titles for screening across 36 ingredients. ClinicalTrials.gov searches yielded 19 distinct registrations. The central symptom-specific Europe PMC pass attempted 886 distinct queries. Three initial failures recovered on retry. Of the final responses, 852 contained zero records and 34 contained one or more. The 34 unique returned records contributed 47 claim–source associations. Each has a source-specific screen. The cohort packets document additional searches for the actual preparation and symptom, including searches without a Parkinson population restriction. [PubMed screening](pubmed-title-screen.tsv) · [Registry review](registry-screen.tsv) · [Europe PMC screens](epmc-title-screen.tsv) · [Retry ledger](epmc-retries.tsv).

The source register includes controlled human interventions, case reports, animal experiments, compositional studies and trial protocols. The Bot clinical report and Mocking formulation study concern the same 25 randomized participants. A registry, data supplement and journal report can also describe one comparison. Four dated records were filed in the cultural collection. The separately filed asparagus patent is an inventor's account. [Source register](source-provenance-audit.tsv) · [Source-to-claim index](source-claim-map.tsv) · [Public-page screening](cultural-page-screen.tsv).

The native baseline subset contained 2,118 checked-in files. The stock server read all 558 distinct cited files in 814 pages, matched the captured bytes and pinned blobs for every read, and returned 1,082 exact matches for 1,276 identifier lookups in this subset. Five identifier namespaces used lexical fallbacks. The 324 cultural and conversation searches across 36 foods produced 615 ranked paths. [Native subset receipt](oracle-subset-verification.json) · [Paged source checks](oracle-subset-source-reads.tsv) · [Identifier checks](oracle-subset-exact-ids.tsv).

The native cultural screen traced 272 food and source pairs to 221 pinned paths. 53 pairs had a previous symptom-specific text match, and 219 came from broader name or alias searches. Two historical texts describe a shared traditional restriction for beef and melancholia (0478). A caregiver's account names blueberries, other foods and increased walking in the same fatigue observation (0717). The scorecards retain the attribution limits. [Cultural source and reviewer index](native-cultural-screen-index.tsv).

For all 886 target claims, the scoped clinical catalog returned 3,289 ranked matches in 5,969 searches. Of 929 distinct clinical claim and source pairs, 642 had appeared in the pinned text scan and 46 others were already assessed. A reviewer inspected all 52 underlying publications or archive records across the 241 additional pairs. The ground-beef crossover recorded a null constipation item among healthy adults. The depression studies used rapeseed-containing comparator capsules during antidepressant treatment. Neither established the frozen claim in Parkinson disease. [All clinical queries](oracle-scoped_pairs-searches.tsv) · [Native coverage](oracle-scoped_pairs-verification.json) · [Manual second reads](oracle-scoped_pairs-manual-source-screen.tsv).

The official statement apply, verify and summary commands each validated all 1,000 frozen claims and the 2,000 original external-query records. A replay of the published procedure reproduced all 144 complete cards, 733 family rows and 244 claim-study changes. The installed-ledger, research-status and statement checks passed. [Native ledger replay output](native-ledger-replay.txt).

## Repository fixtures

| Native check | Observed result |
| --- | --- |
| Scorecard merge and research-status fixtures | 7/7 and 12/12 passed |
| Statement application fixtures | Passed the balanced 1,000-claim and unbalanced 930-claim cases |
| Cultural record handling, catalog source kinds, archive identity, Europe PMC SOAP, PMC screening and PubMed queries | 196 checks passed across six suites |
| Oracle compatibility, graph, presentation and selection | 13, 21, 39 and 13 checks passed |
| Oracle rubric and ingredient grouping | Both suites passed |
| Recipe model and menu solver, news and ingredient references | 46,597 and 93 checks passed on a Git-verified baseline fixture containing 6,627 repository files plus the pinned WFC dependency |
| Cultural filing | The native organizer verified all four reviewed cultural records twice in an isolated chronological fixture |

The fixture log retains the catalog source-kind test’s earlier failure and the successful 21-check rerun. The real-worktree round, series, catalog and presentation checks have separate inputs from these fixtures. [Fixture executions](c/native-fixture-validation.tsv) · [Compiled-source checks](c/native-fixture-source-integrity.tsv) · [Recipe and news fixture outputs](native-recipe-news-fixture.tsv).
