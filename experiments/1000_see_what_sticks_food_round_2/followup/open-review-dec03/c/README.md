# Barley through black pepper

The pinned Round 2 verdict ledger at `cfd091baea45e595f08a715b40ddd5591bdb0aac` has 188 Unknown claims among IDs 0400 through 0612. All 188 had research status `researched` and a recorded open scorecard. The frozen claim text and ingredient/preparation pairing govern each decision.

| Ingredient | Claims |
| --- | ---: |
| Barley | 27 |
| Basil | 14 |
| Bay leaf | 22 |
| Beef | 31 |
| Beetroot | 24 |
| Bell pepper | 25 |
| Black beans | 29 |
| Black pepper | 16 |

## Claim decisions

`dispositions.tsv` records the individual decision, named preparation, prior study fits, independent search references, proposed score and remaining question. There are 187 open proposals and one `minimal_signal` proposal. For 0508, fresh beetroot juice eased constipation outcomes in loperamide-treated rats. The frozen claim predicts worsening after roasted beetroot. The reviewed tier gives `Maybe False` at 50.005, with an explicit species and preparation gap. A second report from the same laboratory, a leaf-extract study, a food chemistry experiment, a human registry without results and a mixed-food patient account provide context. No isolated roasted-root comparison in people with Parkinson disease was identified.

The five `*-add.tsv` and `*-replace.tsv` files use the corresponding repository ledger headers. They contain 60 paired assessment/family upserts on 29 claims. There are 59 new study-to-claim assessments and one correction to the existing Honda 2025 family on 0420. Each cohort contributes at most one family per claim. The studies' separate outcomes stay attached to their own frozen claims. The 29 research-status replacements retain the baseline status and update the review trail. The other 159 dated dispositions retain their existing scorecard decisions. `new-source-index.tsv` lists 29 new repository source notes with publication, registry or first-person locators and inspection depth. The notes use original factual summaries.

Honda Figure 7 includes the SF-36 bodily-pain subscale. There was no statistically significant change for either cooked waxy barley cultivar or difference between cultivars on this domain. Both groups ate barley. The trial provides no barley-free comparator or Parkinson disease pain estimate. The corrected study and family retain the baseline PMID and family key. Another archived trial transiently favored barley beta-glucan-enriched bread for abdominal pain in post-polypectomy adults.

The archive also yielded a six-month lean red meat and exercise trial with null vitality and bodily-pain contrasts. A separate bundled DASH trial measured POMS tension, depression and fatigue; intervention-by-time differences were confined to anger, while greater red-meat consumption correlated with less depression across its arms. These studies and a prospective fatigue-component association in the Nurses' Health Study did not isolate cooked beef in Parkinson disease. The piperine rat studies distinguish fewer experimental rotating-rod falls from unmeasured spontaneous falls, rigidity and rest tremor. A black pepper extract countered experimentally induced wakefulness in mice without addressing excessive daytime sleepiness in Parkinson disease.

## Searches and validation

- `oracle-first.tsv` records the initial native MCP calls on the pinned repository. Assessed-claim searches succeeded. The primary checkout's archive catalog reported an incomplete refresh. The coordinating review records the separate, isolated archive and post-refresh checks. `oracle-identifiers.tsv` lists the requested targeted lookups.
- `sibling-transfer-audit.tsv` records the 510 existing assessment rows returned for other claims involving these eight ingredients. It preserves the original claim, study, source and fit and marks exact source-path reuse. The other claims cover different named endpoints from the eligible claims, so a sibling verdict cannot supply a directional vote.
- Each ID in `independent-nonpd-searches.tsv` has the exact Europe PMC expression, search date, REST endpoint, hit count and full PMID list. Searches covered all indexed MED records and used title-level ingredient and preparation aliases plus title/abstract symptom aliases. To replay a row, submit its `query` to the supplied endpoint with `format=json`, `pageSize=1000` and `cursorMark=*`. Follow the returned cursor when the total exceeds the retrieved page. All 188 completed, yielding 248 claim–title links and 223 unique studies. Date-dependent indexing can change a replay.
- `nonpd-title-inventory.tsv` and `nonpd-study-screen.tsv` record each retrieved title, PMID and inclusion, transfer or exclusion reason. Indexed records for PMIDs 21791216 and 6425344 supplied no abstract. MEDLINE headings identified a wood foreign-body complication in the former and biliary/colic differential diagnosis in the latter. The full subscription reports were unavailable for clinical detail. They supply no score direction.
- `complementary-searches.tsv` preserves 49 additional ranked search or source-inspection submissions. Its URLs are the surfaced locators. The provider supplied no exhaustive result totals. The central PubMed and ClinicalTrials.gov receipt keys appear in each disposition. The central review also owns its Parkinson-specific Europe PMC sweep and archive coverage.
- `oracle-validated-drafts.tsv` contains the 29 material scorecard proposals. `oracle-validated-all.tsv` contains a native `oracle_evidence_rubric` and `oracle_check_scorecard` replay of all 188 at the pinned revision, using keyed family upserts, including the Honda replacement. All 188 returned `valid_draft`. These files record draft validation at that revision. The parent checkpoint records verification of publication state at the reviewed revision.

- `archive-title-screen.tsv` records all 90 shortlisted claim/path matches for these ingredients (65 unique pinned paths) from the coordinating full Git archive scan. It records 31 matches to retained prior assessments, 11 matches to December assessments, one corrected previous assessment and 47 without an additional eligible family. Some studies were also transferred to closely related claim outcomes after source inspection. `archive-source-rechecks.tsv` records the original-source confirmations for the late transfers.
- `native-fixture-validation.tsv` contains exact strict compiler and executable commands, outcomes and recoveries. `native-fixture-source-integrity.tsv` verifies the 16 Pascal inputs against the pinned Git source. `culture-fixture-sources.tsv` verifies four exact cultural-note copies against worktree SHA-256 values. All six stock test suites passed, totaling 196 reported checks or counted unconditional test invocations. The stock two-argument cultural organizer can create directories and edit indexes on invocation. On an isolated fixture with four reviewed record copies it verified all four twice; the second run created no category guides or index links.

- `0508-comparison-counts.tsv` records the three source-level baseline, treatment and comparator decisions, including the two conflicting loperamide routes in the 2024 report and the leaf experiment's inconsistent fecal denominator. Only the 30-animal, two-dose root-juice contrast supplies a signed family. The 18 animals in the companion colitis comparison are retained as context.

The supplemental native catalog screen covers 94 ingredient/path pairs from 89 pinned source blobs, including 76 broad food-only discoveries and 18 prior claim-specific hits. The dated source-specific rulings are in `native-cultural-pair-screen.tsv`. Two related Persian dietetic publications contribute a single unmeasured historical family to 0478. The account of pain after a burger does not identify the meat species. The original Hess crossover supplies an eligible measured null indirect comparison for 0475. The corrected serving schedule and provenance are in `revised-existing-source-index.tsv`. Sauerbier collected both beef intake and NMSS attention/memory but explicitly omitted the food-specific comparison, contributing contextual data to 0473.

### Full native archive follow-up

[Supplemental results and denominators](full-native-addendum/README.md) cover the 154 additional claim/source pairs, the human sugarbeet-fiber trial and the two corrected licensed FINS summaries.
