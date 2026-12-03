# Independent review of publication header repairs

Reviewed December 3, 2026 against scientific revision `859988c5aadad4ac0098873316cb9141b0255011`.

The 36 affected notes reconcile exactly with the refreshed source crosswalk. The final manifest stages metadata insertions for 23 notes and leaves 13 mixed-publication, registry, dataset or public conversation records untouched. The per-path findings and hashes are in `header-repair-independent-review.tsv`.

For every insertion, the original file was checked against both D's preserved physical preimage and its scientific Git blob. Removing the declared insertion from the proposed bytes recovered the complete physical original, including its line endings. All 23 original and staged SHA-256 digests, added-byte digests, byte counts and normalized Git object IDs matched. Each added field names a title, PMID, PMCID or DOI of that note's own publication. Each title and identifier was checked against the primary citation in the original note and the separately recorded bibliographic identity. Rachman's publisher supplied the exact DOI and title. NCBI's identifier conversion linked the Stote abstract's PMC8180997 to 10.1093/cdn/nzab037_081. The distinct trial PMID in the Stote note remains a companion reference.

A separate live `oracle_find_sources` call to the staged native fixture returned the corresponding local source path for all 51 identifier and path pairs at catalog revision 2. This tests the staged fixture. Lookup against the installed scientific revision requires its own refreshed index.

The 13 exclusions preserve the exact registry, dataset, publication or forum locators in their existing records. These include three public conversations, mixed publication or report records, registry-only or registry-plus-citation material, and conference collection metadata. An absence of a single applicable publication header does not invalidate a source's own registry or public locator. The FINS-TEENS source correction is a separate audit.

| Artifact | SHA-256 |
| --- | --- |
| Final insertion manifest | `b6f1b7ac8d25ef2e5103e6935e37b953babbb98748c5a64059c818f731ed2c0d` |
| Preserved preimage inventory | `931bbd8200860d3dfe54a9909412b6af10713cce604fa01a9a590c7354332e25` |
| Independent per-source receipt | `0a9446ae79ee02f5a5bf2e354224e14df25936111f5f88a0a85683844b787c25` |
