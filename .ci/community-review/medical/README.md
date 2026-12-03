# Maintainer medical catalog CI proposal

This independently authored harness is for an approved, owner-created source-only
candidate on the fresh Round 2 base. It never runs a PR branch, repository build
script, workflow, installer, arbitrary URL, or contributor command. It has not
been run on the desktop. Source authoring/copying/static review use E: only.

## Entry point

Invoke-MedicalCatalogCI.ps1 -CandidateRoot <full subject checkout> -BaselineRoot
<sparse fresh-base checkout> -Compiler <trusted native fpc.exe> -OutputRoot
<fresh directory outside both checkouts> -ExpectedCandidateSha <approved 40-char
code-only source candidate> -ExpectedBaselineSha <approved fresh R2 base>
-ValidationWorkflowSha <separate trusted workflow commit> -SourceManifest
<proposal-manifest.json> [-Python <existing python.exe>]

Pass arguments as a PowerShell splat in the workflow, not a shell-built string.
Windows 2025, native FPC 3.2.2 Win32 with FCL/JSON/SQLite/winunits-jedi and standard
libraries, Git, Python 3.10+ stdlib, and system SQLite 3.43+ with FTS5
contentless_delete are required. Compiler invocation is a fixed argument array.
The actual candidate catalog constructor enforces the SQLite gate. There is no
dependency fallback or platform compatibility claim.

The validation commit owns this wrapper, Python and two Pascal fixtures.
Candidate code/experiment data are read from CandidateRoot; no fixture or build
script is taken from the external PR. Candidate and baseline Git history must
include manifest baseline 8496cabfc7cf49d0e1b94750b743ce0c76110f44. The baseline
research working files need not be checked out. Candidate research must be FULL,
with raw canonical Git bytes (core.autocrlf=false before checkout), all native
Oracle/food tools, all experiment claim/freeze inputs used by the real server,
news metadata and initialized WFC at the candidate Git pin.

## Gates and receipts

1. Exact approved candidate/base SHA and exactly the reviewed eleven changed
   paths, all approved candidate SHA256/byte counts and original baseline blob
   identities. Every other Git tree entry is identical to the fresh base.
   Thus no unsupported 3395159 coverage rows/aggregates, frozen claims, code,
   dependencies, workflows or submodule changes are included.
2. Complete research filesystem equals candidate Git inventory. Every file is
   regular/non-reparse and matches its raw Git blob SHA1; a full private JSONL
   SHA256 manifest records bytes and expected eligible .md/.txt/.tsv count.
3. Positive three-header fixture compiled against actual subject identity code:
   checks primary PMID/PMCID/DOI, source and title. This small fixture explicitly
   says corpus_complete=false; it never establishes missing studies.
4. Independent probe compiled against actual subject catalog units; a NEW
   explicitly named subject-root-bound database is refreshed, must be ready
   with exact eligible file/byte counts, zero read errors/skipped reparse paths,
   and must reopen unchanged in another process.
5. All sixteen exact identifiers produce real counts and sorted paths. Nine
   primary PMID/PMCID/DOI checks require the corresponding new summary path.
   HTA/economic companions report actual results and are one PDSAFE cohort;
   no economic DOI or Zareie trial-registration ID is guessed.
6. ACTRN/ISRCTN fulltext searches page all results for source_text and all.
   The new PMID summary is expected in fulltext, not registry exact identity.
   Entire-registry exact counts are never presumed zero; other legitimate
   archived records may match. Parser/filenames/cohorts are not altered.
7. ReadSource fully reads only our three short independent summaries and checks
   approved content SHA256/bytes/period. Full text is neither saved nor logged.
8. Fresh R2 baseline delta from original849 is intersected with actual target
   exact-ID paths. Any new/modified baseline target source raises an owner
   dedup-review gate. This is not a second cohort or a historical coverage row.
9. Actual subject parkinsons-oracle.lpr is compiled with fixed compiler args.
   A CLOSED same-subject-root catalog copy enters a fresh default build path;
   actual native MCP serve gets initialize, oracle_status and all exact IDs.
   Status/counts and all immutable catalog snapshot fields must equal the fresh reopened catalog; the published claim revision must equal the candidate Git HEAD. Exact results, every registry Search page/cursor and hash-only own-summary ReadSource must equal the independent probe. Minimum retrieval capabilities are checked; full schema parity is not claimed.
   This is the real entrypoint on a CI snapshot, not production live MCP.
10. Every research file's Git-blob bytes and inventory are rechecked afterward.

Only OutputRoot/public/** may be uploaded: medical-run.json, positive header
fixture, catalog status, exact-ID paths/counts, registry search paths/counts,
hash-only source-read checks, baseline dedup check, actual MCP result, or a failure
receipt. OutputRoot/scratch contains private full manifest, SQLite, input JSON,
compiled binaries/units and compile logs. NEVER upload scratch, database, full
corpus, full primary texts or whole checkout. The actual MCP default DB is also
private and disposable on the hosted runner.

The identical portable manifest is available at proposal-manifest.json and source-only-proposal/proposal-manifest.json; paths inside it are relative and Git pins explicit.

Current retrieval is stamped with actual UTC run time, catalog revision and both
source/validation SHAs. No first-pass denominator or historical receipt is
created, authenticated or inferred. Positive fixture success cannot replace the
complete-corpus gate. No clinical advice or efficacy inference is produced.

## Current authoring state

proposal-manifest.json and all eleven source-only-proposal data files were copied
from the already reviewed E: migration copy and SHA256-verified. Their original
849 baseline remains explicit; fresh-base zero overlap is independently enforced.
The original PR source heads are provenance, never merge/test targets. Public CI
and the approved candidate/base SHAs are owned by the coordinating parent.

Public diagnostics use fixed stages/codes and pinned harness line numbers only. Commands use <candidate-root> placeholders and receipt paths are relative. Bounded raw exception/child diagnostics are written only below private scratch, never echoed or uploaded. The wrapper captures interpreter streams privately and emits only whitelisted success fields or a fixed failure marker. Required inputs/SHA constraints remain enforced inside that redacted error boundary.
