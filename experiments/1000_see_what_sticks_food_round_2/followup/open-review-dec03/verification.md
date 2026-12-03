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
| Combined native draft check | 152 of 152 valid, including 142 retained open cards, with 788 complete family rows |
| Research-status completeness | 1,000 researched, 0 partial, 0 unreviewed, 0 Unknown without a completed research record |
| Keyed claim-study changes | 254 additions and 13 revisions in 152 claims, resulting in 3,592 assessments |
| Keyed family changes | 251 additions, 6 revisions and 8 retired keys, resulting in 3,569 rows across 1,000 scorecards |
| Dated research material | 123 newly authored source records and 9 revised records, each audited by its local file checksum |

The two annatto outcomes use the same rats. The additional beetroot experiment comes from the same laboratory and has a different protocol. The four Maybe True claims and the six Maybe False claims all carry an indirect easing sign. The original culinary exposure, named symptom and diagnosed human Parkinson population were never all tested together in the qualifying comparison. [Claim-level reasons](decisions.md) · [Ten-claim second read](a/ten-minimal-second-read.tsv) · [Per-source provenance](source-provenance-audit.tsv) · [Committed source fingerprints](source-content-fingerprints.tsv).

Native MCP validated the complete decision and family payload for every changed card. The integrated receipt has SHA-256 `a3e66637cb68cbd1c9b9f82f5722334eabafccd84053d37dc3fe714d6807b1e3`. Earlier receipts preserve the originally submitted comparisons. The informative comparison includes 18 rats for 0212, 60 people for 0363, 30 rats for 0508 and nine mice per assay for 0755. The 2024 beetroot abstract and fecal figure disagree on how the researchers administered loperamide. Both identify oral beetroot juice. [Final receipt](oracle-integrated-draft.tsv) · [Before the complete corpus review](oracle-integrated-draft-before-full-corpus.tsv) · [Before the earlier scoped source transfers](oracle-integrated-draft-before-cultural-transfer.tsv) · [Before comparison sizes were corrected](oracle-integrated-draft-before-comparison-n.tsv) · [Beetroot source locators](c/0508-comparison-counts.tsv).

## Search coverage

The first-pass Oracle coverage ledger records 883 partial local leads and three unavailable questions at catalog revision zero. Repeated lookups after refresh belong to those same questions. The independent pinned-Git scan processed 60,384 text files and recorded 14,048 eligible claim–document matches. These matches supplied leads for source review. [Oracle and archive methods](ORACLE.md) · [First-pass receipts](oracle-baseline.tsv) · [Prioritized archive screen](git-archive-title-leads.tsv).

The PubMed exposure searches returned 414 unique titles for screening across 36 ingredients. ClinicalTrials.gov searches yielded 19 distinct registrations. The central symptom-specific Europe PMC pass attempted 886 distinct queries. Three initial failures recovered on retry. Of the final responses, 852 contained zero records and 34 contained one or more. The 34 unique returned records contributed 47 claim–source associations. Each has a source-specific screen. The cohort packets document additional searches for the actual preparation and symptom, including searches without a Parkinson population restriction. [PubMed screening](pubmed-title-screen.tsv) · [Registry review](registry-screen.tsv) · [Europe PMC screens](epmc-title-screen.tsv) · [Retry ledger](epmc-retries.tsv).

The source register includes controlled human interventions, case reports, animal experiments, compositional studies and trial protocols. The Bot clinical report and Mocking formulation study concern the same 25 randomized participants. A registry, data supplement and journal report can also describe one comparison. Four dated records were filed in the cultural collection. The separately filed asparagus patent is an inventor's account. [Source register](source-provenance-audit.tsv) · [Source-to-claim index](source-claim-map.tsv) · [Public-page screening](cultural-page-screen.tsv).

The native baseline subset contained 2,118 checked-in files. The stock server read all 558 distinct cited files in 814 pages, matched the captured bytes and pinned blobs for every read, and returned 1,082 exact matches for 1,276 identifier lookups in this subset. Five identifier namespaces used lexical fallbacks. The 324 cultural and conversation searches across 36 foods produced 615 ranked paths. [Native subset receipt](oracle-subset-verification.json) · [Paged source checks](oracle-subset-source-reads.tsv) · [Identifier checks](oracle-subset-exact-ids.tsv).

The native cultural screen traced 272 food and source pairs to 221 pinned paths. 53 pairs had a previous symptom-specific text match, and 219 came from broader name or alias searches. Two historical texts describe a shared traditional restriction for beef and melancholia (0478). A caregiver's account names blueberries, other foods and increased walking in the same fatigue observation (0717). The scorecards retain the attribution limits. [Cultural source and reviewer index](native-cultural-screen-index.tsv).

For all 886 target claims, the scoped clinical catalog returned 3,289 ranked matches in 5,969 searches. Of 929 distinct clinical claim and source pairs, 642 had appeared in the pinned text scan and 46 others were already assessed. A reviewer inspected all 52 underlying publications or archive records across the 241 additional pairs. The ground-beef crossover recorded a null constipation item among healthy adults. The depression studies used rapeseed-containing comparator capsules during antidepressant treatment. Neither established the frozen claim in Parkinson disease. [All clinical queries](oracle-scoped_pairs-searches.tsv) · [Native coverage](oracle-scoped_pairs-verification.json) · [Manual second reads](oracle-scoped_pairs-manual-source-screen.tsv).

The official statement apply, verify and summary commands each validated all 1,000 frozen claims and the 2,000 original external-query records. A replay of the published procedure reproduced all 152 complete cards, 788 family rows and 267 claim-study changes. The installed-ledger, research-status and statement checks passed. [Native ledger replay output](native-ledger-replay.txt).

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

## Scientific commit and frozen inputs

The first scientific review was committed locally at `859988c5aadad4ac0098873316cb9141b0255011`. Its cumulative 546 changed paths from the frozen baseline include 144 generated statement verdict sections, five canonical ledgers, four round reports, 128 dated research records, 23 chronological indexes, two coverage tables, the cultural graph mapping, the receipt byte-preservation rules and 238 review-packet files. This audit records the stock launcher results against that scientific revision. [Changed paths](changed-files.tsv) · [Checkpoint history](checkpoint-history.tsv).

All seven rounds match their pinned freeze hashes. The six follow-on rounds preserve all 5,930 reservations and 18 input hashes. Their union with Round 1 contains 6,930 distinct pairs. All 1,000 physical Round 2 statement prefixes match the freeze. Its SHA-256 is `b90e6cdcd54abc4c1522cf4d5d68a42e8d7eb531bf5e8b8df49529082b6648db`. A separate keyed comparison confirmed that the 114 already directional claims retained every statement and assessment row. All 2,000 original Round 2 external-query records are intact. [Frozen integrity](frozen-integrity.tsv) · [Canonical comparison](canonical-delta-audit.json).

All 128 source fingerprints matched the first scientific revision. 98 captured files match the Git bytes directly, and the remaining 30 match after the documented Windows line-ending conversion. The study assessments directly cite 127 registered notes, the scorecard families directly cite 124 and one companion composition result is cited in the assessment narrative. All 308 newly introduced relative documentation links resolved at the first scientific revision. [Source fingerprints](source-content-fingerprints.tsv) · [Source and claim links](source-claim-map.tsv) · [Documentation links](local-links.tsv).

## Stock series and claim entry points

At the first scientific revision the stock series verifier loaded all six expansion rounds in the E-drive worktree. It verified 5,930 expansion statements, each expansion freeze digest and the 6,930-pair union at the scientific revision. Its stdout matched the earlier successful run byte for byte. [Scientific-revision run](b/native-series-scientific-revision.txt) · [Earlier checkpoint](b/native-series-verification.txt).

The commit-bound comparison at the first scientific revision independently reproduced the physical canonical fingerprint `33c775ae376307b69833deecba3f76df0c19822c6f06e73906b7c6113a5d9582`. The keyed comparison covers 1,000 scores, verdicts and statements, all 3,569 claim-study assessments, all 3,547 family rows and all 2,000 original external queries. [Committed audit](canonical-delta-audit-committed.json) · [Installed-file audit](canonical-delta-audit.json).

The stock MCP launcher returned all 886 eligible claims and 114 controls at the reviewed SHA while the source index writer held the archive lock. All 1,000 displays, verdicts, confidence anchors, symptom directions and tiers matched the committed data. The independently reconstructed payloads matched all 3,547 family rows. The subsequently refreshed source archive has its own retrieval checks. [Pre-refresh publication check](oracle-publication-pre-refresh.json) · [Eligible results](oracle-committed-pre-refresh.tsv) · [Control results](oracle-controls-pre-refresh.tsv).

## Full archive discovery at the first scientific revision

The ordinary E-drive source catalog at revision 2 indexed all 60,506 supported research documents and 1,871,718,351 source bytes. Native membership matched Git for every path, and SQLite passed its integrity check. The default cache copy matched SHA-256 `063783b373d0ff88aff3b3cb08a9c70d2f6ec63475c72d33c2a830320bb2c844` before the ordinary refresh. The stock launcher returned the scientific commit and passed all 1,000 published scorecard checks after the refresh. [Native inventory](oracle-refresh-inventory.json) · [Physical E cache verification](oracle-cache-copyback.json) · [Post-refresh publications](oracle-publication.json).

The native server read 716 different source files over 989 pages, including every one of the 128 reviewed notes. All returned bytes matched the physical sources. Comparing those files with Git gave 106 exact byte matches and 610 verified Windows newline conversions. The exact-identifier plan contained 1,448 distinct requests. All reviewed notes appeared under the expected title or category. 86 notes also resolved to their own location through the native exact-identifier index at this checkpoint. The source crosswalk records the other retrieval routes. [Native source reads](oracle-refresh-source-reads.tsv) · [Identifier crosswalk](oracle-refresh-source-crosswalk.tsv) · [Full native verification](oracle-refresh-verification.json).

All 6,425 planned queries returned their complete ordered result pages, totaling 47,499 ranked matches. After prior citations and earlier screenings were reconciled, 8,798 additional clinical claim and source pairs remained. Of these, 242 had relevant intervention, comparator or measurement cues in the body and a further 25 came from independent bibliographic screening. These 267 pairs span 148 sources and 94 frozen claims. Broad nonpriority matches retain their documented screening categories. [Full query results](oracle-refresh-searches.tsv) · [Clinical routing](oracle-full-fts-group-queue.tsv) · [Routing counts](oracle-full-fts-group-queue.json) · [Cultural screenings](oracle-refresh-cultural-candidate-screen.tsv).

## Browser and study viewer at the first scientific revision

The stock Pages builder completed locally on the E-drive worktree at `859988c5aadad4ac0098873316cb9141b0255011`. Its model reproduced every frozen field, verdict, score, rationale, research status and all 3,569 study assessments for the 1,000 Round 2 claims. The search export covered 60,506 research documents. In Microsoft Edge, the ingredient pages for claims 0508, 0475, 0463 and 0401 displayed their expected tier and supporting study views. Through the live repository source viewer, Edge opened the Hess crossover text for 0475 and the Ayari rat experiment for 0508. [Model comparison](c/stock-browser-859988c5/model-verification.json) · [Four ingredient screens](c/stock-browser-859988c5/static-edge-verification.json) · [Live study text reads](c/stock-browser-859988c5/live-source-reader-verification.json) · [Four stock command exits and end-of-run revision](c/stock-browser-859988c5/stock-command-exits.json) · [Post-model MCP launcher](oracle-smoke-after-first-pages-model-launcher.json).

## Evidence added after the complete native archive search

Reviewers read all 267 prioritized claim and source pairs across 148 sources and 94 claims. A further 8,531 clinical pairs received a recorded routing reason. In 7,169, the matching text identified no study-specific food and endpoint. In 1,362, it lacked a study-specific link. [Pinned source and reviewer lines](full-fts-screen-index.tsv) · [Initial routing and counts](oracle-full-fts-group-queue.json).

The complete archive pass added 23 claim–study rows and 22 source-family keys across 21 affected claims relative to the first scientific revision. Existing rows amended during this pass included 0 study rows and 0 family rows. The ten weakest-tier directional verdicts and their confidence anchors survived this pass. [Exact keyed changes](full-archive-transfers.tsv) · [Draft before these transfers](oracle-integrated-draft-before-full-corpus.tsv) · [Complete reviewed decisions](oracle-integrated-draft.tsv).

The new material included two outcomes from the same Mediterranean diet and mixed-nut cohort, apple products used as a drug vehicle or swallowing stimulus, mixed-meat comparison meals, and mouse mushroom anxiety results that varied by time or subgroup. In 17 healthy men, milled sugarbeet fiber and wheat bran increased stool mass versus the usual diet. Transit times were similar across diets. The controlled rat juice study supplies the only signed family for the roasted-beet constipation claim. [Almond review](a/full-native-primary-screen.tsv) · [Apple review](b/full-native-primary-screen.tsv) · [Meat and beet comparisons](c/full-native-primary-screen.tsv) · [Independent beetroot read](a/0508-lampe-second-read.tsv) · [Mushroom and canola review](e/full-native-endpoint-checks.tsv).

Of the 123 new source-note files, 114 primarily describe 118 original research reports. Of the other nine, four document public accounts, one a patent case narrative, two protocols, one a registry and manufacturer result account, and one a companion dataset. Eight of the 114 files concern papers explicitly matched in the earlier archive. Four files each describe two original reports. Nine existing notes were amended. Shared participants, reports from the same trial and previously filed primary papers prevent interpreting 118 as a count of new independent studies. [Classification and method](b/source-register-report-types.md) · [Source-by-source classifications](b/source-register-report-types.tsv).
