# Independent review of the FINS-TEENS corrections

Both reports describe trial NCT02350322 in Norwegian adolescents. They have different first authors, articles, outcomes and analysis sets. The old repository filenames remain useful stable locations even though the former headers had the two reports' identities wrong. This independent check used the NLM open-access XML of the Handeland attention paper and the full Skotheim mental-health paper stored at scientific revision `859988c5aadad4ac0098873316cb9141b0255011`.

| Report | Verified identity and observed comparisons |
| --- | --- |
| Attention | Handeland et al., *Nutrition Journal*, 2017-10-02. PMID 28969711, PMC5625698, DOI 10.1186/s12937-017-0287-9. The trial randomized 478 adolescents and analyzed 426 for the d2 outcomes. The mixed meat and fish arms contributed 148 and 137 respectively. The supplement arm contributed 141. Participants could tell which meal they received. The d2 test was scored blind. Table 3 reports concentration, total performance and processing speed. Table 4 reports omission errors, including the loss of the meat-versus-fish contrast after adjustment for compliance. |
| Mental health | Skotheim et al., *Food & Nutrition Research*, 2017-10-12. PMID 29056893, PMC5642191, DOI 10.1080/16546628.2017.1383818. Of the same 478 randomized adolescents, 425 contributed to the SDQ analysis, comprising 137 fish, 145 mixed meat and 143 supplement participants. Compliance-adjusted comparisons in Table 2 gave P=.61 for emotional problems and P=.62 for total difficulties. Table 3's P=.03 result concerned the smaller high-baseline-emotional-problems subgroup. These reports share a single trial lineage. |

I checked all six existing Methods, Results and Discussion section payloads against the two preserved E-drive preimages. All six have identical before and after SHA-256 digests. The retained excerpts carry the correct authors, article citation and a link to the original CC BY 4.0 license. Their historical clipping remains visible. The old working files used 16 CRLF line endings each. The staged corrections use canonical LF, so the receipt records the physical and normalized preimage hashes separately.

The earlier proposed wholesale replacement of the attention note was superseded. The accepted fixtures preserve the licensed passages, correct the bibliographic headers and inaccurate local summaries, and add arm-level counts, source table locators and cross-report context. Neither comparison isolates beef or a Parkinson population.

The two corrected files and six preserved payload hashes are recorded in `fins-source-correction-independent-review.tsv`. The verified correction manifest SHA-256 is `40f8e29ae946603d9c17ed282b0e5defbe5dcc228c82fc1426770fb54a34aae5`. The audit TSV SHA-256 is `984ecb2e50624c681c41adc40dba02b29851cb1b7e4b8d80ad212c66cfa5f62d`.

- Attention source XML SHA-256 is `97e77d916836a0bc5f940a02167914195989dcbe2e22cf3f1dda8329944236b4`. [NLM open-access XML](https://pmc-oa-opendata.s3.amazonaws.com/PMC5625698.1/PMC5625698.1.xml)
- Companion source text SHA-256 at the scientific revision is `d841214e857191934127347d6d125e1989c318b5b50d6d99977019e827720438`. [Full primary article](https://pmc.ncbi.nlm.nih.gov/articles/PMC5642191/)
