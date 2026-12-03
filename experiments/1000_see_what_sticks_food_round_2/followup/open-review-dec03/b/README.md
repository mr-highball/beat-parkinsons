# Round 2 review for IDs 0194–0399

This packet follows the 186 claims whose published verdict was Unknown in the frozen interval at revision `cfd091baea45e595f08a715b40ddd5591bdb0aac`. Their baseline research status was researched and all had a v1 open scorecard at 50. IDs elsewhere in the interval already had a directional verdict and fall outside the review queue. The published Round 2 files and the separate Round 1 follow-up are the basis of comparison.

| Ingredient | Reviewed | Remain Unknown | Maybe True | Maybe False |
| --- | ---: | ---: | ---: | ---: |
| Apple | 24 | 22 | 1 | 1 |
| Apricot | 30 | 30 | 0 | 0 |
| Artichoke | 30 | 30 | 0 | 0 |
| Arugula | 28 | 28 | 0 | 0 |
| Asparagus | 26 | 25 | 0 | 1 |
| Avocado oil | 22 | 21 | 1 | 0 |
| Banana | 26 | 26 | 0 | 0 |
| **Total** | **186** | **182** | **2** | **2** |

## Retrieval and adjudication

The repository Oracle's `oracle_query` all-round assessed scope was reached through stdio JSON-RPC for all seven ingredients. The revision matched the pinned baseline. The central all-round and archive receipts live one directory above this packet. The seven ingredients had 275 sibling assessment rows across other assigned claims. Studies reused across endpoints keep the same family identity within each claim. The first ingredient-specific reference search preceded independent literature discovery. The central PubMed, Europe PMC, registry and archive records cover the full queue. This packet adds independent web discovery and original-source adjudication.

`searches.tsv` gives 42 ingredient-by-symptom-group searches and the symptoms served by each exact query. `hits-*.tsv` retain 224 returned title/URL pairs across all 42. Two avocado-oil requests yielded no usable title/URL pairs. The provider gave no exhaustive hit count or pagination. All returned titles were screened and selected candidate records were opened. The 55 supplemental queries in `detail-searches.tsv` include native-language phrase searches and citation tracing. Four received rate-limit responses. Seven searches share a provider batch response and carry a common result key. `detail-results-*.tsv` records parseable title/URL lines from those responses. Ranking changes and failed retrievals leave residual search uncertainty. Search and review date 2026-12-03 UTC.

Four minimal signals came from distinct families. The native rubric rejects signed rows with remote outcome or attribution fit. The patent account keeps its remote attribution grade. The two named exercise groups permit partial attribution for the oil study, with low reliability. For **0195**, a named apathy change in an unblinded Alzheimer apple-juice pilot opposes the frozen worsening direction. No individual NPI domain reached significance. The prior attribution grade for this same study was retained. For **0212**, reduced imposed-posture immobility in juice-treated rats gives a partial rigidity proxy. For **0338**, an original Chinese trial describes lower tongue pain with a medicinal asparagus capsule added to background therapy. For **0363**, separately reported pain changes in two knee arthritis groups receiving exercise permit a limited comparison of an avocado-oil softgel with multivitamin. Oral preparation and population gaps preclude a Parkinson treatment conclusion.

Among the open claims, the Wreen patent gives a single account of signature writing with steamed tips, variable drinks and meal timing. Its 14 dinner repetitions describe attenuated responses, and attribution remains remote for grilled-asparagus dexterity. The Takanari Table 3 attention outcomes were inconclusive despite the favorable composite-memory primary result. Ogunnoiki's peel-only intervention worsened catalepsy but supplied no test of edible banana flesh. Sim's mixed-fruit and banana subgroup results concern fall-related hospital admissions in older women. An artichoke absorption study identifies chlorogenic acid after steaming. Functional results after different coffee-phenolic mixtures do not establish a culinary artichoke effect. The apple/levodopa case and applesauce pharmacokinetic study have no measured OFF duration. These findings and limits are indexed to their individual claims in `dispositions.tsv`.

## Files and integration

- `baseline.tsv` pins the eligible IDs, preparation, direction, existing source families and open gaps.
- `dispositions.tsv` records each of the 186 exact claim outcomes. `disposition-updates.tsv` contains the 22 rows with new material assessments.
- `scorecards.tsv`, `verdicts.tsv` and `research-status.tsv` use the canonical table headers and are keyed by four-digit claim ID. The first two have 22 rows. Research status has 186 rows, retains prior search codes and records the date and added search trail. Baseline local verdict fields were preserved.
- `assessments.tsv` and `scorecard-sources.tsv` each contain 32 rows. Upsert by (id, study) or (id, family), respectively. Four rows in each replace the corresponding pinned keys for Remington 0195, Takanari 0320, Shen 0338 and Cervantes-Paz 0363. The other 28 are additions.
- `index-additions.tsv` identifies 11 new factual research summaries with period, exact source path, identifier, date precision and locator. `source-addenda.tsv` provides five original-source updates against archived paths. The separate apple/levodopa conversation was added centrally and is referenced here.
- `draft-validation.tsv` is the native Oracle MCP pre-integration receipt for all 22 changed scorecards with their complete merged family tables. The central refresh and frozen-file checks are separate from this baseline-pinned draft check.

All included research records are independent factual summaries. The packet stores source locators, data checks and original factual summaries. The Chinese report has issue-level date precision, the Prameela article has month precision, and the early Yao database date is distinguishable from its verified journal issue.

## Verification

The 186 IDs, ingredients, preparations, symptom names and directions matched the pinned freeze. All 42 search keys resolved. All assessment references existed in the worktree, all 11 new source records were nonempty and all five exact addenda were present. The five proposed canonical table headers matched the pinned schemas, with no repeated claim–study or claim–family keys. The 22 complete-family Oracle drafts passed. The nine round inputs compared against the pinned Git contents were `freeze.tsv`, `freeze.sha256`, `input-hashes.sha256`, `assigned-pairs.tsv`, `series-pairs.tsv`, `ingredients.tsv`, `symptoms.tsv`, `queries.tsv` and `seed.txt`. This content comparison normalized Windows line endings. The central integrity and post-refresh Oracle receipts address the integrated revision.

`second-read-other-candidates.tsv` reviews the six proposed directional claims from the other cohorts against original results or previously inspected originals. It records the preparation, dose, outcome, remaining gaps, exact locators and searches. These six rows are independently read proposals outside this packet's 186-claim count.

## Late archive cross-check

After the full pinned-blob co-occurrence scan finished, 3,802 claim–file occurrences in the 186-claim interval were revisited. The ingredient names, botanical aliases and common route or derivative terms were matched against filenames. This identified 36 distinct ingredient–file records, including 18 archival records already linked to one or more of the matching claims. Each is screened in `archive-title-screen.tsv`. The complete co-occurrence counts and blob/path inventory reside in the shared packet and build receipts. This supplementary title filter does not imply all 3,802 files underwent a second full-text read. Separate noteworthy trials were retained at their existing dispositions, including the apricot-juice tasting and the concentrated asparagus-extract apathy subitem (P=.058).

The shared archive title and Parkinson/outcome-proximity pass identified 60 claim–path pairs in this interval, covering 37 claim IDs and 49 unique paths. Each pair has a second-read disposition in `archive-proximity-screen.tsv`, including exact baseline paths and blob identifiers. Twenty-two pairs were already linked to the exact claim. The other 38 were screened for exposure, actual outcome and independence. For example, the starch intervention in the review cited as PMID 35923300 concerned obese rats and measured intestinal bacteria and biochemical indices. The original study is Fu et al., DOI 10.3389/fbioe.2021.575724. The proximity pass supported no additional directional change.

## Native cultural archive coverage

The cultural catalog returned 55 food and path combinations for these seven ingredients. The 51 distinct files were read from the pinned Git objects. Of the 55 combinations, 46 came from the broader food search and nine had already matched a claim-specific archive search. Each row in `native-cultural-candidate-screen.tsv` records the exact source object, preceding assessment links, actual preparation and population, reported outcome and decision. Repeated summaries from the same forum thread were identified. Several firsthand bowel reports concern already rated constipation claims. Blended meals, dietary advice, botanical namesakes and different measured outcomes provided no additional direction for the eligible claims.

## Comparison denominators

The final B input counts 18 of 30 animals for 0212, comprising two juice dose groups and their shared haloperidol control. For 0363, 60 of 90 patients contributed to the avocado oil and multivitamin exercise-matched comparison. Separate reference arms were excluded. The original studies and pinned Round 1 examples 0983 and 0662 support this convention. The two exact corrected input tables and both native MCP responses are in `contrast-denominator-mcp.json`. Both remained at the minimum easing tier.

## Full native primary archive review

The full native archive queue at scientific revision 859988c5aadad4ac0098873316cb9141b0255011 returned 33 B claim and source pairs from 26 distinct source paths. All pair keys, paths and Git blob IDs match the shared queue. Each screening decision appears in `full-native-primary-screen.tsv`. The 18 actual rows stored in the first-window file are all included in the final 33.

Three additional unsigned family assessments are proposed. In 0214, ampreloxetine was delivered in filtered apple juice during the inpatient study, which did not estimate a separate apple effect. For 0221, the measured Parkinson lunch study used apple puree and related existing dysphagia to overall energy intake. Its null for puree intake across groups is a different comparison. For 0380, an existing paraquat mouse study reports a null for peel extract on forced rotarod fall latency. The experiment did not measure whether raw edible pulp affects spontaneous falls.

The resulting B proposal contains 35 assessment rows, 35 source-family rows and 24 scorecards. All three revised full family groups passed native MCP validation at this scientific revision, with Unknown and anchor 50. Exact inputs and outputs are in `full-native-primary-scorecard-validation.json`. Cumulative claim dispositions remain two Maybe True, two Maybe False and 182 Unknown from 186 reviewed. Both human primary publications and the animal source note were already in the pinned archive. This supplemental check added no new research files.

