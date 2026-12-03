# Maintainer native CI gate for PR #12

This directory contains independently authored validation code for an owner-reviewed
native implementation. It does not fetch or check out PR #12, invoke contributor
bootstrap scripts or workflows, or use unreviewed contributor test programs. The explicitly reviewed and hash-pinned catalog.sourcekinds.tests.lpr is compiled on Windows under the owner-authorized fixture gate.

Status: authored and statically reviewed only. PowerShell syntax was parsed on the
authoring desktop. No Pascal source was compiled and none of these scripts or
fixtures was executed there. An actual passing hosted run remains required.

## Entry points

- Invoke-Pr12Validation.ps1 -CandidateRoot ... -BaselineRoot ... -Compiler ...
  -ExpectedCandidateSha ... -ReviewPlanFile ... -OutputRoot ...
- Compare-NativeEvidence.ps1 -LinuxEvidence ... -WindowsEvidence ...
  -ReviewPlanFile ... -OutputRoot ...

Use PowerShell 7 on ephemeral GitHub-hosted ubuntu-24.04 x86_64 and windows-2025
with FPC 3.2.2 targeting Win32/i386. Both scripts reject other repository/event
contexts. OutputRoot must be a new child directory of RUNNER_TEMP. CandidateRoot
and BaselineRoot must be children of GITHUB_WORKSPACE.

The controller must provide an approved execution JSON plan with:
schema_version = pr12-maintainer-review-plan-1; approved = true; candidate_sha;
baseline_sha; trusted_fixture_sha; original_pr_head_sha; approved_wfc_sha;
workflow_sha equal to GITHUB_SHA; source_hashes; native_harness_hashes.
The optional subject_base_sha is retained in the receipt. The tracked review
plan must not contain a self-referential workflow commit: the reviewed controller
injects workflow_sha into this ephemeral execution plan at runtime.

native_harness_hashes maps the seven code filenames in this directory to exact
lowercase SHA-256 values. source_hashes maps reviewed candidate repository-relative
paths to SHA-256 values and must cover at least the native program, catalog unit,
Linux include, and catalog.sourcekinds.tests.lpr. Candidate input hashes, both checkout revisions, clean tracked
and untracked state, WFC revision and harness hashes are checked before execution.

Trusted fixture revision: 8496cabfc7cf49d0e1b94750b743ce0c76110f44.
Original inert PR head: 815482058f3e2de2c533af7a425d64ef4ebf089e.
Approved WFC revision: 47fa3d8cb8f0f72bf53943eb5eb79758c8f22ce4.

## Required gates

The native script independently loads system SQLite (Win32 stdcall or Linux C ABI)
and exercises prepared Int64 > 2^32 and UTF-8 byte round trips. It binds a uniquely
owned text buffer with SQLITE_TRANSIENT, mutates and releases that buffer before
stepping, and checks the original text. Actual FTS5 contentless-delete creation,
insert/MATCH/update/replace/delete operations and SQLite >= 3.43 are mandatory.

Eight test program sources are copied from BaselineRoot into owned output before
compilation. The trusted and reviewed candidate catalog.sourcekinds programs are also explicitly compiled and run on Windows against distinct fresh, nonexistent paths under ignored subject/build output. The candidate fixture must report at least 30 checks; Linux link cases must be inactive on Windows. Every compile runs from a
fresh owned directory with -B -Mdelphi -Sa -Cr -Co -Ci -gl, explicit unit/output paths,
and distinct program unit directories. Candidate/compiler child processes have
credential-bearing environment variables removed.

The owned ordinary research fixture tests fresh catalog creation, reopen, exact
publication IDs, search and UTF-8 source pagination, unchanged refresh, regular
edit staleness and refresh, and regular delete refresh. Its IDs and contents are
synthetic test data, not research evidence. No links, races or exploit probes are
created. The fixture also supplies 8,192 deterministic tokens; export must actually
produce more than 64 active posting shards.

The actual native CLI index/status/model, MCP stdio serve, and HTTP web JSON route
are exercised against that fresh default catalog and the exact Git claim revision.
The HTTP test uses a tiny owned page, not a browser rendering or Nyx UX check.
Linux model export runs through the owned launcher with RLIMIT_NOFILE = 64.
Windows additionally builds and runs the same fixture and actual CLI against the
trusted baseline as an export control.

Parity requires identical fixture fingerprints, exact documents.json hashes,
every posting file's length and SHA-256, and all nonvolatile manifest fields.
Only catalog.refreshed_at_utc is normalized. There is no baseline/candidate
claims.json byte comparison because their Git model revisions legitimately differ.

## Outputs and limits

Only OutputRoot/public/receipt.json is intended for upload. Binaries, databases,
source copies, raw exports and detailed logs stay under OutputRoot/private and must
not be uploaded. A failed required gate returns nonzero and records passed=false
when the hosted execution context has passed its initial guard.

Every receipt declares corpus_complete=false. A green result covers this synthetic
fixture and the named native paths only. It does not establish full archive
completeness, browser rendering, packaging/deployment, all Linux architectures,
Win64 ABI, exploit resistance, or production readiness.

The actual model CLI reads the committed cultural source snapshot via Git in
addition to the tiny working-tree catalog fixture. A partial clone may therefore
need additional trusted Git objects during its bounded model run. The full
research tree is never indexed by this harness.

Compiler inputs are staged as Git-verified source-only closures, with separate fresh unit directories. news.tests uses bounded, committed article/archive references selected by the pinned trusted parser and records their exact blob/hash manifest. Public receipts record both source closures, the seven harness hashes, four required candidate source hashes, explicit Windows catalog fixtures and exact MCP/HTTP source-read parity. System SQLite is never replaced with an unrelated downloaded DLL.
