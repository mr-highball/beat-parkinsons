# Document types in the December 3 source register

The provenance register contains 132 unique local paths, including 123 new files and nine amendments to tracked files. Of the 123 new files, 114 principally describe original research and represent 118 distinct original report identities. These include publications about human, animal, food and laboratory experiments and observational or case reports. Publication type alone says nothing about applicability to a frozen Parkinson's claim.

| Principal document type | All notes | New paths | Amended paths | Principal original reports in new paths |
| --- | ---: | ---: | ---: | ---: |
| One original research report | 109 | 102 | 7 | 102 |
| Two original research reports in one note | 4 | 4 | 0 | 8 |
| Original biomarker companion publication | 1 | 1 | 0 | 1 |
| Author-deposited original report | 1 | 1 | 0 | 1 |
| Primary conference abstract | 2 | 2 | 0 | 2 |
| Original preprint | 4 | 4 | 0 | 4 |
| Trial dataset companion | 1 | 1 | 0 | 0 |
| Registry protocol with no verified results | 2 | 2 | 0 | 0 |
| Registry plus indirect result account | 1 | 1 | 0 | 0 |
| Public firsthand account | 4 | 4 | 0 | 0 |
| Patent application with personal case narrative | 1 | 1 | 0 | 0 |
| Secondary review | 2 | 0 | 2 | 0 |
| **Total** | **132** | **123** | **9** | **118** |

## Counting method

Each row of `source-register-report-types.tsv` maps the full source path to exactly one document class. Count each principal original report identity once, using the register's main identifiers and its description of the material examined. The resulting inventory has 121 research-report notes representing 125 principal original reports across all paths. Versions, synonymous identifiers, a trial registration, a dataset deposit and incidental companion citations do not add report counts. Registry-only notes contribute zero to the report count. For the Japanese fermented buckwheat study the investigators' paper was identified bibliographically, while the numerical observations examined came from a manufacturer account. For Morvaridi the registered note is a data supplement to an already represented trial.

Four notes each contribute two report identities. The caffeine voice experiments used different participants. The Prinz experiment and model shared investigators and related data. Two Aduema pain papers shared numerical results, and two Aduema locomotion reports used related protocols with different arm sets. Counting distinct publications does not establish independent cohorts. Other examples include two FINS-TEENS outcome publications from the same randomized trial and the Mocking biomarker paper from the Bot trial.

Of the 114 new original-research note paths, eight addressed primary reports explicitly matched in the baseline register checks. Lampe was traced from a baseline secondary citation. Chia added blinded interim findings for a previously registered trial. For the other 104 paths covering 108 principal report identities, the recorded baseline checks did not establish an identical prior assessment identifier or identifier-named note. The register does not establish global first appearance under every alias or every pre-existing bibliography, and the numbers above do not establish a count of independent new studies. No new discovery search was run for this inventory.

The input was the staged 132-row `source-provenance-audit.tsv` with SHA-256 `6830a608e83b3451f27ffff199b374fbbc1ec472de9922e73b8e3394a742034a`. The comparison base was `cfd091bae`. Grouping the companion TSV by `principal_document_class` and `path_change_at_cfd091bae` reproduces the note counts. Summing `distinct_principal_original_reports` or taking distinct nonempty `principal_original_report_keys` after splitting on the literal three-character delimiter ` | ` reproduces the report counts. The per-path TSV SHA-256 is `a16fcbddb471f069fda9f1fa8bb0f324b282a19045cdb523a544930d8b7d3ba5`.
