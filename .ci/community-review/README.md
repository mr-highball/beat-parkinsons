# Maintainer community validation controller

This directory belongs only to the disposable owner-controlled branch `community-review/validation-20261203`. Never merge the controller or its harness into master. The controller tree preserves production application and article files from master `87d6f6924c255061a8bb91014b75855a53535b95`.

The three independently reviewed owner subjects are pinned separately in `candidate-plan.json`. Each has current master as its sole parent and contains only its approved code or source changes. The controller commit has these subject commits as additional parents so one normal validation-branch push makes every immutable subject available to Actions. No separate subject-branch publication is required.

- PR11 subject: `d830eb950b4f9ff5c555f0955e5e71e2e6b6ad8a`, owner formatter correction from reviewed input `8d404e69e9f0f2ec817a98eca7008536a0c4350a`.
- PR12 subject: `2d8c65497dc4f52d9c026439cfa72f183ee54d5a`, reviewed original head `815482058f3e2de2c533af7a425d64ef4ebf089e`; four compiled runtime/test blobs remain exact. Current-master README coverage is preserved.
- Paired PR13/14 subject: `058d8a412a30e0b67ae45c07215d8478714db9b6`, eleven passive source-only changes from reviewed input `1200d74cbdddfeaebfd47faa20d24e246e31d2c3`. Unsupported historical commit `3395159dcacc1a7f1bf76158d4294ccab4e8691c` is excluded; original adjudication provenance `8496cabfc7cf49d0e1b94750b743ce0c76110f44` stays explicit.

## Execution boundary

The workflow responds only to a push to the exact disposable branch in the owner repository. It uses GitHub-hosted Windows 2025 and Ubuntu 24.04, pinned action and dependency commits, contents-read permission, no repository secrets, no OIDC or repository write permission, no pull_request_target, and no production deployment. Checkout credentials are not persisted. Candidate processes receive explicit runtime environment allowlists rather than Actions credentials or output channels. Contributor bootstrap scripts and workflows are never invoked.

The owner plan fails closed on changed master, changed or closed original PR heads, unexpected source paths, missing approvals, wrong hashes, excluded ancestry, or wrong hosted context. Exact raw Git blobs and actual compiler input bytes are checked. All four current news articles and their committed no-match evidence remain in the fixtures.

## Hosted evidence

PR11 has separate Windows native/pas2js and Ubuntu production-browser jobs. The reviewed probe has 199925 assertions and dense digest 334481898. Browser checks exercise actual clipboard readback, photographs, narrow layout, the real Print recipe button and A4 PDF text/raster. Headless printing/PDF evidence does not demonstrate a physical printer or an interactive operating-system print dialog.

PR12 runs strict independent native fixtures on both systems, including explicit Windows source-kinds tests, the actual system SQLite 3.43+ / FTS5 capability, reopen and paging, MCP and HTTP entry points, and reduced-descriptor export. A dependent parity job compares exact documents/postings and semantic receipts.

The medical job checks the complete current research corpus, all sixteen exact source/registry identifiers, fresh-baseline duplicate identity handling, source hashes, reopen and actual MCP retrieval. Shared-cohort reports remain distinct from independent trials.

Only bounded public receipts, screenshots, PDFs and hashes are uploaded. Checkouts, databases, source bodies, profiles and credentials stay out of artifacts. Tool archives/packages remain pinned; missing tool or platform capabilities fail closed.

Passing this controller is evidence for the recorded owner subject SHA, not a synthetic check on an original PR head. No master merge is authorized in this task. The dedicated community review must inspect hosted results and validate any later combined integration tree against fresh master; the controller itself must never be merged.

## Controller-only diagnostic follow-up

The first run at controller `db69ed35e96edf13325daf473bb8d83a560aee62` remains preserved separately. Its source-only job returned success; protected artifact contents were not inspected, so that job alone is not a source-merge approval. Code jobs failed and native parity was skipped. The follow-up keeps every subject SHA unchanged, corrects Node/browser provenance wiring and JSON timestamp handling, and publishes only bounded metadata through public annotations. It never retrieves protected log/archive data or publishes raw exceptions, environment data or source bodies. All original validation failures remain failures; a medical `review_required` receipt is exposed as pending review.
