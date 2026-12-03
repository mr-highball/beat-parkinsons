# Round 3 cohort C evidence review

The frozen baseline at `b5f30272582763c91365d45b4f356f9f53dd67b2` contains 180 eligible Unknown claims for these eight ingredients. All 180 have an individual disposition. Fifty-seven cards have proposed assessment or family changes. The other 123 retain their previously published open cards. None of the 180 met the rubric for a directional claim effect after this review.

| Ingredient | Eligible claims |
| --- | ---: |
| Cayenne pepper | 18 |
| Celery leaf | 15 |
| Celery seed | 24 |
| Celery stalk | 28 |
| Chives | 22 |
| Cilantro | 23 |
| Coriander seed | 27 |
| Dill seed | 23 |

## Claim decisions

`initial-claim-queue.tsv` preserves each original statement, target outcome, direction and baseline gap. `dispositions.tsv` records applicability, competing evidence, reproducible search references and the remaining gap for each ID. The three proposed tables use the canonical Round 3 schemas. The 77 assessment/family changes comprise 52 added claim–family links and 25 corrections to existing links. The study map records each pairing and the observation made in that source. An observation may be favorable, adverse, mixed or null while the clinical food claim remains open. Studies reused on separate claims retain their cohort identity.

- The Monash chive guidance has no observed clinical outcome. Twenty-two existing chive families previously coded as null now record an unreported effect.
- The original report of hyperthyroidism after concentrated dried celery leaf did not report anxiety, depression or insomnia. Three existing source families now retain the endocrine adverse observation and mark those target outcomes as unreported.
- Two independent mouse experiments using dietary capsaicin reported opposing depression-like responses in different disease models. A controlled older-adult Capsifen comparison had a null depression-subscale interaction. A cross-sectional spicy-food survey reported higher odds of depressive symptoms in the high-frequency category. Its unidentified seasoning, the non-Parkinson models/populations and differing preparations prevent attribution to ground cayenne in Parkinson disease.
- A raw celery-and-chia account described improved regularity under a combined routine. Actual chewing of celery increased salivary flow relative to parafilm in healthy volunteers. Neither observation establishes cooked stalk effects on constipation or clinical drooling.
- Coriander leaf/branch safety, living coriander plants and distilled seed oil are represented by separate sources. In an elderly-adult seed-oil inhalation study, proofreading speed and productivity improved, whereas accuracy and a missing-letter task showed no between-group difference. The source does not measure a meal or clinical Parkinson impairment.

## Search and validation records

The stock Parkinson’s Oracle rubric and all-round clinical/ingredient records were obtained before independent literature searches. `oracle-first-pass.tsv` records the native baseline provenance for the eight foods. The pinned archive lookup returned 3,029 ingredient/claim/path routes spanning 592 unique Git source paths. `native-archive-lexical-screen.tsv` records that broad lexical screen. `archive-candidate-decisions.tsv` gives claim-specific decisions for 383 candidate pairs spanning 142 sources. `oracle-routed-source-decisions.tsv` reconciles the 62 clinical and 27 cultural prioritized routes. The separate 77 food/path cultural screens cover 41 unique texts, accompanied by 14 targeted cultural/heritage searches. Some sources appear in more than one search or queue.

The 149 independent PubMed queries returned 635 distinct records. The record-level screen also includes nine citation or accession checks. It distinguishes title/abstract triage from study-specific interpretation, records exact retrieval keys and links material studies to claim IDs. The historical baseline is checked against prior source paths, compound IDs and other family keys, including sources whose archived note uses an abbreviated name. Sixteen ClinicalTrials.gov queries and 101 unique records have search and arm/outcome screening receipts. Registration alone supplies study design; published or posted outcomes are needed to interpret results.

`central-europepmc-screen.tsv` records the claim/record routes supplied by the central Europe PMC search. All 360 scheduled central searches for these 180 claims completed. Their final feed returned 13 distinct records over 18 claim/record pairs. All 18 were screened, including the prior dill seed dysmenorrhea and two Parkinson odor-test reports. The additional central records required no scorecard changes. A separate reranking of the historical archive tail yielded one previously screened TRPV1-genotype source for 0161 and zero new C candidate pairs.

`source-register.tsv` records 21 canonical note postimages, including 15 new notes and six amendments. It gives identifiers, publication dates, source URLs, baseline Git blobs for amendments, byte counts and SHA-256 readback. New notes use original factual summaries. The existing licensed excerpts and case-report attribution remain in their canonical source notes.

`mcp-draft-validation.tsv` contains the stock validator output for all 57 edited cards, covering 372 complete families. All 57 returned Unknown. The published-revision MCP and user-facing Pages checks are tracked centrally.
