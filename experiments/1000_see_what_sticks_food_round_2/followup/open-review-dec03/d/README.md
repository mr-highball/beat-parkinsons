# Black tea through broccoli

This packet reviews the 188 Round 2 claims marked Unknown for these seven foods at `cfd091baea45e595f08a715b40ddd5591bdb0aac`. On December 3, 2026, 187 remained open and one moved to a minimal indirect signal under rubric version 1. All 188 have a completed disposition.

| Frozen ingredient | Eligible | Remained Unknown | Maybe False |
|---|---:|---:|---:|
| Black tea | 17 | 17 | 0 |
| Black-eyed peas | 33 | 33 | 0 |
| Blackberry | 25 | 25 | 0 |
| Blueberry | 24 | 24 | 0 |
| Bok choy | 32 | 31 | 1 |
| Brazil nut | 32 | 32 | 0 |
| Broccoli | 25 | 25 | 0 |

## Claim and source records

`baseline.tsv` preserves the starting population. `dispositions.tsv` provides the frozen preparation and symptom, proposed clinical direction, truth of the frozen claim, old and new study families, comparison rationale, remaining evidence gap and search keys. The claim-level Parkinson population searches, ingredient-level PubMed searches, study registry queries, all-round Oracle assessments and pinned archive counts are in the parent packet. The EP- links are deterministic per-claim keys from the parent search script. The central epmc-queries.tsv records their retrieval status as that sweep advances. A study may have different relevance to different outcomes. Grouped titles, protocols, results and repeated reports from the same experiment count once per outcome.

`indirect-searches.tsv` records the exact complementary Europe PMC REST search for each claim on December 3. These searches allow other populations and named ingredient forms or compounds. Each row records the database count, retrieved count, pages, search time and completion state. `indirect-candidates.tsv` retains all 390 claim–record matches. `indirect-screen.tsv` records screening of all 378 distinct records, including individual exclusions, possible transfers and selected original-body inspections. Search terms and date bounds are in the query fields. `web-searches.tsv` records 151 additional ranked searches and result locators. Ranked search is time-dependent. These receipts preserve what was returned during this review.

`archive-leads.tsv` documents all 74 D claim/path matches selected by the parent packet's title and proximity triage. Of those, 43 were already cited in the baseline for that claim. The other 31 were screened against their pinned archive records. The full archive co-occurrence receipts and sibling Oracle results in the parent packet include the remaining lexical hits. `oracle-identifiers.tsv` supplies individual external study identifiers for native catalog lookup.

There are 65 new claim–study assessments, 59 new claim–family rows and 34 updated decisions and verdict rationales. Corresponding proposal files are `assessments-add.tsv`, `scorecard-sources-add.tsv`, `scorecards-replace.tsv` and `verdicts-replace.tsv`. `source-index.tsv` lists 29 new archive notes. Some expand an existing study with original methods or subgroup results. Their identifiers and provenance distinguish new notes from new studies. Notes contain factual summaries and the extent inspected. Source access limits are recorded where they affected adjudication.

## Material outcomes

- **0755** asks whether cooked bok choy worsens pain. One source family using authenticated pak choi whole-plant extract in mice reported fewer acetic-acid writhes and a longer thermal withdrawal latency following oral doses of 200 or 400 mg/kg. Each dose comparison involved six mice. Nine contributed across both dose groups and their shared vehicle in each assay. The separate active reference brought the full assay to twelve. Cross-assay reuse was unreported. The small animal experiment, concentrated preparation and evoked response support `minimal_signal / eases`. For the frozen worsening claim, that gives **Maybe False, 50.005**. A food-dose comparison with a clinical PD pain scale remains missing.
- **0665** remains Unknown. Two Nigerian cowpea pain papers share numerical results. The 2016 methods describe tobacco and disagree with the stated bean arms. In the 2017 tables, reported uncertainty does not support the claimed cooked-bean versus control significance. An independent cultivated cowpea bean extract reduced writhing in mice. The seed cultivar, extract-to-canned-food correspondence and Parkinson pain outcome remain unresolved.
- **0683** remains Unknown. The Riaz original table reports increased forced-swim immobility with blackberry fruit extract, which the authors interpret in terms of central nervous system depression. The newer berry comparison distinguishes a null Rubus arm from other genera. Drug-like sedation, acute assays and mixed underlying comparators limit inference about clinical depressed mood.
- **0717** remains Unknown. A nine-runner powder crossover reported less tiredness. Other mood, fatigue and exercise findings varied by population and endpoint. A caregiver described less fatigue after a four-ingredient blueberry drink and increased walking. The November 2010 report reuses the same cross-round family and remains distinct from a 2017 lifestyle account without a fatigue comparison. An adverse case involved several concurrent products. **0716** also remains Unknown. Secondary self-reported falls were planned in a separate blueberry-versus-date trial with 61 older adults, NCT05358210. No comparative falls result was found. The PD blueberry powder study NCT07720869 had no posted results.
- **0794** remains Unknown. A confirmed Brazil-nut aspiration outside PD and a forum account from a person with PD identify a texture-related hazard. Neither quantifies clinical change in dysphagia severity after roasted nuts. The selenium PD trial registration IRCT201101155612N1 supplies no reported rest-tremor observation for **0790**.
- The genetic PD study of black tea reports an association with an aggregate motor score in a defined LRRK2 cohort. The study and supplementary tables did not supply a black-tea comparison for the individual target symptoms. The green-tea survey's null apathy and hyposmia associations concern a different preparation. A retracted theaflavin experiment was excluded from directional support.

## Native validation

`native-draft-checks.tsv` contains the 188 independent native `oracle_check_scorecard` responses reduced to returned verdict, clinical direction, tier, score, counts, SHA-256 of both full TSV payloads and UTC check time. Each request included all baseline families plus the additions for the claim and its replacement decision, when applicable. The baseline native server reported the expected pinned revision. All 188 returned `valid_draft`. Claim 0755 had one easing and three context families. The parent review separately validates the combined canonical revision and its refreshed catalog.

The supplemental native cultural search yielded 52 ingredient/path matches covering 50 unique pinned texts. Individual dispositions and source identifiers are in `native-cultural-screen.tsv`. One previously archived caregiver account was added as context for 0717.

The full Oracle search yielded 14 additional claim/path matches across 12 source texts. Individual source arms and endpoints are recorded in `full-native-primary-screen.tsv`. Two studies already assessed against other frozen claims supply context for the broccoli cohort. For 0803, healthy poor sleepers received sprout-extract capsules, with no separately verified daytime sleepiness effect. For 0822, injected sulforaphane did not significantly improve stride length in spinal-injured rats. Both claims remain Unknown at 50. The two full-archive draft checks also appear in `full-native-draft-checks.tsv`, using the full scientific revision 859988c5 and its native rubric.
