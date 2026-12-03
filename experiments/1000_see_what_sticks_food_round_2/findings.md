## Findings and limits

### December 3 evidence review

The review began with 886 Unknown claims. All 886 have a December disposition. The published v1 rubric supports 4 new Maybe True and 6 new Maybe False classifications. 876 remain Unknown. The earlier 114 directional claims were outside the reassessment cohort.

152 scorecards have revised evidence or rationale. The study ledger adds 254 claim–study comparisons and updates 13 existing comparisons across 152 claims. The dated bibliography links 123 new source notes and 9 revised notes. The same paper can inform several distinct questions, and repeated reports from a cohort count as a single underlying comparison.

The [individual dispositions](followup/open-review-dec03/dispositions.tsv) give each frozen preparation, symptom, question direction, search receipts and remaining gap. The [directional decisions](followup/open-review-dec03/decisions.md) link to the current statements and explain the limits of each result. The [chronological source index](followup/open-review-dec03/source-records.md) links the records used in the reassessment.

#### Current outcomes by frozen food category

| Frozen category | Maybe True | Maybe False | Unknown | Total |
| --- | ---: | ---: | ---: | ---: |
| food | 49 | 54 | 704 | 807 |
| herb | 1 | 3 | 36 | 40 |
| oil | 2 | 0 | 57 | 59 |
| spice | 9 | 6 | 79 | 94 |

### November benchmark

These counts and examples describe the November review, pinned at the December 1 commit `cfd091baea45e595f08a715b40ddd5591bdb0aac`. The original ledgers and benchmark text can be inspected with `git show cfd091baea45e595f08a715b40ddd5591bdb0aac:experiments/1000_see_what_sticks_food_round_2/findings.md`. The links below open the current worktree. December outcomes appear above.

All 1,000 frozen Round 2 claims (`0001`–`1000`) have been researched using the Oracle-first workflow, Round 1 evidence transfer, 2,000 neutral Europe PMC queries ([queries.tsv](queries.tsv)), live PubMed and ClinicalTrials.gov v2 sweeps, and inclusive cultural/traditional/public forum collection, and every claim carries a validated v1 evidence scorecard ([scorecards.tsv](followup/scorecards.tsv)) and completion audit row ([research-status.tsv](followup/research-status.tsv)).

Round 2 spans 36 unique ingredients (9 pantry-expansion foods appearing across all 33 symptoms plus 27 shared Round 1 exposures covering their non-overlapping reserved symptoms). Raw cross-round percentages are not directly comparable to Round 1 without category and ingredient standardization: Round 2 contains `807` food, `94` spice, `59` oil, and `40` herb claims.

| Verdict / Tier | Count | Notes |
| --- | ---: | --- |
| `Maybe True` | 57 | Directional evidence aligns with frozen hypothesis direction |
| `Maybe False` | 57 | Directional evidence opposes frozen hypothesis direction |
| `Unknown` (`Unknown (Researched)`) | 886 | The November search found no defensible net directional lean (`open`, anchor `50`) |
| **Total frozen claims** | **1,000** | `500` frozen `reduces` / `500` frozen `worsens` |

By v1 scorecard tier and direction:
- **`limited_clinical_link` (anchor `51`):** `4` claims (`2` easing leans, `2` worsening leans)
- **`minimal_signal` (anchor `50.005`):** `110` claims (`108` easing leans, `2` worsening leans)
- **`open` (anchor `50`, displayed as `Unknown (Researched)`):** `886` claims
- **Symptom breadth:** `114` directional claims across `20` distinct symptoms and `27` ingredients (`9` ingredients remained `100%` `Unknown (Researched)`: `adzuki beans`, `allspice`, `amaranth`, `avocado oil`, `black beans`, `black-eyed peas`, `bok choy`, `canola oil`, `cantaloupe`).
- **Category breakdown:** `food` (`47` Maybe True, `50` Maybe False, `710` Unknown / `807` total), `spice` (`8` Maybe True, `4` Maybe False, `82` Unknown / `94` total), `herb` (`1` Maybe True, `3` Maybe False, `36` Unknown / `40` total), `oil` (`1` Maybe True, `0` Maybe False, `58` Unknown / `59` total).

#### Highlighted checked v1 findings

- **Cooked beef and Parkinson daily OFF time ([0476](statements/0476.txt), Maybe False, 51 — limited clinical link, worsens):** Direct Parkinson clinical protein-redistribution and levodopa-competition studies demonstrate that large neutral amino acids from daytime meat/protein meals impair levodopa transport and worsen motor fluctuations / OFF time (opposing the frozen `reduces` hypothesis), while protein redistribution improves ON/OFF stability.
- **Brewed black tea and Parkinson daytime sleepiness ([0618](statements/0618.txt), Maybe False, 51 — limited clinical link, eases):** In the 2012 double-blind caffeine trial in Parkinson disease (PMID 22855866, 61 participants), the primary intention-to-treat Epworth Sleepiness Scale estimate was −1.71 points (95% CI −3.57 to 0.13). The per-protocol scale result and global impression favored caffeine. The baseline assessment used infusion chemistry to connect caffeine to brewed black tea. The trial tested caffeine capsules. [Postuma et al., original 2012 trial](https://pubmed.ncbi.nlm.nih.gov/22855866/).
- **Brewed black tea and Parkinson muscle rigidity ([0631](statements/0631.txt), Maybe True, 51 — limited clinical link, eases):** Same Parkinson randomized caffeine literature reports modest UPDRS motor/rigidity improvements linked to brewed black tea via chromatography, tempered by longer-term follow-up uncertainty (`Postuma 2017`) and isolated-caffeine exposure indirectness.
- **Brewed black tea and Parkinson dyskinesia ([0622](statements/0622.txt), Maybe False, 51 — limited clinical link, worsens):** Longer-term Parkinson randomized caffeine trial follow-up (`Postuma 2017`) and clinical reports associate chronic higher caffeine intake with increased dyskinesia severity, opposing the frozen `reduces` hypothesis.
- **Brewed black tea worsening leans at minimal signal ([0629](statements/0629.txt) insomnia severity, [0641](statements/0641.txt) urinary urgency frequency, both Maybe False at `50.005`):** Clinical caffeine sleep-disruption and bladder-irritant/urgency trials bridged to brewed black tea oppose frozen `reduces` hypotheses, demonstrating balanced two-sided scoring when evidence leans adverse.
- **Beetroot (`9` minimal-signal easing leans across `0504`–`0536`):** Nitrate-rich beetroot juice trials and rodent motor/mood studies support minimal easing leans across executive function, fatigue, walking slowness, and related domains while strictly preserving null human motor/orthostatic trials and non-PD population limits.
- **Brown rice (`9` minimal-signal easing leans across `0829`–`0858`):** Human randomized trials of cooked brown rice, ultra-high hydrostatic pressurized brown rice (`Matsuzaki 2025` `PMID:40901038`, `Kuroda 2019` `PMID:31619653`), and rice bran/germ extracts (`Huh 2025` `PMID:40409466`, `Um 2019` `PMC6710429`, `Jung 2020` `PMC7606135`) support minimal easing leans across apathy, anxiety, constipation, daytime sleepiness, depression, executive function, fatigue, insomnia, and pain, tempered by preparation and non-PD transfer limits.
- **Buckwheat groats (`8` minimal-signal easing leans across `0890`–`0919`):** Controlled human and PD-model rutin/buckwheat studies support minimal easing leans across anxiety, bradykinesia, constipation (`PMC10815896`), depression, executive function, fatigue, pain (`PMID:28582812`), and postural instability, while preserving null/mixed findings (`White 2026` `NCT07245784`) and diabetic neuropathy case cautions.
- **Broccoli and Brussels sprouts (`6` minimal-signal easing leans each):** Randomized human sulforaphane/broccoli-sprout trials (`Yanaka 2018` `PMID:29371757`, `Ghazizadeh-Hashemi 2021` `PMID:34033171`, `Nouchi 2022` `PMID:35966784`, BRIO `NCT03878368`) and PD mouse models (`Zhou 2016`, `Morroni 2013`, `Xie 2026`) support minimal easing leans across anxiety, bradykinesia, constipation, depression, pain, and postural instability, while preserving GI flatulence context and keeping bundled broccoli-seed tea reports contextual.
- **Additional minimal-signal easing leans (70 claims at `50.005`):** Black tea contributed eight, and the other 62 spanned `apple` (`7`), `almond` (`6`), `black pepper` (`5`), `blueberry` (`5`, with opposing `Velichkov 2024` preserved), `anise seed` (`4`), `asparagus` (`4`, incl. `Misu 2026` `PMID:42571331` EEG sleep RCT), `banana` (`4`), `barley` (`4`), `annatto` (`3`), `artichoke` (`3`), `basil` (`3`), `blackberry` (`3`, incl. `Zhang 2023` NHANES sleep `PMID:38140374`), `beef` (`1` easing), `butternut squash` (`2`), `button mushroom` (`2`, strictly *Agaricus bisporus* only), `almond oil` (`1`), `apricot` (`1`, flesh separated from cyanogenic bitter kernels), `arugula` (`1`), `bay leaf` (`1`, *Laurus nobilis* only), `bell pepper` (`1`, capsaicin-free sweet *Capsicum annuum* only), and `Brazil nut` (`1`).

#### Key exclusions, safety boundaries, and open findings

- **Strict botanical and preparation boundaries:** Excluded toxic cyanogenic bitter apricot kernels (`PMID:25708890`, `PMID:39207944`) from culinary dried apricot flesh; separated sweet bell pepper from pungent capsaicin trials; separated *Phaseolus vulgaris* black beans from *Glycine max* black soybeans and *Vicia faba*; separated *Agaricus bisporus* from lion's mane/cordyceps/pooled mushrooms; separated *Asparagus officinalis* from *A. racemosus*; separated *Laurus nobilis* from *Cinnamomum tamala* and toxic cherry laurel; distinguished food-grade canola oil from 1981 aniline-adulterated Spanish Toxic Oil Syndrome (`PMID:41040954`) and kept canola oil executive function `open` amid conflicting human vs. mouse evidence (`Lauretti & Praticò 2017` vs. `Diekmann 2026`/`Zhang 2021`).
- **Open findings (`886` claims):** All `886` then-open claims carried `verdict = Unknown` and `research_status = researched` (displaying as `Unknown (Researched)` in Parkinson's Oracle MCP and the Nyx web UI), with explicit unresolved exposure, endpoint, and Parkinson-population gaps recorded per claim in [research-status.tsv](followup/research-status.tsv).

#### Search coverage and limits

- **Oracle-first & transfer baseline:** Audited all 36 Round 2 ingredients against catalog revision `280` (`39,299` indexed files) and transferred applicable Round 1 evidence across the 27 shared exposures before external retrieval. First-pass coverage rates are logged in [experiments/oracle-coverage/](../oracle-coverage/README.md).
- **External clinical & scientific retrieval:** Completed `2,000 / 2,000` neutral Europe PMC queries ([queries.tsv](queries.tsv), `0` failed queries), full live PubMed XML and ClinicalTrials.gov v2 sweeps across all 36 ingredients, and archived `624` newly extracted primary source texts under chronological `research/YYYY-YYYY/Source-Text/` buckets.
- **Inclusive cultural & experiential collection:** Archived `66` new traditional-practice, local-knowledge, personal-report, and anonymized public forum conversation records (Reddit `r/Parkinsons`, Parkinson's UK Discourse, Cure Parkinson's HealthUnlocked) under `research/YYYY-YYYY/Cultural-and-Experiential/`, bringing total verified cultural records to `209` (`research.culture` PASS) with full topic mapping in `experiments/tools/parkinsons-oracle/cultural-graph-topics.tsv`.
- **Ledger depth:** `1,000` v1 scorecards, `3,326` scorecard source-family rows, `3,338` per-claim study assessments, `0` scorecard mismatches against live `oracle_check_scorecard`, and `1,000 / 1,000` passing `foodexperiment.researchstatus verify-complete`.
