# Copyright (c) 2026 beat-parkinsons contributors. All rights reserved.
[CmdletBinding()]
param(
  [Parameter(Mandatory)][ValidateSet('pr12')][string]$Unit,
  [Parameter(Mandatory)][ValidateSet('linux-x86_64','windows-i386','parity')][string]$Phase
)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
if($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted'){
  throw 'This controller is restricted to an ephemeral GitHub-hosted job.'
}
if($env:GITHUB_WORKFLOW_SHA -and $env:GITHUB_WORKFLOW_SHA -cne $env:GITHUB_SHA){throw 'Unexpected workflow/source commit mismatch for this push controller.'}
$Repository='mr-highball/beat-parkinsons'
$Branch='refs/heads/community-review/pr12-validation-20261204'
if($env:GITHUB_REPOSITORY -cne $Repository -or $env:GITHUB_REF -cne $Branch -or $env:GITHUB_EVENT_NAME -cne 'push'){
  throw 'Unexpected repository, event or validation branch.'
}
$Control=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$Plan=Get-Content -LiteralPath (Join-Path $Control 'candidate-plan.json') -Raw | ConvertFrom-Json -AsHashtable
if($Plan.schema -cne 'community-review-plan-1' -or $Plan.repository -cne $Repository){throw 'Unexpected plan schema/repository.'}
$Entry=$Plan.units[$Unit]
if(-not $Entry -or $Entry.approved_for_execution -ne $true){throw "The $Unit execution plan has not been finalized and reviewed."}
foreach($Value in @($Entry.subject_sha,$Entry.subject_base_sha,$Entry.trusted_fixture_sha,$Plan.required_master_sha,$env:GITHUB_SHA)){
  if($Value -notmatch '^[0-9a-f]{40}$'){throw 'A required immutable SHA is missing.'}
}
if($Entry.subject_base_sha -cne $Plan.required_master_sha){throw 'Subject was not reconciled to the required master.'}
if(-not $Entry.required_harness_files -or -not $Entry.harness_sha256){throw 'Missing reviewed harness manifest.'}
foreach($Relative in $Entry.required_harness_files){
  if($Relative -notmatch '^(harness|pr11|pr12|medical)/[A-Za-z0-9_./-]+$' -or $Relative.Contains('..')){
    throw 'Unsafe harness path.'
  }
  $Expected=$Entry.harness_sha256[$Relative]
  if($Expected -notmatch '^[0-9a-f]{64}$'){throw "Missing reviewed harness digest: $Relative"}
  $Path=[IO.Path]::GetFullPath((Join-Path $Control $Relative))
  if(-not $Path.StartsWith($Control+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)){throw 'Harness path escaped control checkout.'}
  if(-not (Test-Path -LiteralPath $Path -PathType Leaf)){throw "Missing maintainer harness: $Relative"}
  if((Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Expected){throw "Harness digest mismatch: $Relative"}
}
$Headers=@{Accept='application/vnd.github+json';'User-Agent'='beat-parkinsons-maintainer-review'}
$Api='https://api.github.com/repos/'+$Repository
# Public read-only API calls; no token, secret or credential is exported.
$Master=Invoke-RestMethod ($Api+'/commits/master') -Headers $Headers
if($Master.sha -cne $Plan.required_master_sha){throw 'Master changed: rebase, review and rerun before accepting this subject.'}
$Comparison=Invoke-RestMethod ($Api+'/compare/'+$Entry.subject_base_sha+'...'+$Entry.subject_sha) -Headers $Headers
if($Comparison.status -notin @('ahead','identical') -or $Comparison.merge_base_commit.sha -cne $Entry.subject_base_sha){
  throw 'The code-only subject is not based on the approved fresh master.'
}
if($Comparison.files.Count -gt 250){throw 'Comparison exceeds this bounded review.'}
$Changed=@($Comparison.files | ForEach-Object {$_.filename})
foreach($Path in $Changed){
  if($Path -like '.github/*' -or $Path -like '.ci/*' -or $Path -notin $Entry.allowed_changed_paths){
    throw "Unapproved subject path: $Path"
  }
}
$ForbiddenAncestors=@()
if($Entry.ContainsKey('forbidden_ancestor_shas')){$ForbiddenAncestors=@($Entry['forbidden_ancestor_shas'])}
$RequireForbidden=$Entry.ContainsKey('require_forbidden_ancestor_resolution') -and $Entry['require_forbidden_ancestor_resolution'] -eq $true
if($Unit -ceq 'pr13-pr14' -and '3395159dcacc1a7f1bf76158d4294ccab4e8691c' -notin $ForbiddenAncestors){throw 'The source-only subject must explicitly exclude the unsupported historical commit.'}
if($RequireForbidden -and $ForbiddenAncestors.Count -eq 0){
  throw 'Resolve the excluded historical commit to its full SHA before this source-only job.'
}
foreach($Forbidden in $ForbiddenAncestors){
  if($Forbidden -notmatch '^[0-9a-f]{40}$'){throw 'Unresolved forbidden ancestry SHA.'}
  $Check=Invoke-RestMethod ($Api+'/compare/'+$Forbidden+'...'+$Entry.subject_sha) -Headers $Headers
  if($Check.merge_base_commit.sha -ceq $Forbidden){throw 'Excluded historical ancestry reached the source-only subject.'}
}
$Originals=@()
foreach($Number in $Entry.original_pr_heads.Keys){
  $Original=Invoke-RestMethod ($Api+'/pulls/'+$Number) -Headers $Headers
  if($Original.state -cne 'open' -or $Original.head.sha -cne $Entry.original_pr_heads[$Number]){
    throw 'Original PR changed or closed; refresh its disposition and reviewed-head record.'
  }
  $Originals+=[ordered]@{number=[int]$Number;head_sha=$Original.head.sha;base_sha=$Original.base.sha}
}
$Output=[IO.Path]::GetFullPath((Join-Path $env:RUNNER_TEMP ('community-review/'+$Unit+'-'+$Phase)))
$RunnerTemp=[IO.Path]::GetFullPath($env:RUNNER_TEMP)
if(-not $Output.StartsWith($RunnerTemp+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)){throw 'Output path escaped runner temp.'}
if($IsWindows -and [IO.Path]::GetPathRoot($Output) -like 'C:*'){throw 'Expected a hosted non-C work/temp drive.'}
New-Item -ItemType Directory -Path $Output,(Join-Path $Output 'temp'),(Join-Path $Output 'public') -Force | Out-Null
$Temporary=Join-Path $Output 'temp'
$Variables=[ordered]@{
  TEMP=$Temporary;TMP=$Temporary;TMPDIR=$Temporary;SQLITE_TMPDIR=$Temporary
  PSModuleAnalysisCachePath=(Join-Path $Temporary 'ps-analysis.cache')
  PYTHONPYCACHEPREFIX=(Join-Path $Temporary 'python-cache')
  PYTHONDONTWRITEBYTECODE='1';GIT_OPTIONAL_LOCKS='0';COMMUNITY_REVIEW_OUTPUT=$Output
}
foreach($Key in $Variables.Keys){
  [Environment]::SetEnvironmentVariable($Key,$Variables[$Key],'Process')
  Add-Content -LiteralPath $env:GITHUB_ENV -Value ($Key+'='+$Variables[$Key]) -Encoding utf8
}
$Context=[ordered]@{
  schema='community-review-context-1';unit=$Unit;phase=$Phase
  validation_workflow_sha=$env:GITHUB_SHA;github_workflow_sha=$env:GITHUB_WORKFLOW_SHA;run_id=$env:GITHUB_RUN_ID;run_attempt=$env:GITHUB_RUN_ATTEMPT;subject_sha=$Entry.subject_sha
  subject_base_sha=$Entry.subject_base_sha;trusted_fixture_sha=$Entry.trusted_fixture_sha
  original_pr_heads=$Originals;image_os=$env:ImageOS;image_version=$env:ImageVersion
  corpus_complete=$false;allowed_changed_paths=$Entry.allowed_changed_paths
  note='A green validation-branch run is evidence for subject_sha, not an original-PR check or production deployment.'
}
$Context|ConvertTo-Json -Depth 10|Set-Content -LiteralPath (Join-Path $Output 'public/run-context.json') -Encoding utf8
$ExecutionPlan=''
if($Unit -ceq 'pr12'){
  $ExecutionPlan=Join-Path $Output 'native-execution-plan.json'
  $Native=[ordered]@{
    schema_version='pr12-maintainer-review-plan-1';approved=$true
    candidate_sha=$Entry.subject_sha;baseline_sha=$Entry.trusted_fixture_sha
    trusted_fixture_sha=$Entry.trusted_fixture_sha;subject_base_sha=$Entry.subject_base_sha
    original_pr_head_sha=$Entry.original_pr_heads['12']
    approved_wfc_sha='47fa3d8cb8f0f72bf53943eb5eb79758c8f22ce4';workflow_sha=$env:GITHUB_SHA
    source_hashes=$Entry.source_hashes;native_harness_hashes=$Entry.native_harness_hashes
  }
  $Native|ConvertTo-Json -Depth 15|Set-Content -LiteralPath $ExecutionPlan -Encoding utf8
}
$StepOutputs=[ordered]@{
  subject_sha=$Entry.subject_sha;fixture_sha=$Entry.trusted_fixture_sha;base_sha=$Entry.subject_base_sha
  execution_plan_file=$ExecutionPlan;output_root=$Output
}
foreach($OutputKey in $StepOutputs.Keys){
  Add-Content -LiteralPath $env:GITHUB_OUTPUT -Value ($OutputKey+'='+$StepOutputs[$OutputKey]) -Encoding utf8
}
