# Copyright (c) 2026 beat-parkinsons contributors. All rights reserved.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$LinuxEvidence,
    [Parameter(Mandatory)][string]$WindowsEvidence,
    [Parameter(Mandatory)][string]$ReviewPlanFile,
    [Parameter(Mandatory)][string]$OutputRoot
)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot '../harness/PublicDiagnostics.ps1')
function Save-ReviewInvocationFailure([Management.Automation.ErrorRecord]$Failure,[string]$Stage) {
  try {
    $OwnerRoot=Assert-ReviewDiagnosticsRoot $env:COMMUNITY_REVIEW_OUTPUT
    $Diagnostic=Join-Path $OwnerRoot 'harness/public/invocation-failure.json'
    if(-not (Test-Path -LiteralPath $Diagnostic)) {
      Write-ReviewPublicFailure -OwnerRoot $OwnerRoot -RelativePath 'harness/public/invocation-failure.json' -FailureStage $Stage -ErrorRecord $Failure
    }
  } catch {
    Write-Output '::error title=Community review invocation::Bounded owner invocation diagnostic could not be written.'
  }
}
try {
  $OwnerRoot=Assert-ReviewDiagnosticsRoot $env:COMMUNITY_REVIEW_OUTPUT
  $OwnedHarness=[IO.Path]::GetFullPath((Join-Path $OwnerRoot 'harness'))
  $Comparison=if($IsWindows){[StringComparison]::OrdinalIgnoreCase}else{[StringComparison]::Ordinal}
  if(-not [string]::Equals([IO.Path]::GetFullPath($OutputRoot),$OwnedHarness,$Comparison)) { throw 'Owner harness output differs from the exact planned root.' }
if ($env:GITHUB_ACTIONS -cne 'true' -or $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or
    $env:GITHUB_REPOSITORY -cne 'mr-highball/beat-parkinsons' -or
    $env:GITHUB_EVENT_NAME -notin @('push','workflow_dispatch')) {
    throw 'Parity comparison is restricted to the authorized GitHub-hosted review workflow.'
}
$Plan=[IO.File]::ReadAllText($ReviewPlanFile,[Text.Encoding]::UTF8) | ConvertFrom-Json -AsHashtable -Depth 100
foreach ($Key in @('schema_version','approved','candidate_sha','baseline_sha','trusted_fixture_sha',
    'original_pr_head_sha','approved_wfc_sha','workflow_sha','source_hashes','native_harness_hashes')) {
    if (-not $Plan.Contains($Key)) { throw 'The approved parity plan is incomplete.' }
}
if ($Plan.schema_version -cne 'pr12-maintainer-review-plan-1' -or $Plan.approved -ne $true -or
    $Plan.workflow_sha -cne $env:GITHUB_SHA -or $Plan.workflow_sha -notmatch '^[0-9a-f]{40}$' -or
    $Plan.trusted_fixture_sha -cne '87d6f6924c255061a8bb91014b75855a53535b95' -or
    $Plan.original_pr_head_sha -cne '815482058f3e2de2c533af7a425d64ef4ebf089e' -or
    $Plan.approved_wfc_sha -cne '47fa3d8cb8f0f72bf53943eb5eb79758c8f22ce4' -or
    $Plan.source_hashes -isnot [Collections.IDictionary] -or
    $Plan.native_harness_hashes -isnot [Collections.IDictionary]) {
    throw 'Parity execution is not authorized by this review plan.'
}
foreach ($Required in @('Native.Common.ps1','Invoke-Pr12Validation.ps1','Compare-NativeEvidence.ps1',
    'sqlite.abi.lpr','catalog.fixture.lpr','limit.launcher.lpr','news.references.lpr')) {
    if (-not $Plan.native_harness_hashes.Contains($Required)) { throw 'The native harness hash manifest is incomplete.' }
}
foreach ($Name in $Plan.native_harness_hashes.Keys) {
    if ($Name -notmatch '^[A-Za-z0-9._-]+$' -or $Plan.native_harness_hashes[$Name] -notmatch '^[0-9a-f]{64}$' -or
        (Get-FileHash -LiteralPath (Join-Path $PSScriptRoot $Name) -Algorithm SHA256).Hash.ToLowerInvariant() -cne
        $Plan.native_harness_hashes[$Name]) { throw 'A native harness file differs from its reviewed hash.' }
}
. (Join-Path $PSScriptRoot 'Native.Common.ps1')
foreach ($Required in @('experiments/tools/parkinsons-oracle/parkinsons-oracle.lpr','experiments/tools/parkinsons-oracle/parkinsonsoracle.catalog.pas','experiments/tools/parkinsons-oracle/parkinsonsoracle.catalog.linux.inc','experiments/tools/parkinsons-oracle/catalog.sourcekinds.tests.lpr')) {
    Assert-Condition ($Plan.source_hashes.Contains($Required) -and $Plan.source_hashes[$Required] -match '^[0-9a-f]{64}$') 'Required reviewed source digest is missing.'
}
$OutputRoot=Assert-Within $env:RUNNER_TEMP $OutputRoot
Assert-Condition (-not (Test-Path -LiteralPath $OutputRoot)) 'Parity OutputRoot must be fresh.'
$PublicRoot=Join-Path $OutputRoot 'public'
$null=[IO.Directory]::CreateDirectory($PublicRoot)
$Result=[ordered]@{
    schema_version='pr12-maintainer-native-parity-1';passed=$false
    candidate_sha=$Plan.candidate_sha;baseline_sha=$Plan.baseline_sha
    trusted_fixture_sha=$Plan.trusted_fixture_sha;workflow_sha=$Plan.workflow_sha
    original_pr_head_sha=$Plan.original_pr_head_sha;approved_wfc_sha=$Plan.approved_wfc_sha
    corpus_complete=$false;normalized_paths=@('catalog.refreshed_at_utc')
}
function Resolve-Evidence([string]$Path) {
    if (Test-Path -LiteralPath $Path -PathType Leaf) { return $Path }
    foreach ($Relative in @('harness/public/receipt.json','public/receipt.json','receipt.json')) {
        $Candidate=Join-Path $Path $Relative
        if (Test-Path -LiteralPath $Candidate -PathType Leaf) { return $Candidate }
    }
    throw 'Native evidence receipt was not found.'
}
function Assert-NativeReceipt($Receipt,[string]$Os) {
    Assert-Condition ($Receipt.schema_version -ceq 'pr12-maintainer-native-evidence-1' -and
        $Receipt.passed -eq $true -and $Receipt.os -ceq $Os -and $Receipt.runner_arch -ceq 'X64' -and
        $Receipt.corpus_complete -eq $false) 'A required native job did not pass.'
    foreach ($Key in @('candidate_sha','baseline_sha','trusted_fixture_sha','original_pr_head_sha','approved_wfc_sha','workflow_sha')) {
        Assert-Condition ($Receipt[$Key] -ceq $Plan[$Key]) 'Native receipts do not refer to the approved revisions.'
    }
    Assert-Condition ($Receipt.source_hashes_sha256 -ceq (Get-TextSha256 (Get-CanonicalJson $Plan.source_hashes)) -and
        $Receipt.native_harness_hashes_sha256 -ceq (Get-TextSha256 (Get-CanonicalJson $Plan.native_harness_hashes))) 'Native receipts used different approved inputs.'
    foreach ($Key in @('reviewed_inputs','fixed_native_toolchain','system_sqlite_abi',
        'eight_trusted_portability_suites','ordinary_catalog_cli_mcp_http_export','news_reference_data','git_verified_source_only_closures')) {
        Assert-Condition ($Receipt.checks.Contains($Key) -and $Receipt.checks[$Key] -eq $true) 'A required native gate was not recorded.'
    }
    Assert-Condition ($Receipt.trusted_suites.Count -eq 8) 'Not all trusted portability suites ran.'
    $Names=[Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    foreach ($Suite in $Receipt.trusted_suites) {
        Assert-Condition ($Suite.passed -eq $true -and $Suite.source_sha -ceq $Plan.trusted_fixture_sha -and
            $Suite.source_sha256 -match '^[0-9a-f]{64}$' -and $Names.Add($Suite.name)) 'Invalid trusted suite evidence.'
    }
    foreach ($Name in @('compat.tests.lpr','graph.tests.lpr','presentation.tests.lpr','selection.tests.lpr',
        'rubric.tests.lpr','ingredients.tests.lpr','recipes.tests.lpr','news.tests.lpr')) {
        Assert-Condition ($Names.Contains($Name)) 'A named trusted suite is missing.'
    }
    Assert-Condition ($Receipt.fpc.version -ceq '3.2.2' -and $Receipt.sqlite.passed -eq $true -and
        $Receipt.sqlite.sqlite_version_number -ge 3043000 -and
        $Receipt.sqlite.int64_roundtrip -eq $true -and $Receipt.sqlite.utf8_transient_roundtrip -eq $true -and
        $Receipt.sqlite.contentless_delete_insert_match_update_replace_delete -eq $true) 'Toolchain or system SQLite evidence is incomplete.'
    Assert-Condition ($Receipt.candidate.passed -eq $true -and $Receipt.candidate.mcp.passed -eq $true -and
        $Receipt.candidate.http.passed -eq $true -and $Receipt.candidate.fixture.passed -eq $true -and
        $Receipt.candidate.fixture_fingerprint.sha256 -match '^[0-9a-f]{64}$' -and
        $Receipt.candidate.export.postings.Count -gt 64) 'Native subject evidence is incomplete.'
    Assert-Condition ($Receipt.news_test_data.passed -eq $true -and $Receipt.news_test_data.source_revision -ceq $Plan.candidate_sha -and $Receipt.news_test_data.parser_revision -ceq $Plan.trusted_fixture_sha -and $Receipt.news_test_data.archive_blobs.Count -gt 0 -and $Receipt.news_test_data.manifest_sha256 -match '^[0-9a-f]{64}$') 'Reviewed news-test data evidence is incomplete.'
    Assert-Condition ($Receipt.news_test_data.Contains('evidence_blobs') -and
        $Receipt.news_test_data.Contains('evidence_blob_count') -and
        $Receipt.news_test_data.evidence_blob_count -gt 0 -and
        $Receipt.news_test_data.evidence_blobs.Count -eq $Receipt.news_test_data.evidence_blob_count) 'Verified no-match news proof inputs are missing.'
    $ProofPaths=[Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    foreach($Proof in $Receipt.news_test_data.evidence_blobs){
        Assert-Condition ($Proof.path -match '^news/evidence/[^/]+\.json$' -and $ProofPaths.Add($Proof.path) -and
            $Proof.git_revision -ceq $Plan.candidate_sha -and $Proof.git_blob -match '^[0-9a-f]{40}$' -and
            $Proof.sha256 -match '^[0-9a-f]{64}$' -and $Proof.bytes -gt 0) 'News proof inventory differs from reviewed committed inputs.'
    }
    $Revisions=[Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    foreach($Closure in $Receipt.source_closures) {
        Assert-Condition ($Closure.source_only -eq $true -and $Closure.source_file_count -gt 0 -and $Closure.sha256 -match '^[0-9a-f]{64}$' -and $Revisions.Add($Closure.revision)) 'Invalid source-only closure evidence.'
    }
    Assert-Condition ($Revisions.Count -eq 2 -and $Revisions.Contains($Plan.candidate_sha) -and $Revisions.Contains($Plan.trusted_fixture_sha)) 'A required verified source closure is missing.'
    Assert-Condition ($Receipt.candidate.mcp.source_path -ceq $Receipt.candidate.fixture.source_path -and $Receipt.candidate.http.source_path -ceq $Receipt.candidate.fixture.source_path -and $Receipt.candidate.mcp.source_sha256 -match '^[0-9a-f]{64}$' -and $Receipt.candidate.mcp.source_sha256 -ceq $Receipt.candidate.http.source_sha256 -and $Receipt.candidate.http.media_type -ceq 'application/json') 'Protocol source-read evidence is incomplete.'
}
try {
    $LinuxPath=Resolve-Evidence $LinuxEvidence
    $WindowsPath=Resolve-Evidence $WindowsEvidence
    $Linux=Read-ReviewJson $LinuxPath
    $Windows=Read-ReviewJson $WindowsPath
    Assert-NativeReceipt $Linux 'Linux'
    Assert-NativeReceipt $Windows 'Windows'
    Assert-Condition ($Linux.fpc.cpu -ceq 'x86_64' -and $Linux.fpc.os -ceq 'linux' -and
        $Windows.fpc.cpu -ceq 'i386' -and $Windows.fpc.os -ceq 'win32') 'The required native CPU/OS targets were not tested.'
    Assert-Condition ($Linux.checks.nofile64_export -eq $true -and $Linux.candidate.nofile64 -eq $true) 'Linux descriptor-bound export is missing.'
    Assert-Condition ($Windows.checks.windows_baseline_export_control -eq $true -and
        $Windows.windows_baseline.passed -eq $true) 'Trusted Windows baseline control is missing.'
    Assert-Condition ($Linux.candidate.fixture_fingerprint.sha256 -ceq $Windows.candidate.fixture_fingerprint.sha256 -and
        $Windows.candidate.fixture_fingerprint.sha256 -ceq $Windows.windows_baseline.fixture_fingerprint.sha256) 'Native jobs did not use byte-identical ordinary fixture files.'
    Assert-Condition ((Get-CanonicalJson $Linux.trusted_suites) -ceq (Get-CanonicalJson $Windows.trusted_suites)) 'Native jobs used different trusted test bytes.'
    Assert-Condition ($Windows.checks.windows_explicit_catalog_programs -eq $true -and $Windows.windows_catalog_programs.Count -eq 2) 'Explicit Windows catalog programs did not both run.'
    foreach($Kind in @('trusted','candidate')) {
        $Rows=@($Windows.windows_catalog_programs | Where-Object {$_.kind -ceq $Kind})
        Assert-Condition ($Rows.Count -eq 1) 'A Windows catalog program is absent or duplicated.'
        $Row=$Rows[0]
        Assert-Condition ($Row.passed -eq $true -and $Row.target -ceq 'win32-i386' -and $Row.fixture_fresh -eq $true -and $Row.fixture_under_ignored_subject_build -eq $true -and $Row.linux_link_cases_executed -eq $false) 'Windows catalog fixture contract was not met.'
        if($Kind -ceq 'candidate') {
            Assert-Condition ($Row.source_revision -ceq $Plan.candidate_sha -and $Row.check_count -ge 30 -and $Row.source_sha256 -ceq $Plan.source_hashes['experiments/tools/parkinsons-oracle/catalog.sourcekinds.tests.lpr']) 'Reviewed Windows catalog program evidence differs.'
        } else {
            Assert-Condition ($Row.source_revision -ceq $Plan.trusted_fixture_sha -and $Row.check_count -gt 0 -and $Row.source_sha256 -match '^[0-9a-f]{64}$') 'Trusted Windows catalog program evidence differs.'
        }
    }
    Assert-Condition ((Get-CanonicalJson $Linux.news_test_data) -ceq (Get-CanonicalJson $Windows.news_test_data)) 'News-test input bytes differ.'
    Assert-Condition ((Get-CanonicalJson $Linux.source_closures) -ceq (Get-CanonicalJson $Windows.source_closures)) 'Verified source closures differ.'
    Assert-Condition ((Get-CanonicalJson $Linux.candidate.mcp) -ceq (Get-CanonicalJson $Windows.candidate.mcp) -and (Get-CanonicalJson $Linux.candidate.http) -ceq (Get-CanonicalJson $Windows.candidate.http)) 'Native protocol semantics differ.'
    Assert-ExportEqual $Windows.candidate.export $Windows.windows_baseline.export 'Trusted Windows baseline control'
    Assert-ExportEqual $Linux.candidate.export $Windows.candidate.export 'Linux/Windows native parity'
    $Result.passed=$true
    $Result.checks=[ordered]@{windows_baseline_control=$true;linux_nofile64=$true;ordinary_fixture_identity=$true;
        documents_exact_bytes=$true;all_postings_exact_bytes=$true;all_nonvolatile_manifest_fields=$true}
    $Result.fixture_sha256=$Linux.candidate.fixture_fingerprint.sha256
    $Result.documents_sha256=$Linux.candidate.export.documents_sha256
    $Result.posting_shard_count=$Linux.candidate.export.postings.Count
    $Result.linux_receipt_sha256=Get-FileSha256 $LinuxPath
    $Result.windows_receipt_sha256=Get-FileSha256 $WindowsPath
    $Result.validated_utc=[DateTime]::UtcNow.ToString('o')
    Write-ReviewJson (Join-Path $PublicRoot 'receipt.json') $Result
} catch {
    Save-ReviewInvocationFailure $_ 'owner-pr12-parity'
    $Result.passed=$false
    $Result.error='Required native parity evidence is absent, failed, or differs.'
    Write-ReviewJson (Join-Path $PublicRoot 'receipt.json') $Result
    throw 'Native parity comparison failed; no production-readiness claim is made.'
}

} catch {
  Save-ReviewInvocationFailure $_ 'owner-invocation'
  throw 'Owner review harness invocation failed; bounded public metadata only.'
}
