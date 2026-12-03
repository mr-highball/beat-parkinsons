# Search receipts and evidence gaps

Scientific revision `2c72366a49ffe3e251c622a1fe1dec4130c71272`. The 886 frozen baseline Unknown claims map one-to-one to the central queue, individual reviewer rows and baseline Oracle receipts. The frozen ingredient, preparation, symptom and direction reconcile. There are 2,943 assessed claim/family rows.

## Reproducible discovery

The decoded executable URL matches each literal saved query. Every provider result ID has retained metadata and a screening row. Occurrences can repeat across queries. PubMed and ClinicalTrials.gov run an ingredient/alias and Parkinson query shared by eligible symptoms. Europe PMC runs a separate ingredient, Parkinson and symptom query for every claim.

| Provider | Initial queries | Claims covered | Successful retries | Nonempty queries | Result occurrences | Distinct result IDs |
| --- | --- | --- | --- | --- | --- | --- |
| pubmed | 36 | 886 | 0 | 30 | 489 | 414 |
| registry | 36 | 886 | 0 | 12 | 22 | 19 |
| epmc | 886 | 886 | 3 | 34 | 47 | 34 |

All three live-provider routes returned zero candidates for 136 claims when the two shared ingredient searches are mapped back to their associated claims. Retrieval counts describe the December 3 snapshot. Searches depend on the recorded aliases, metadata and indexed wording. An empty query cannot establish a null effect. Supplementary reviewer searches and citation chasing provide additional coverage. Their heterogeneous depth is outside the three-provider completeness check.

| Native receipt | Repository revision | Indexed paths | Queries | Claim-scoped queries | Ranked path occurrences | Empty queries |
| --- | --- | --- | --- | --- | --- | --- |
| oracle-scoped_pairs | cfd091baea45 | 2118 | 5969 | 5969 | 3289 | 4426 |
| oracle-refresh | 859988c5aada | 60506 | 6425 | 5969 | 47499 | 2328 |

For both archive passes the saved paths match the exact native query keys, result totals and consecutive ranks. The full catalog also includes archive-wide and source-verification queries. The smaller scoped run is a separate discovery checkpoint. These passes share many sources. The repository revision printed for each native receipt identifies the archive actually searched, independently of the later scientific commit used to adjudicate the results.

## Observed results in the assessed source families

Each cell counts claims once. N denotes a reported null result, M a mixed result and W a reported worsening. The first table permits overlap. The second partitions each group into mutually exclusive combinations of those three flags. A source may measure an indirect endpoint or exposure and carry zero directional weight.

| Group | Claims | N | M | W | Easing observed | Both easing and worsening | No measured direction or null/mixed | No family |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| All | 886 | 190 | 124 | 80 | 242 | 44 | 494 | 0 |
| Unknown | 876 | 187 | 123 | 78 | 232 | 42 | 494 | 0 |
| Directional | 10 | 3 | 1 | 2 | 10 | 2 | 0 | 0 |

| Group | None of N/M/W | N only | M only | W only | NM only | NW only | MW only | All three |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| All | 603 | 111 | 44 | 33 | 48 | 15 | 16 | 16 |
| Unknown | 597 | 110 | 43 | 33 | 48 | 13 | 16 | 16 |
| Directional | 6 | 1 | 1 | 0 | 0 | 2 | 0 | 0 |

The open-gap text repeats the exact baseline gap for 654 claims. It records the missing comparison. A reported worsening can describe an animal assay, secondary inference or remote exposure. It does not quantify adverse events in people. Mixed outcomes within a family and opposing effects across families have different meanings. A cohort may recur across claims.

### Changes since the first scientific checkpoint

| Claim | Newly present observed code | No longer present | Family carrying the new code |
| --- | --- | --- | --- |
| 0471 | mixed | None | fins-teens-nct02350322 |
| 0478 | mixed | None | fins-teens-nct02350322 |
| 0493 | mixed | None | mira-blue-mussels-mixed-meat |
| 0508 | null | None | lampe-1993-sugarbeet-fiber-transit |
| 0604 | unreported | None | gregersen-2012-spice-crossover |
| 0822 | null | None | wang-2011-sulforaphane-sci-stride |
| 0952 | mixed | None | white-button-happ-water-maze-2022 |
| 0991 | eases | None | schmidt-2011-advanced-cancer-ketogenic-diet |

FINS-TEENS compared fish and mixed meat meals in adolescents. Its emotional-symptom composite combined a whole-sample null and an exploratory subgroup contrast (0471, 0478). For 0493, a rheumatoid arthritis study compared mussels against predominantly chicken meals with some ham or beef. Its pain scales differed. For 0604, a healthy-adult pepper meal study measured blood pressure without measuring orthostatic lightheadedness. For 0822, injected sulforaphane failed to improve stride length in rats with spinal cord injury. For 0952, mushrooms produced mixed wall-hugging behavior in a mouse Alzheimer model. For 0991, insomnia scores declined during an uncontrolled ketogenic diet in advanced cancer that included mixed vegetable oil. These observations widen the study record without isolating the frozen food, preparation and Parkinson endpoint.

The previous report is preserved in commit `11826f3d2441181a26f3e0b24d206b1557e5df30` at the same path, with SHA-256 `366196178c34c49d2dac20abecca9d157fc1e55260b549dca0af95bc00f9007a`. Its scientific input was `859988c5aadad4ac0098873316cb9141b0255011`.

## Clinical fit and the directional decisions

| Direct fit in the same family | All claims | Unknown | Directional |
| --- | --- | --- | --- |
| Population | 391 | 387 | 4 |
| Population and exposure | 11 | 11 | 0 |
| Population and outcome | 16 | 16 | 0 |
| Population, outcome and attribution | 0 | 0 | 0 |
| Population, exposure and outcome | 0 | 0 | 0 |

The population-fit field also covers reviews and experiential accounts. The following are the actual signed families. An observed effect becomes a directional vote only when the repository assigns it a claim effect.

| Claim | Frozen preparation and ingredient | Symptom | Contributing family | Preparation / population / outcome fit | Verdict |
| --- | --- | --- | --- | --- | --- |
| 0048 | ground allspice | pain severity | al-rehaily-2002-allspice-fruit-nociception | remote / remote / partial | Maybe False |
| 0180 | ground annatto | muscle rigidity severity | purified-tocotrienol-6ohda-2021 | remote / remote / partial | Maybe False |
| 0193 | ground annatto | walking slowness | purified-tocotrienol-6ohda-2021 | remote / remote / partial | Maybe True |
| 0195 | raw apple | apathy severity | remington-2010-ad-npi-context | partial / partial / direct | Maybe False |
| 0212 | raw apple | muscle rigidity severity | prameela-2019-apple-juice-rat-catalepsy | partial / remote / partial | Maybe True |
| 0338 | steamed asparagus | pain severity | zhou-2000-asparagus-bms | remote / partial / partial | Maybe False |
| 0363 | cold-pressed avocado oil | pain severity | chandra-2019-avocado-softgel-oa | partial / partial / partial | Maybe True |
| 0508 | roasted beetroot | constipation severity | ayari-2024-beet-loperamide | partial / remote / partial | Maybe False |
| 0755 | cooked bok choy | pain severity | rahman-2015-pak-choi-mice | remote / remote / partial | Maybe False |
| 0907 | toasted buckwheat groats | muscle rigidity severity | jagdale-2026-native-rutin-paraquat | remote / remote / partial | Maybe True |

The ten leans draw on nine qualifying families. Seven claims use six nonhuman experiments, with the two annatto claims sharing one experiment. The three human studies concern Alzheimer disease (0195), burning mouth syndrome (0338) and knee osteoarthritis (0363). For 0195, apathy was among the favorable domains in an uncontrolled apple-juice study, and its domain-specific change did not reach statistical significance. For 0338 and 0363, investigators compared processed preparations given alongside background treatment.

Claim 0508 has a firsthand Parkinson constipation account. The contributor described greater bowel regularity with raw beetroot, chili and increased fluids. That observation cannot isolate roasted beetroot. The scored result comes from beetroot juice in a rat model. A Parkinson nitrate review is also present. For 0195 and 0212 a Parkinson cohort measured mortality in relation to apple consumption. A Parkinson diet trial for 0212 included baked apple in the whole menu and did not isolate raw apple or report its effect on rigidity. For 0907 a secondhand clinical remark concerns a multigrain diet and perceived progression. It supplies no comparison of toasted buckwheat and rigidity.

Claim 0508 also has a human comparison of milled sugarbeet fiber and wheat-bran fiber. In 17 healthy men, transit time was similar among diets while stool mass increased on both fibers relative to the usual diet. This is a measured null on transit in a different population and food preparation. It cannot establish a null on clinical constipation with roasted table beet.

Both annatto claims (0180, 0193) have a remote animal worsening signal and a separate human null context alongside the signed animal easing result. Those two contexts involve a leaf preparation and a non-Parkinson bone-health cohort, respectively. The mixed context for 0048 involves other allspice material. These sources add uncertainty without establishing opposing results on the frozen clinical comparisons.

Several Unknown decisions include actual Parkinson symptom data. For 0617 a caffeine trial in Parkinson disease reported no significant benefit on motor fluctuations. That trial did not compare brewed black tea. The distinction can also vary by how a family was summarized. One uncontrolled broccoli-seed and mustard study in Parkinson disease was coded mixed for tremor and urgency under 0821 and 0826, which include transient increases, and null or easing under 0882 and 0887, which emphasize the principal regimen. All four carry zero claim effect. The overlap totals describe the retained claim-specific coding. They do not represent harmonized independent studies or clinical event rates.

## Reproduction

Run the script from any directory with Python 3 and Git. The default writes the report to standard output. The check compares the regenerated report with the saved bytes. The scientific ledgers come from the named commit. Receipt hashes cover the local search snapshot and reviewer pointers.

```text
python audit-evidence-gaps.py --revision 2c72366a49ffe3e251c622a1fe1dec4130c71272 --check
```

SHA-256 of the sorted receipt path, tab, SHA-256 and LF records for 26 input files is `9856cdfdb3022c0740ab5a6a5adb3134c5272a6439f39387299408b927b261ea`. Use `--receipt-hashes` for the individual hashes.
