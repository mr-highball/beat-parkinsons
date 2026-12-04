# Copyright (c) 2026 beat-parkinsons contributors. All rights reserved.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$CandidateRoot,
    [Parameter(Mandatory)][string]$BaselineRoot,
    [Parameter(Mandatory)][string]$Compiler,
    [Parameter(Mandatory)][string]$ExpectedCandidateSha,
    [Parameter(Mandatory)][string]$ReviewPlanFile,
    [Parameter(Mandatory)][string]$OutputRoot
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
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
    $env:GITHUB_EVENT_NAME -notin @('push','workflow_dispatch') -or
    $env:RUNNER_OS -notin @('Linux','Windows') -or $env:RUNNER_ARCH -cne 'X64') {
    throw 'This harness runs only in the authorized ephemeral GitHub-hosted review workflow.'
}
$Plan = [IO.File]::ReadAllText($ReviewPlanFile,[Text.Encoding]::UTF8) | ConvertFrom-Json -AsHashtable -Depth 100
foreach ($Key in @('schema_version','approved','candidate_sha','baseline_sha','trusted_fixture_sha',
    'original_pr_head_sha','approved_wfc_sha','workflow_sha','source_hashes','native_harness_hashes')) {
    if (-not $Plan.Contains($Key)) { throw "Review plan is missing $Key." }
}
if ($Plan.schema_version -cne 'pr12-maintainer-review-plan-1' -or $Plan.approved -ne $true -or
    $Plan.candidate_sha -cne $ExpectedCandidateSha -or $ExpectedCandidateSha -notmatch '^[0-9a-f]{40}$' -or
    $Plan.baseline_sha -notmatch '^[0-9a-f]{40}$' -or
    $Plan.trusted_fixture_sha -cne '87d6f6924c255061a8bb91014b75855a53535b95' -or
    $Plan.original_pr_head_sha -cne '815482058f3e2de2c533af7a425d64ef4ebf089e' -or
    $Plan.approved_wfc_sha -cne '47fa3d8cb8f0f72bf53943eb5eb79758c8f22ce4' -or
    $Plan.workflow_sha -cne $env:GITHUB_SHA -or $Plan.workflow_sha -notmatch '^[0-9a-f]{40}$' -or
    $Plan.source_hashes -isnot [Collections.IDictionary] -or
    $Plan.native_harness_hashes -isnot [Collections.IDictionary]) {
    throw 'The independently approved execution plan does not match this workflow or candidate.'
}
foreach ($Required in @('Native.Common.ps1','Invoke-Pr12Validation.ps1','Compare-NativeEvidence.ps1',
    'sqlite.abi.lpr','catalog.fixture.lpr','limit.launcher.lpr','news.references.lpr')) {
    if (-not $Plan.native_harness_hashes.Contains($Required)) { throw 'The native harness hash manifest is incomplete.' }
}
foreach ($Name in $Plan.native_harness_hashes.Keys) {
    if ($Name -notmatch '^[A-Za-z0-9._-]+$' -or $Plan.native_harness_hashes[$Name] -notmatch '^[0-9a-f]{64}$' -or
        (Get-FileHash -LiteralPath (Join-Path $PSScriptRoot $Name) -Algorithm SHA256).Hash.ToLowerInvariant() -cne
        $Plan.native_harness_hashes[$Name]) { throw 'A native harness file differs from its approved hash.' }
}
. (Join-Path $PSScriptRoot 'Native.Common.ps1')

$OutputRoot = Assert-Within $env:RUNNER_TEMP $OutputRoot
Assert-Condition (-not (Test-Path -LiteralPath $OutputRoot)) 'Native OutputRoot must be fresh.'
$CandidateRoot = Assert-Within $env:GITHUB_WORKSPACE $CandidateRoot
$BaselineRoot = Assert-Within $env:GITHUB_WORKSPACE $BaselineRoot
$script:PrivateRoot = Join-Path $OutputRoot 'private'
$script:LogRoot = Join-Path $script:PrivateRoot 'logs'
$PublicRoot = Join-Path $OutputRoot 'public'
$RuntimeRoot = Join-Path $script:PrivateRoot 'runtime-temp'
foreach ($Directory in @($script:PrivateRoot,$script:LogRoot,$PublicRoot,$RuntimeRoot)) {
    $null = [IO.Directory]::CreateDirectory($Directory)
}
foreach ($Name in @('TEMP','TMP','TMPDIR','SQLITE_TMPDIR','PYTHONPYCACHEPREFIX')) {
    [Environment]::SetEnvironmentVariable($Name,$RuntimeRoot,'Process')
}
$env:PSModuleAnalysisCachePath = Join-Path $RuntimeRoot 'native-ps.cache'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:GIT_OPTIONAL_LOCKS = '0'
$env:GIT_CONFIG_COUNT = '1'
$env:GIT_CONFIG_KEY_0 = 'core.autocrlf'
$env:GIT_CONFIG_VALUE_0 = 'false'
$script:CurrentGate = 'reviewed-inputs'
$Receipt = [ordered]@{
    schema_version='pr12-maintainer-native-evidence-1'; passed=$false
    os=$env:RUNNER_OS; runner_arch=$env:RUNNER_ARCH
    candidate_sha=$ExpectedCandidateSha; baseline_sha=$Plan.baseline_sha
    trusted_fixture_sha=$Plan.trusted_fixture_sha; original_pr_head_sha=$Plan.original_pr_head_sha
    approved_wfc_sha=$Plan.approved_wfc_sha; workflow_sha=$Plan.workflow_sha
    corpus_complete=$false; normalized_paths=@('catalog.refreshed_at_utc')
    source_hashes_sha256=(Get-TextSha256 (Get-CanonicalJson $Plan.source_hashes))
    native_harness_hashes_sha256=(Get-TextSha256 (Get-CanonicalJson $Plan.native_harness_hashes))
    checks=[ordered]@{}
}
if ($Plan.Contains('subject_base_sha')) { $Receipt.subject_base_sha=$Plan.subject_base_sha }

function Get-ToolData($Rpc) {
    Assert-Condition (-not $Rpc.Contains('error') -and $Rpc.Contains('result')) 'MCP returned a protocol error.'
    Assert-Condition (-not ($Rpc.result.Contains('isError') -and $Rpc.result.isError)) 'MCP tool failed.'
    Assert-Condition ($Rpc.result.content.Count -eq 1 -and $Rpc.result.content[0].type -eq 'text') 'Unexpected MCP content.'
    return ($Rpc.result.content[0].text | ConvertFrom-Json -AsHashtable -Depth 100)
}
function Test-Mcp([string]$Binary,[string]$Root,[string]$ExpectedSha,[string]$Tag,$Fixture) {
    $Messages = @(
        @{jsonrpc='2.0';id=1;method='initialize';params=@{protocolVersion='2025-11-25';capabilities=@{};clientInfo=@{name='maintainer-native-gate';version='1'}}},
        @{jsonrpc='2.0';id=2;method='tools/call';params=@{name='oracle_status';arguments=@{}}},
        @{jsonrpc='2.0';id=3;method='tools/call';params=@{name='oracle_search_catalog';arguments=@{terms='nativefixturematch';limit=2}}},
        @{jsonrpc='2.0';id=4;method='tools/call';params=@{name='oracle_find_sources';arguments=@{identifiers=@('PMID:85000001')}}},
        @{jsonrpc='2.0';id=5;method='tools/call';params=@{name='oracle_read_source';arguments=@{path=$Fixture.source_path;offset=0}}}
    )
    $Lines = ($Messages | ForEach-Object { $_ | ConvertTo-Json -Depth 30 -Compress }) -join [char]10
    $Raw = Invoke-CheckedProcess $Binary @('serve',$Root) $script:PrivateRoot ('mcp-' + $Tag) 300 ($Lines + [char]10)
    $Responses = @($Raw.Split([char]10,[StringSplitOptions]::RemoveEmptyEntries) |
        ForEach-Object { $_ | ConvertFrom-Json -AsHashtable -Depth 100 })
    Assert-Condition ($Responses.Count -eq 5) 'MCP did not return exactly the requested responses.'
    foreach ($Index in 0..4) { Assert-Condition ($Responses[$Index].id -eq ($Index+1)) 'MCP response ID/order mismatch.' }
    $Status = Get-ToolData $Responses[1]
    Assert-Condition ($Status.claims.revision -ceq $ExpectedSha -and $Status.claims.frozen_claims -eq 6930) 'MCP did not read the frozen model at the exact subject commit.'
    Assert-Condition ($Status.catalog.indexed -eq 4 -and $Status.catalog.read_errors -eq 0) 'MCP did not read the owned corpus.'
    $Search = Get-ToolData $Responses[2]
    Assert-Condition ($Search.total -eq 2 -and $Search.matches.Count -eq 2) 'MCP ordinary search mismatch.'
    $Identifiers = Get-ToolData $Responses[3]
    Assert-Condition ($Identifiers.results.Count -eq 1 -and $Identifiers.results[0].matches.Count -eq 1 -and
        $Identifiers.results[0].matches[0].path -ceq $Fixture.source_path) 'MCP exact identifier path mismatch.'
    $Source=Get-ToolData $Responses[4]
    $ExpectedHash=Get-FileSha256 (Join-Path $Root $Fixture.source_path)
    Assert-Condition ($Source.path -ceq $Fixture.source_path -and $Source.offset -eq 0 -and
        -not $Source.Contains('next_offset') -and (Get-TextSha256 $Source.text) -ceq $ExpectedHash) 'MCP UTF-8 source-read bytes or exact path differ.'
    return [ordered]@{passed=$true; frozen_revision=$Status.claims.revision; frozen_claims=$Status.claims.frozen_claims;
        search_matches=$Search.total;source_path=$Source.path;source_sha256=$ExpectedHash}
}
function Test-Http([string]$Binary,[string]$Root,[string]$ExpectedSha,[string]$Tag,$Fixture) {
    $WebRoot = Join-Path $Root 'build/parkinsons-oracle/web'
    $null = [IO.Directory]::CreateDirectory($WebRoot)
    [IO.File]::WriteAllText((Join-Path $WebRoot 'index.html'),
        '<!doctype html><title>Maintainer transport fixture</title><p>Owned API fixture</p>',[Text.UTF8Encoding]::new($false))
    $Listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,0)
    $Listener.Start()
    $Port = ([Net.IPEndPoint]$Listener.LocalEndpoint).Port
    $Listener.Stop()
    $Server = [Diagnostics.Process]::new()
    $Server.StartInfo = New-ScrubbedProcessInfo $Binary @('web',$Root,[string]$Port) $script:PrivateRoot
    $Started=$false
    $OutTask=$null;$ErrTask=$null
    $Handler=[Net.Http.HttpClientHandler]::new()
    $Handler.AllowAutoRedirect=$false
    $Handler.UseProxy=$false
    $Client=[Net.Http.HttpClient]::new($Handler)
    $Client.Timeout=[TimeSpan]::FromSeconds(3)
    try {
        Assert-Condition ($Server.Start()) 'Could not start owned HTTP test process.'
        $Started=$true
        $OutTask=$Server.StandardOutput.ReadToEndAsync()
        $ErrTask=$Server.StandardError.ReadToEndAsync()
        $Server.StandardInput.Close()
        $Deadline=[DateTime]::UtcNow.AddSeconds(60)
        $Ready=$false
        while ([DateTime]::UtcNow -lt $Deadline -and -not $Server.HasExited) {
            try {
                $Response=$Client.GetAsync("http://127.0.0.1:$Port/health").GetAwaiter().GetResult()
                try { if ([int]$Response.StatusCode -eq 200) { $Ready=$true; break } }
                finally { $Response.Dispose() }
            } catch { }
            Start-Sleep -Milliseconds 200
        }
        Assert-Condition $Ready 'The owned HTTP process did not become ready.'
        $SourceHash=''
        foreach($Request in @(
            @{name='oracle_status';arguments=@{}},
            @{name='oracle_read_source';arguments=@{path=$Fixture.source_path;offset=0}}
        )){
            $Payload=$Request | ConvertTo-Json -Compress
            $Content=[Net.Http.StringContent]::new($Payload,[Text.Encoding]::UTF8,'application/json')
            try { $Response=$Client.PostAsync("http://127.0.0.1:$Port/api/oracle",$Content).GetAwaiter().GetResult() }
            finally { $Content.Dispose() }
            try {
                Assert-Condition ([int]$Response.StatusCode -eq 200) 'HTTP JSON route failed.'
                Assert-Condition ($null -ne $Response.Content.Headers.ContentType -and
                    $Response.Content.Headers.ContentType.MediaType -ieq 'application/json') 'HTTP route did not return application/json.'
                $Data=$Response.Content.ReadAsStringAsync().GetAwaiter().GetResult() | ConvertFrom-Json -AsHashtable -Depth 100
                if($Request.name -ceq 'oracle_status'){
                    Assert-Condition ($Data.claims.revision -ceq $ExpectedSha -and $Data.catalog.indexed -eq 4 -and $Data.catalog.read_errors -eq 0) 'HTTP route returned another snapshot or corpus.'
                }else{
                    $SourceHash=Get-FileSha256 (Join-Path $Root $Fixture.source_path)
                    Assert-Condition ($Data.path -ceq $Fixture.source_path -and $Data.offset -eq 0 -and
                        -not $Data.Contains('next_offset') -and (Get-TextSha256 $Data.text) -ceq $SourceHash) 'HTTP UTF-8 source-read bytes or exact path differ.'
                }
            } finally { $Response.Dispose() }
        }
        return [ordered]@{passed=$true; route='/api/oracle';media_type='application/json';frozen_revision=$ExpectedSha;
            source_path=$Fixture.source_path;source_sha256=$SourceHash}
    } finally {
        if ($Started) {
            if (-not $Server.HasExited) { $Server.Kill($true); $Server.WaitForExit() }
            if($null -ne $OutTask){[IO.File]::WriteAllText((Join-Path $script:LogRoot ("http-$Tag.stdout.txt")),$OutTask.GetAwaiter().GetResult(),[Text.UTF8Encoding]::new($false))}
            if($null -ne $ErrTask){[IO.File]::WriteAllText((Join-Path $script:LogRoot ("http-$Tag.stderr.txt")),$ErrTask.GetAwaiter().GetResult(),[Text.UTF8Encoding]::new($false))}
        }
        $Server.Dispose(); $Client.Dispose(); $Handler.Dispose()
    }
}

function New-NewsTestData {
    $Root=Join-Path $script:PrivateRoot 'news-test-data'
    Assert-Condition (-not (Test-Path -LiteralPath $Root)) 'News test data root must be fresh.'
    $null=[IO.Directory]::CreateDirectory($Root)
    $Copied=[Collections.Generic.List[object]]::new()
    $Evidence=[Collections.Generic.List[object]]::new()
    foreach($Part in @(
        @{path='news/articles';filter='*.md'},
        @{path='news/evidence';filter='*.json'},
        @{path='experiments/1000_see_what_sticks_food_all_recipes/recipes';filter='*.json'}
    )){
        $From=Join-Path $CandidateRoot $Part.path
        $To=Join-Path $Root $Part.path
        $null=[IO.Directory]::CreateDirectory($To)
        $Files=@(Get-ChildItem -LiteralPath $From -Filter $Part.filter -File | Sort-Object Name -CaseSensitive)
        Assert-Condition ($Files.Count -gt 0) 'Required news-test input collection is empty.'
        foreach($File in $Files){
            Assert-Condition (($File.Attributes -band [IO.FileAttributes]::ReparsePoint) -eq 0) 'News test inputs must be ordinary reviewed files.'
            if($Part.path -ceq 'news/evidence'){
                $Relative=$Part.path+'/'+$File.Name
                $Blob=Copy-ReviewedGitBlob $CandidateRoot $ExpectedCandidateSha $Relative $Root ('news-evidence-'+$Evidence.Count)
                Assert-Condition ($Blob.sha256 -ceq (Get-FileSha256 $File.FullName)) 'News evidence differs from its exact committed proof bytes.'
                $Evidence.Add($Blob)
            }else{
                $Destination=Assert-Within $Root (Join-Path $To $File.Name)
                [IO.File]::Copy($File.FullName,$Destination,$false)
                $Hash=Get-FileSha256 $Destination
                Assert-Condition ($Hash -ceq (Get-FileSha256 $File.FullName)) 'News test input copy changed bytes.'
                $Copied.Add([ordered]@{path=($Part.path+'/'+$File.Name);sha256=$Hash;bytes=$File.Length})
            }
        }
    }
    $Lister=Compile-Pascal (Join-Path $PSScriptRoot 'news.references.lpr') $BaselineRoot 'news-reference-lister'
    $Raw=Invoke-CheckedProcess $Lister @($CandidateRoot) $script:PrivateRoot 'news-reference-list' 120
    $Paths=$Raw | ConvertFrom-Json -NoEnumerate
    Assert-Condition ($Paths -is [array] -and $Paths.Count -gt 0 -and $Paths.Count -le 256) 'Unexpected bounded news-reference list.'
    $Seen=[Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    $Archives=[Collections.Generic.List[object]]::new()
    foreach($Relative in $Paths){
        Assert-Condition ($Relative -is [string] -and $Relative.StartsWith('research/',[StringComparison]::Ordinal) -and
            $Relative -notmatch '(^/|\\|:|\x00|\r|\n|(^|/)\.\.?(/|$))' -and
            [IO.Path]::GetExtension($Relative).ToLowerInvariant() -in @('.txt','.md','.tsv') -and
            $Seen.Add($Relative)) 'Unsafe or duplicate news archive reference.'
        $Blob=Copy-ReviewedGitBlob $CandidateRoot $ExpectedCandidateSha $Relative $Root ('news-archive-'+$Archives.Count)
        $Archives.Add($Blob)
    }
    $Manifest=[ordered]@{source_revision=$ExpectedCandidateSha;parser_revision=$Plan.trusted_fixture_sha;
        article_recipe_files=$Copied.ToArray();evidence_blobs=$Evidence.ToArray();archive_blobs=$Archives.ToArray()}
    Write-ReviewJson (Join-Path $script:PrivateRoot 'news-test-data-manifest.json') $Manifest
    $script:NewsDataRoot=$Root
    return [ordered]@{passed=$true;source_revision=$ExpectedCandidateSha;parser_revision=$Plan.trusted_fixture_sha;
        article_recipe_file_count=$Copied.Count;article_recipe_manifest_sha256=(Get-TextSha256 (Get-CanonicalJson $Copied.ToArray()));
        evidence_blob_count=$Evidence.Count;evidence_blobs=$Evidence.ToArray();archive_blobs=$Archives.ToArray();manifest_sha256=(Get-TextSha256 (Get-CanonicalJson $Manifest))}
}
function Test-WindowsCatalogPrograms([string]$TrustedTestRoot) {
    $Relative='experiments/tools/parkinsons-oracle/catalog.sourcekinds.tests.lpr'
    Assert-Condition ($Plan.source_hashes.Contains($Relative)) 'The reviewed Windows catalog program hash is required.'
    $Rows=[Collections.Generic.List[object]]::new()
    foreach($Case in @(
        @{kind='trusted';root=$BaselineRoot;copy='catalog.trusted.lpr';revision=$Plan.trusted_fixture_sha;minimum=1},
        @{kind='candidate';root=$CandidateRoot;copy='reviewedCatalog.lpr';revision=$ExpectedCandidateSha;minimum=30}
    )){
        $Original=Join-Path $Case.root $Relative
        $Copy=Join-Path $TrustedTestRoot $Case.copy
        [IO.File]::Copy($Original,$Copy,$false)
        $Hash=Get-FileSha256 $Copy
        Assert-Condition ($Hash -ceq (Get-FileSha256 $Original)) 'Catalog fixture copy changed bytes.'
        if($Case.kind -ceq 'candidate'){
            Assert-Condition ($Hash -ceq $Plan.source_hashes[$Relative]) 'Reviewed Windows test program hash mismatch.'
        }
        $Fixture=Join-Path $CandidateRoot ('build/maintainer-ci/catalog-'+$Case.kind+'/fixture')
        $null=Assert-Within (Join-Path $CandidateRoot 'build') $Fixture
        Assert-Condition (-not (Test-Path -LiteralPath $Fixture)) 'Catalog test fixture path must not exist.'
        $null=Invoke-CheckedProcess 'git' @('--no-optional-locks','-C',$CandidateRoot,'check-ignore','--quiet','--no-index','--',
            ('build/maintainer-ci/catalog-'+$Case.kind+'/fixture')) $script:PrivateRoot ('catalog-ignore-'+$Case.kind) 30
        $Binary=Compile-Pascal $Copy $CandidateRoot ('catalog-program-'+$Case.kind)
        $Output=Invoke-CheckedProcess $Binary @($Fixture) $script:PrivateRoot ('catalog-program-'+$Case.kind) 300
        Assert-Condition ($Output -match '(?m)^(\d+)\s+catalog .*checks passed\.\s*$') 'Catalog test did not report completed checks.'
        $Count=[int]$Matches[1]
        Assert-Condition ($Count -ge $Case.minimum) 'The Windows catalog fixture skipped required ordinary checks.'
        $Rows.Add([ordered]@{kind=$Case.kind;passed=$true;source_revision=$Case.revision;source_sha256=$Hash;
            target='win32-i386';check_count=$Count;fixture_fresh=$true;fixture_under_ignored_subject_build=$true;
            linux_link_cases_executed=$false})
    }
    return ,($Rows.ToArray())
}

function Test-NativeSubject([string]$Root,[string]$ExpectedSha,[string]$Tag,[bool]$LimitDescriptors) {
    Assert-Condition (-not (Test-Path -LiteralPath (Join-Path $Root 'research'))) 'The subject checkout must initially exclude research.'
    Assert-Condition (-not (Test-Path -LiteralPath (Join-Path $Root 'build/parkinsons-oracle/catalog.sqlite3'))) 'A default database already exists.'
    $Driver=Compile-Pascal (Join-Path $PSScriptRoot 'catalog.fixture.lpr') $Root ('catalog-' + $Tag)
    $FixtureFile=Join-Path $script:PrivateRoot ("catalog-$Tag.json")
    $null=Invoke-CheckedProcess $Driver @($Root,$FixtureFile) $script:PrivateRoot ('catalog-' + $Tag) 300
    $Fixture=Read-ReviewJson $FixtureFile
    Assert-Condition ($Fixture.passed -eq $true -and $Fixture.corpus_complete -eq $false -and
        $Fixture.final_document_count -eq 4 -and $Fixture.checks.Count -ge 20) 'Owned catalog fixture did not pass every required phase.'
    $Fingerprint=Get-FixtureFingerprint $Root
    $Binary=Compile-Pascal (Join-Path $Root 'experiments/tools/parkinsons-oracle/parkinsons-oracle.lpr') $Root ('main-' + $Tag)
    $Indexed=Invoke-CheckedProcess $Binary @('index',$Root) $script:PrivateRoot ('index-' + $Tag) 300 | ConvertFrom-Json -AsHashtable
    Assert-Condition ($Indexed.indexed -eq 4 -and $Indexed.read_errors -eq 0 -and
        $Indexed.revision -eq $Fixture.final_revision) 'Actual index CLI changed an unchanged owned corpus.'
    $Status=Invoke-CheckedProcess $Binary @('status',$Root) $script:PrivateRoot ('status-' + $Tag) 300 | ConvertFrom-Json -AsHashtable -Depth 100
    Assert-Condition ($Status.claims.revision -ceq $ExpectedSha -and $Status.catalog.indexed -eq 4) 'Actual status CLI snapshot mismatch.'
    $Mcp=Test-Mcp $Binary $Root $ExpectedSha $Tag $Fixture
    $Http=Test-Http $Binary $Root $ExpectedSha $Tag $Fixture
    $ModelRoot=Join-Path $script:PrivateRoot ('model-' + $Tag)
    if ($LimitDescriptors) {
        $null=Invoke-CheckedProcess $script:LimitLauncher @($Binary,'model',$Root,$ModelRoot,'https://github.com/mr-highball/beat-parkinsons') $script:PrivateRoot ('model-' + $Tag) 600
        $LimitLog=[IO.File]::ReadAllText((Join-Path $script:LogRoot ("model-$Tag.stderr.txt")))
        Assert-Condition ($LimitLog.Contains('Maintainer launcher verified RLIMIT_NOFILE=64')) 'Descriptor-bound export was not actually exercised.'
    } else {
        $null=Invoke-CheckedProcess $Binary @('model',$Root,$ModelRoot,'https://github.com/mr-highball/beat-parkinsons') $script:PrivateRoot ('model-' + $Tag) 600
    }
    Assert-Condition (Test-Path -LiteralPath (Join-Path $ModelRoot 'claims.json') -PathType Leaf) 'Actual model CLI omitted claims.json.'
    $Claims=Read-ReviewJson (Join-Path $ModelRoot 'claims.json')
    Assert-Condition ($Claims.revision -ceq $ExpectedSha) 'Actual model CLI used another Git revision.'
    $Export=Get-ExportEvidence (Join-Path $ModelRoot 'search') 4
    $FingerprintAfter=Get-FixtureFingerprint $Root
    Assert-Condition ($Fingerprint.sha256 -ceq $FingerprintAfter.sha256) 'Read-only native transport/export phases changed the owned research bytes.'
    return [ordered]@{passed=$true; fixture=$Fixture; fixture_fingerprint=$Fingerprint
        mcp=$Mcp; http=$Http; export=$Export; nofile64=$LimitDescriptors}
}
try {
    Assert-Condition ((Get-CheckoutSha $CandidateRoot 'candidate-head') -ceq $ExpectedCandidateSha) 'Candidate checkout is not the exact approved commit.'
    Assert-Condition ((Get-CheckoutSha $BaselineRoot 'baseline-head') -ceq $Plan.trusted_fixture_sha) 'Baseline checkout is not the trusted fixture commit.'
    Assert-CleanCheckout $CandidateRoot 'candidate-clean'
    Assert-CleanCheckout $BaselineRoot 'baseline-clean'
    Assert-SourceHashes $CandidateRoot $Plan.source_hashes
    $WfcRoot=Join-Path $CandidateRoot 'experiments/tools/vendor/wfc'
    Assert-Condition ((Get-CheckoutSha $WfcRoot 'wfc-head') -ceq $Plan.approved_wfc_sha) 'WFC is not the approved immutable revision.'
    Assert-CleanCheckout $WfcRoot 'wfc-clean'
    $script:WfcSource=Join-Path $WfcRoot 'src'
    $Receipt.checks.reviewed_inputs=$true
    $script:CurrentGate='toolchain'
    $script:Fpc=(Get-Command $Compiler -CommandType Application -ErrorAction Stop).Source
    $Version=(Invoke-CheckedProcess $script:Fpc @('-iV') $script:PrivateRoot 'fpc-version' 30).Trim()
    $Cpu=(Invoke-CheckedProcess $script:Fpc @('-iTP') $script:PrivateRoot 'fpc-cpu' 30).Trim()
    $Target=(Invoke-CheckedProcess $script:Fpc @('-iTO') $script:PrivateRoot 'fpc-os' 30).Trim()
    Assert-Condition ($Version -ceq '3.2.2') 'This gate requires the reviewed FPC 3.2.2 baseline.'
    Assert-Condition (($IsWindows -and $Cpu -ceq 'i386' -and $Target -ceq 'win32') -or
        ($IsLinux -and $Cpu -ceq 'x86_64' -and $Target -ceq 'linux')) 'Unexpected native compiler CPU/OS target.'
    $Receipt.fpc=[ordered]@{version=$Version;cpu=$Cpu;os=$Target;compiler_sha256=(Get-FileSha256 $script:Fpc)}
    $Receipt.checks.fixed_native_toolchain=$true
    $script:CurrentGate='sqlite-abi'
    $Abi=Compile-Pascal (Join-Path $PSScriptRoot 'sqlite.abi.lpr') '' 'sqlite-abi'
    $Sqlite=Invoke-CheckedProcess $Abi @() $script:PrivateRoot 'sqlite-abi' 60 | ConvertFrom-Json -AsHashtable
    Assert-Condition ($Sqlite.passed -eq $true -and $Sqlite.sqlite_version_number -ge 3043000 -and
        $Sqlite.int64_roundtrip -eq $true -and $Sqlite.utf8_transient_roundtrip -eq $true -and
        $Sqlite.contentless_delete_insert_match_update_replace_delete -eq $true) 'Independent native system SQLite ABI gate failed.'
    $Receipt.sqlite=$Sqlite
    $Receipt.checks.system_sqlite_abi=$true
    $script:CurrentGate='trusted-portability'
    $TrustedTests=Join-Path $script:PrivateRoot 'trusted-tests'
    $null=[IO.Directory]::CreateDirectory($TrustedTests)
    $Receipt.news_test_data=New-NewsTestData
    $Receipt.checks.news_reference_data=$true
    $Suites=[Collections.Generic.List[object]]::new()
    foreach ($Name in @('compat.tests.lpr','graph.tests.lpr','presentation.tests.lpr','selection.tests.lpr',
        'rubric.tests.lpr','ingredients.tests.lpr','recipes.tests.lpr','news.tests.lpr')) {
        $From=Join-Path $BaselineRoot ('experiments/tools/parkinsons-oracle/' + $Name)
        $Copy=Join-Path $TrustedTests $Name
        [IO.File]::Copy($From,$Copy,$false)
        Assert-Condition ((Get-FileSha256 $From) -ceq (Get-FileSha256 $Copy)) 'A trusted test copy changed.'
        $Test=Compile-Pascal $Copy $CandidateRoot ([IO.Path]::GetFileNameWithoutExtension($Name))
        $SuiteRoot=if($Name -ceq 'news.tests.lpr'){$script:NewsDataRoot}else{$CandidateRoot}
        $null=Invoke-CheckedProcess $Test @($SuiteRoot) $script:PrivateRoot ('suite-' + $Name) 300
        $Suites.Add([ordered]@{name=$Name;passed=$true;source_sha=$Plan.trusted_fixture_sha;source_sha256=(Get-FileSha256 $Copy)})
    }
    $Receipt.trusted_suites=$Suites.ToArray()
    $Receipt.checks.eight_trusted_portability_suites=$true
    if($IsWindows){
        $script:CurrentGate='windows-explicit-catalog-programs'
        $Receipt.windows_catalog_programs=Test-WindowsCatalogPrograms $TrustedTests
        $Receipt.checks.windows_explicit_catalog_programs=$true
    }
    $script:CurrentGate='native-candidate'
    if ($IsLinux) { $script:LimitLauncher=Compile-Pascal (Join-Path $PSScriptRoot 'limit.launcher.lpr') '' 'limit-launcher' }
    $Receipt.candidate=Test-NativeSubject $CandidateRoot $ExpectedCandidateSha 'candidate' $IsLinux
    $Receipt.checks.ordinary_catalog_cli_mcp_http_export=$true
    if ($IsLinux) {
        $Receipt.checks.nofile64_export=$true
        $Receipt.windows_baseline_required=$true
    } else {
        $script:CurrentGate='windows-baseline-control'
        $Receipt.windows_baseline=Test-NativeSubject $BaselineRoot $Plan.trusted_fixture_sha 'baseline' $false
        Assert-Condition ($Receipt.candidate.fixture_fingerprint.sha256 -ceq $Receipt.windows_baseline.fixture_fingerprint.sha256) 'Windows control used a different ordinary fixture.'
        Assert-ExportEqual $Receipt.candidate.export $Receipt.windows_baseline.export 'Windows baseline control'
        $Receipt.checks.windows_baseline_export_control=$true
    }
    $Closures=[Collections.Generic.List[object]]::new()
    foreach($Closure in $script:SourceClosureCache.Values){
        $Closures.Add([ordered]@{source_only=$true;revision=$Closure.manifest.revision;
            source_file_count=$Closure.manifest.files.Count;sha256=$Closure.manifest.sha256})
    }
    $Receipt.source_closures=@($Closures.ToArray() | Sort-Object revision -CaseSensitive)
    $Receipt.checks.git_verified_source_only_closures=$true
    $Receipt.passed=$true
    $Receipt.validated_utc=[DateTime]::UtcNow.ToString('o')
    Write-ReviewJson (Join-Path $PublicRoot 'receipt.json') $Receipt
} catch {
    Save-ReviewInvocationFailure $_ $script:CurrentGate
    $Receipt.passed=$false
    $Receipt.failed_gate=$script:CurrentGate
    $Receipt.error='A required native gate failed; no production-readiness claim is made.'
    Write-ReviewJson (Join-Path $PublicRoot 'receipt.json') $Receipt
    [IO.File]::WriteAllText((Join-Path $script:LogRoot 'failure.txt'),($_ | Out-String),[Text.UTF8Encoding]::new($false))
    throw "Required native validation failed at $script:CurrentGate."
}

} catch {
  Save-ReviewInvocationFailure $_ 'owner-invocation'
  throw 'Owner review harness invocation failed; bounded public metadata only.'
}
