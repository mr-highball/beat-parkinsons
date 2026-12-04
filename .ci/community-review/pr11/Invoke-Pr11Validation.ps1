# Maintainer-authored PR 11 validation. Never invokes candidate scripts/workflows.
[CmdletBinding()]
param(
  [Parameter(Mandatory)][string] $CandidateRoot,
  [Parameter(Mandatory)][string] $BaselineRoot,
  [Parameter(Mandatory)][string] $Compiler,
  [Parameter(Mandatory)][string] $Pas2js,
  [Parameter(Mandatory)][string] $Pas2jsRtl,
  [Parameter(Mandatory)][string] $Pas2jsUnitRoot,
  [Parameter(Mandatory)][string] $OutputRoot,
  [Parameter(Mandatory)][ValidatePattern('^[0-9a-f]{40}$')][string] $ExpectedCandidateSha,
  [ValidateSet('All','Native','Browser')][string] $Phase = 'All',
  [string] $Node = 'node',
  [string] $Browser,
  [string] $PdfInfo = 'pdfinfo',
  [string] $PdfToPpm = 'pdftoppm',
  [string] $PdfToText = 'pdftotext'
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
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
$TrustedBaseline = '87d6f6924c255061a8bb91014b75855a53535b95'
$ExpectedFormatter = '7658fb3288d0d83c19cb50d45dd27ebf11fe113e'
$OriginalPrHead = '7bd581cf8f11d377f91b4a327bb9bc076f82c6f3'
$FormatterPath = 'experiments/tools/parkinsons-oracle/parkinsonsoracle.recipes.pas'
$Utf8 = [Text.UTF8Encoding]::new($false)
$CandidateRoot = (Resolve-Path -LiteralPath $CandidateRoot).Path
$BaselineRoot = (Resolve-Path -LiteralPath $BaselineRoot).Path
$OutputRoot = [IO.Path]::GetFullPath($OutputRoot)
# Desktop policy: E is primary, D fallback. Hosted windows-2025 supplies D.
if ($IsWindows -and $OutputRoot -notmatch '^[ED]:[\\/]') {
  throw 'Windows validation output must be on E: or D:, never C:.'
}
$env:TEMP = Join-Path $OutputRoot 'temp'
$env:TMP = $env:TEMP
$env:TMPDIR = $env:TEMP
$env:PSModuleAnalysisCachePath = Join-Path $OutputRoot 'cache/powershell.cache'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPYCACHEPREFIX = Join-Path $OutputRoot 'cache/python'
$env:GIT_OPTIONAL_LOCKS = '0'
$env:NPM_CONFIG_CACHE = Join-Path $OutputRoot 'cache/npm'
$env:NODE_COMPILE_CACHE = Join-Path $OutputRoot 'cache/node'
$GitExe = (Get-Command git -CommandType Application -ErrorAction Stop).Source
New-Item -ItemType Directory -Path $OutputRoot,$env:TEMP,(Join-Path $OutputRoot 'cache') -Force | Out-Null
$HarnessRoot = $PSScriptRoot
$Public = Join-Path $OutputRoot 'public'
$Logs = Join-Path $OutputRoot 'private/logs'
$script:PrivateRoot=Join-Path $OutputRoot 'private'
$script:LogRoot=$Logs
$Tests = Join-Path $OutputRoot 'trusted-tests'
$Tools = Join-Path $OutputRoot 'trusted-tools'
$Bin = Join-Path $OutputRoot 'native-bin'
$Units = Join-Path $OutputRoot 'native-units'
$Web = Join-Path $OutputRoot 'web'
$VerifiedSource = Join-Path $OutputRoot 'verified-source'
New-Item -ItemType Directory -Path $Public,$Logs,$Tests,$Tools,$Bin,$Units,$Web -Force | Out-Null
$Compiler = (Get-Command $Compiler -CommandType Application -ErrorAction Stop).Source
$Pas2js = (Get-Command $Pas2js -CommandType Application -ErrorAction Stop).Source
$Node = (Get-Command $Node -CommandType Application -ErrorAction Stop).Source
$Receipt = [ordered]@{
  certification = 'OWNER CORRECTION; not original PR head'
  original_pr_head = $OriginalPrHead
  formatter_blob = $ExpectedFormatter
  baseline = $TrustedBaseline
  candidate = $ExpectedCandidateSha
  workflow_commit = [Environment]::GetEnvironmentVariable('GITHUB_SHA')
  phase = $Phase
  started_utc = [DateTime]::UtcNow.ToString('o')
  native_pass = $false
  browser_pass = $false
  complete_validation = $false
  checks = @()
}

function Invoke-Logged {
  param([string] $Executable, [string[]] $Arguments, [string] $Name, [int] $TimeoutSeconds = 600)
  $info = [Diagnostics.ProcessStartInfo]::new()
  $info.FileName = $Executable
  $info.UseShellExecute = $false
  $info.CreateNoWindow = $true
  $info.WorkingDirectory = $OutputRoot
  # Child compilers and reviewed subject binaries receive only ordinary runtime
  # identity, paths and owned temp/cache values. No Actions token/output channels.
  $KeepEnvironment='^(PATH|PATHEXT|SYSTEMROOT|WINDIR|COMSPEC|SYSTEMDRIVE|PROGRAMFILES|PROGRAMFILES\(X86\)|PROGRAMW6432|NUMBER_OF_PROCESSORS|PROCESSOR_ARCHITECTURE|TEMP|TMP|TMPDIR|SQLITE_TMPDIR|PSMODULEANALYSISCACHEPATH|PYTHONDONTWRITEBYTECODE|PYTHONPYCACHEPREFIX|NPM_CONFIG_CACHE|NODE_COMPILE_CACHE|HOME|USERPROFILE|LOCALAPPDATA|APPDATA|LANG|LC_ALL|LC_CTYPE|TZ|GIT_NO_REPLACE_OBJECTS|GIT_NO_LAZY_FETCH|GIT_OPTIONAL_LOCKS|GIT_CONFIG_COUNT|GIT_CONFIG_KEY_0|GIT_CONFIG_VALUE_0|GITHUB_ACTIONS|GITHUB_REPOSITORY|GITHUB_REF|GITHUB_EVENT_NAME|GITHUB_SHA|GITHUB_WORKSPACE|GITHUB_WORKFLOW_SHA|GITHUB_RUN_ID|GITHUB_RUN_ATTEMPT|RUNNER_TEMP|RUNNER_ENVIRONMENT|RUNNER_ARCH|IMAGEOS|IMAGEVERSION)$'
  foreach($Key in @($info.Environment.Keys)) {
    if($Key -inotmatch $KeepEnvironment){[void]$info.Environment.Remove($Key)}
  }
  $info.RedirectStandardOutput = $true
  $info.RedirectStandardError = $true
  foreach ($arg in $Arguments) { $info.ArgumentList.Add($arg) }
  $process = [Diagnostics.Process]::new()
  $process.StartInfo = $info
  try {
    if (!$process.Start()) { throw "Could not start $Name" }
    $stdout = $process.StandardOutput.ReadToEndAsync()
    $stderr = $process.StandardError.ReadToEndAsync()
    $timedOut = !$process.WaitForExit($TimeoutSeconds * 1000)
    if ($timedOut) {
      $process.Kill($true)
      $process.WaitForExit()
    }
    $text = $stdout.GetAwaiter().GetResult()
    $errorText = $stderr.GetAwaiter().GetResult()
    [IO.File]::WriteAllText((Join-Path $Logs "$Name.stdout.log"),$text,$Utf8)
    [IO.File]::WriteAllText((Join-Path $Logs "$Name.stderr.log"),$errorText,$Utf8)
    if ($timedOut) { throw "$Name exceeded $TimeoutSeconds seconds; owned process tree stopped" }
    if ($process.ExitCode -ne 0) {
      throw "$Name exited $($process.ExitCode). See $Name stdout/stderr logs."
    }
    return $text.TrimEnd()
  } finally { $process.Dispose() }
}
function Git-Read {
  param([string] $Root, [string[]] $Arguments)
  $safeRoot = $Root.Replace('\','/')
  $result = & $GitExe --no-optional-locks -c core.fsmonitor=false -c "safe.directory=$safeRoot" -C $Root @Arguments
  if ($LASTEXITCODE) { throw "Read-only Git command failed: $($Arguments -join ' ')" }
  return @($result)
}
function Blob-Hash {
  param([string] $Path)
  $item = Get-Item -LiteralPath $Path
  if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Reparse-point input is not permitted: $Path" }
  $sha = [Security.Cryptography.SHA1]::Create()
  $stream = [IO.File]::OpenRead($item.FullName)
  try {
    $header = [Text.Encoding]::UTF8.GetBytes("blob $($item.Length)" + [char]0)
    [void]$sha.TransformBlock($header,0,$header.Length,$header,0)
    $buffer = [byte[]]::new(65536)
    while (($read = $stream.Read($buffer,0,$buffer.Length)) -gt 0) {
      [void]$sha.TransformBlock($buffer,0,$read,$buffer,0)
    }
    [void]$sha.TransformFinalBlock([byte[]]::new(0),0,0)
    return [Convert]::ToHexString($sha.Hash).ToLowerInvariant()
  } finally { $stream.Dispose(); $sha.Dispose() }
}
function Assert-Dependency {
  param([string] $Name, [string] $Expected)
  $root = Join-Path $BaselineRoot "experiments/tools/vendor/$Name"
  $actual = (Git-Read $root @('rev-parse','HEAD')) -join ''
  if ($actual -ne $Expected) { throw "Wrong $Name pin: $actual" }
  $dirty = @(Git-Read $root @('status','--porcelain','--untracked-files=all'))
  if ($dirty.Count -ne 0) { throw "Pinned $Name checkout is not clean" }
}
function Build-Native {
  param([string] $Source, [string] $Label)
  $compilerArguments = @('-B','-Mdelphi','-Sa','-Cr','-Co','-Ci','-gl',
    "-Fu$VerifiedSource/experiments/tools/parkinsons-oracle",
    "-Fu$BaselineRoot/experiments/tools/vendor/wfc/src",
    "-Fu$VerifiedSource/experiments/1000_see_what_sticks_food/tools",
    "-FU$Units","-FE$Bin",$Source)
  [void](Invoke-Logged $Compiler $compilerArguments "compile-$Label")
  $extension = if ($IsWindows) { '.exe' } else { '' }
  return Join-Path $Bin ([IO.Path]::GetFileNameWithoutExtension($Source) + $extension)
}
function Build-JavaScript {
  param([string] $Source, [string] $Destination, [string] $Target, [string] $Label)
  New-Item -ItemType Directory -Path $Destination -Force | Out-Null
  $compilerArguments = @('-B','-Mdelphi',"-T$Target",'-Jc',
    "-Fu$BaselineRoot/experiments/tools/vendor/nyx/src",
    "-Fi$BaselineRoot/experiments/tools/vendor/nyx/src",
    "-Fu$BaselineRoot/experiments/tools/vendor/wfc/src",
    "-Fu$VerifiedSource/experiments/tools/parkinsons-oracle",
    "-Fu$VerifiedSource/experiments/1000_see_what_sticks_food/tools",
    "-Fu$Pas2jsUnitRoot/*/src","-FE$Destination",$Source)
  [void](Invoke-Logged $Pas2js $compilerArguments "compile-$Label")
}
function Is-CheckedInput {
  param([string] $Name)
  if ($Name.StartsWith('experiments/tools/parkinsons-oracle/')) {
    return ($Name -match '\.(pas|pp|lpr|inc|css|html)$') -or
      ($Name.StartsWith('experiments/tools/parkinsons-oracle/web/assets/glyphs/') -and $Name -match '\.(png|jpg|webp)$')
  }
  if ($Name.StartsWith('experiments/1000_see_what_sticks_food/tools/')) { return $Name -match '\.(pas|pp|inc)$' }
  if ($Name.StartsWith('experiments/1000_see_what_sticks_food_all_recipes/recipes/')) { return $Name.EndsWith('.json') }
  if ($Name.StartsWith('experiments/1000_see_what_sticks_food_all_recipes/images/')) { return $Name -match '\.(webp|jpg)$' }
  return $false
}
function Assert-NoInputLink {
  param([string] $Relative)
  $current = $CandidateRoot
  foreach ($part in $Relative.Split('/')) {
    if ($part -eq '..' -or $part -eq '') { throw "Invalid baseline input path: $Relative" }
    $current = Join-Path $current $part
    if ((Get-Item -LiteralPath $current).Attributes -band [IO.FileAttributes]::ReparsePoint) {
      throw "Candidate compiler/data input traverses a link: $Relative"
    }
  }
}

function Asset-Record {
  param([string] $Path)
  $f = Get-Item -LiteralPath $Path
  return [ordered]@{ bytes=$f.Length; sha256=(Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }
}

. (Join-Path $HarnessRoot 'NewsTestData.ps1')

try {
  foreach ($config in @('fpc.cfg','pas2js.cfg')) {
    if (Test-Path -LiteralPath (Join-Path $OutputRoot $config)) { throw "Unexpected compiler config in fresh output: $config" }
  }
  if (((Git-Read $BaselineRoot @('rev-parse','HEAD')) -join '') -ne $TrustedBaseline) {
    throw 'BaselineRoot must be a separate checkout of the approved immutable baseline.'
  }
  if (((Git-Read $CandidateRoot @('rev-parse','HEAD')) -join '') -ne $ExpectedCandidateSha) {
    throw 'CandidateRoot HEAD differs from the exact maintainer-owned validation commit.'
  }
  if ((Blob-Hash (Join-Path $CandidateRoot $FormatterPath)) -ne $ExpectedFormatter) {
    throw 'Expected reviewed owner formatter 7658. Original PR 7bd is not this candidate.'
  }
  Assert-Dependency 'wfc' '47fa3d8cb8f0f72bf53943eb5eb79758c8f22ce4'
  Assert-Dependency 'nyx' 'c4e688ecf07011c39b8caea6d943973861209d05'
  # Verify raw bytes, with no checkout filters or candidate commands.
  $scopes = @('experiments/tools/parkinsons-oracle',
    'experiments/1000_see_what_sticks_food/tools',
    'experiments/1000_see_what_sticks_food_all_recipes/recipes',
    'experiments/1000_see_what_sticks_food_all_recipes/images')
  $rows = Git-Read $BaselineRoot (@('ls-tree','-r',$TrustedBaseline,'--') + $scopes)
  $names = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
  $inputReceipt = foreach ($row in $rows) {
    if ($row -notmatch '^100(?:644|755) blob ([0-9a-f]{40})\t(.+)$') { throw "Unexpected baseline entry: $row" }
    $expected = $Matches[1]; $name = $Matches[2]
    if (!(Is-CheckedInput $name)) { continue }
    Assert-NoInputLink $name
    [void]$names.Add($name)
    if ($name -eq $FormatterPath) { $expected = $ExpectedFormatter }
    $actual = Blob-Hash (Join-Path $CandidateRoot $name)
    if ($actual -ne $expected) { throw "Unreviewed candidate input differs: $name" }
    [ordered]@{ path=$name; blob=$actual }
  }
  foreach ($scope in $scopes) {
    $root = Join-Path $CandidateRoot $scope
    foreach ($file in Get-ChildItem -LiteralPath $root -Recurse -File) {
      $relative = [IO.Path]::GetRelativePath($CandidateRoot,$file.FullName).Replace('\','/')
      if ((Is-CheckedInput $relative) -and !$names.Contains($relative)) { throw "Extra candidate source/data file: $relative" }
    }
  }
  $inputReceipt | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $Public 'verified-inputs.json') -Encoding utf8
  # Compile only these already-verified candidate source bytes, never candidate
  # prebuilt units or local compiler configuration files.
  $stagedCount = 0
  foreach ($inputFile in $inputReceipt) {
    $name = $inputFile.path
    if (!$name.StartsWith('experiments/tools/parkinsons-oracle/') -and
        !$name.StartsWith('experiments/1000_see_what_sticks_food/tools/')) { continue }
    $destination = Join-Path $VerifiedSource $name
    New-Item -ItemType Directory -Path ([IO.Path]::GetDirectoryName($destination)) -Force | Out-Null
    Copy-Item -LiteralPath (Join-Path $CandidateRoot $name) -Destination $destination
    if ((Blob-Hash $destination) -ne $inputFile.blob) { throw "Staged candidate source differs: $name" }
    $stagedCount++
  }
  $Receipt.staged_compiler_inputs = $stagedCount
  $Receipt.staged_formatter_blob = Blob-Hash (Join-Path $VerifiedSource $FormatterPath)

  $Receipt.native_compiler = Invoke-Logged $Compiler @('-iV') 'fpc-version'
  $Receipt.browser_compiler = Invoke-Logged $Pas2js @('-iV') 'pas2js-version'
  if ($Receipt.native_compiler -ne '3.2.2') { throw 'CI must use the approved FPC 3.2.2 baseline; desktop evidence used 3.3.1.' }
  if ($Receipt.browser_compiler -ne '3.3.1') { throw 'CI must use pinned pas2js 3.3.1.' }
  $Receipt.node_version = Invoke-Logged $Node @('--version') 'node-version'

  if ($Phase -in @('All','Native')) {
    $Receipt.news_test_data=New-NewsTestData
    foreach ($name in @('compat','graph','presentation','selection','rubric','ingredients','recipes','news')) {
      # Frozen test copy avoids FPC implicitly loading baseline production units.
      $source = Join-Path $BaselineRoot "experiments/tools/parkinsons-oracle/$name.tests.lpr"
      $frozen = Join-Path $Tests "$name.tests.lpr"
      $expectedTest = (Git-Read $BaselineRoot @('rev-parse',"$($TrustedBaseline):experiments/tools/parkinsons-oracle/$name.tests.lpr")) -join ''
      if ((Blob-Hash $source) -ne $expectedTest) { throw "Frozen baseline test working bytes differ: $name" }
      Copy-Item -LiteralPath $source -Destination $frozen
      $executable = Build-Native $frozen "$name-tests"
      $SuiteRoot=if($name -ceq 'news'){$script:NewsDataRoot}else{$CandidateRoot}
      $text = Invoke-Logged $executable @($SuiteRoot) "$name-tests"
      if ($name -eq 'recipes' -and $text -notmatch '46597 recipe model and WFC checks passed') {
        throw 'Full baseline recipe entrypoint did not report its expected check count.'
      }
      $Receipt.checks += [ordered]@{test=$name;pass=$true;test_blob=(Blob-Hash $frozen)}
    }
    $probe = Join-Path $HarnessRoot 'scalingprobe.lpr'
    $nativeProbe = Build-Native $probe 'owned-scaling-probe'
    $nativeText = Invoke-Logged $nativeProbe @() 'native-scaling-probe'
    $probeJs = Join-Path $OutputRoot 'probe-js'
    Build-JavaScript $probe $probeJs 'nodejs' 'owned-scaling-probe-js'
    $jsText = Invoke-Logged $Node @((Join-Path $HarnessRoot 'run-probe.mjs'),
      '--rtl',$Pas2jsRtl,'--program',(Join-Path $probeJs 'scalingprobe.js')) 'pas2js-scaling-probe'
    $a = $nativeText -split '\r?\n'; $b = $jsText -split '\r?\n'
    if ($a.Count -ne $b.Count) { throw 'Native/pas2js probe output lengths differ.' }
    for ($i=0;$i -lt $a.Count;$i++) {
      if ($a[$i] -cne $b[$i]) { throw "Native/pas2js probe mismatch at output line $i" }
    }
    if ($nativeText -notmatch '(?m)^checks=199925$' -or $nativeText -notmatch '(?m)^sample-digest=334481898$') {
      throw 'Owned probe did not reach its reviewed assertions and dense-sample digest.'
    }
    $Receipt.native_pass = $true
    $Receipt.probe_checks = 199925
    $Receipt.probe_digest = 334481898
  }

  if ($Phase -in @('All','Browser')) {
    if (!$Browser) { throw 'Browser phase requires an explicitly supplied installed browser path.' }
    $Browser = (Get-Command $Browser -CommandType Application -ErrorAction Stop).Source
    $PdfInfo = (Get-Command $PdfInfo -CommandType Application -ErrorAction Stop).Source
    $PdfToPpm = (Get-Command $PdfToPpm -CommandType Application -ErrorAction Stop).Source
    $PdfToText = (Get-Command $PdfToText -CommandType Application -ErrorAction Stop).Source
    [void](Invoke-Logged $PdfInfo @('-v') 'pdfinfo-version')
    [void](Invoke-Logged $PdfToPpm @('-v') 'pdftoppm-version')
    [void](Invoke-Logged $PdfToText @('-v') 'pdftotext-version')
    foreach ($name in @('recipes.embed','glyphs.embed')) {
      $frozen = Join-Path $Tools "$name.lpr"
      $helperSource = Join-Path $BaselineRoot "experiments/tools/parkinsons-oracle/$name.lpr"
      $expectedHelper = (Git-Read $BaselineRoot @('rev-parse',"$($TrustedBaseline):experiments/tools/parkinsons-oracle/$name.lpr")) -join ''
      if ((Blob-Hash $helperSource) -ne $expectedHelper) { throw "Frozen baseline helper working bytes differ: $name" }
      Copy-Item -LiteralPath $helperSource -Destination $frozen
      $executable = Build-Native $frozen $name
      if ($name -eq 'recipes.embed') {
        $text = Invoke-Logged $executable @($CandidateRoot,(Join-Path $Web 'recipes.json')) $name
        if ($text -notmatch 'recipes=6470 core_ingredients=129 images=6470 ') {
          throw 'Full trusted recipe/image export did not meet the reviewed coverage.'
        }
      } else {
        [void](Invoke-Logged $executable @(
          (Join-Path $VerifiedSource 'experiments/tools/parkinsons-oracle/web/assets/glyphs'),
          (Join-Path $OutputRoot 'glyphs.css')) $name)
      }
    }
    Build-JavaScript (Join-Path $VerifiedSource 'experiments/tools/parkinsons-oracle/web/oracleweb.lpr') $Web 'browser' 'production-app'
    Move-Item -LiteralPath (Join-Path $Web 'oracleweb.js') -Destination (Join-Path $Web 'app.js')
    Copy-Item -LiteralPath $Pas2jsRtl -Destination (Join-Path $Web 'rtl.js')
    foreach ($name in @('index.html','oracle.css')) {
      Copy-Item -LiteralPath (Join-Path $VerifiedSource "experiments/tools/parkinsons-oracle/web/$name") -Destination $Web
    }
    [IO.File]::AppendAllText((Join-Path $Web 'oracle.css'),[IO.File]::ReadAllText((Join-Path $OutputRoot 'glyphs.css')),$Utf8)
    # A real copy keeps hosted artifacts self-contained; no absolute desktop junction.
    $imageDestination = Join-Path $Web 'recipes/images'
    New-Item -ItemType Directory -Path $imageDestination -Force | Out-Null
    $imagePrefix = 'experiments/1000_see_what_sticks_food_all_recipes/images/'
    foreach ($inputFile in $inputReceipt) {
      if (!$inputFile.path.StartsWith($imagePrefix)) { continue }
      $relativeImage = $inputFile.path.Substring($imagePrefix.Length)
      $destination = Join-Path $imageDestination $relativeImage
      New-Item -ItemType Directory -Path ([IO.Path]::GetDirectoryName($destination)) -Force | Out-Null
      Copy-Item -LiteralPath (Join-Path $CandidateRoot $inputFile.path) -Destination $destination
    }
    $imageNotice = 'experiments/1000_see_what_sticks_food_all_recipes/images/README.md'
    $expectedNotice = (Git-Read $BaselineRoot @('rev-parse',"$($TrustedBaseline):$imageNotice")) -join ''
    if ((Blob-Hash (Join-Path $BaselineRoot $imageNotice)) -ne $expectedNotice) {
      throw 'Frozen image attribution notice working bytes differ.'
    }
    Copy-Item -LiteralPath (Join-Path $BaselineRoot $imageNotice) -Destination (Join-Path $imageDestination 'README.md')
    $assets = [ordered]@{}
    foreach ($name in @('index.html','app.js','rtl.js','oracle.css','recipes.json')) {
      $assets[$name] = Asset-Record (Join-Path $Web $name)
    }
    $manifest = [ordered]@{
      certification='OWNER CORRECTION; not original PR head'
      trustedMaster=$TrustedBaseline
      fixtureHeadSHA=$TrustedBaseline
      workflowCommit=[Environment]::GetEnvironmentVariable('GITHUB_SHA')
      candidateCommit=$ExpectedCandidateSha
      sourceHash=$ExpectedFormatter
      originalPrHead=$OriginalPrHead
      freshlyCompiled=$true
      assets=$assets
    }
    $manifestPath = Join-Path $Public 'fresh-build-manifest.json'
    $manifest | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $manifestPath -Encoding utf8
    [void](Invoke-Logged $Node @((Join-Path $HarnessRoot 'browser/production-browser.mjs'),
      '--bundle',$Web,'--output',(Join-Path $Public 'browser'),
      '--scratch',(Join-Path $OutputRoot 'browser-scratch'),
      '--browser',$Browser,'--pdfinfo',$PdfInfo,'--pdftoppm',$PdfToPpm,'--pdftotext',$PdfToText,
      '--manifest',$manifestPath) 'production-browser' 300)
    $Receipt.browser_pass = $true
    $Receipt.assets = $assets
  }
  $Receipt.complete_validation = $Receipt.native_pass -and $Receipt.browser_pass
  $Receipt.finished_utc = [DateTime]::UtcNow.ToString('o')
} catch {
  Save-ReviewInvocationFailure $_ 'owner-pr11-validation'
  $detail=$_.ToString()
  if($detail.Length -gt 16384){$detail=$detail.Substring($detail.Length-16384)}
  [IO.File]::WriteAllText((Join-Path $Logs 'validation-exception.log'),$detail,$Utf8)
  $Receipt.error = 'Required PR11 validation gate failed. Detailed diagnostics remain private on the ephemeral runner.'
  throw 'PR11 validation failed; no candidate pass is claimed.'
} finally {
  $Receipt.finished_utc = [DateTime]::UtcNow.ToString('o')
  $Receipt | ConvertTo-Json -Depth 7 | Set-Content -LiteralPath (Join-Path $Public 'result.json') -Encoding utf8
}
$Receipt | ConvertTo-Json -Depth 7

} catch {
  Save-ReviewInvocationFailure $_ 'owner-invocation'
  throw 'Owner review harness invocation failed; bounded public metadata only.'
}
