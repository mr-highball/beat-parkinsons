# Copyright (c) 2026 beat-parkinsons contributors. All rights reserved.
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Assert-Condition([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw $Message }
}
function Read-ReviewJson([string]$Path) {
    $JsonArgs=@{InputObject=[IO.File]::ReadAllText($Path,[Text.Encoding]::UTF8);AsHashtable=$true;Depth=100;NoEnumerate=$true}
    if((Get-Command ConvertFrom-Json).Parameters.ContainsKey('DateKind')){$JsonArgs.DateKind='String'}
    $Parsed=ConvertFrom-Json @JsonArgs
    return ,$Parsed
}
function Write-ReviewJson([string]$Path, $Value) {
    [IO.File]::WriteAllText($Path, (($Value | ConvertTo-Json -Depth 100) + [char]10),
        [Text.UTF8Encoding]::new($false))
}
function ConvertTo-CanonicalValue($Value) {
    if ($Value -is [Collections.IDictionary]) {
        $Result = [ordered]@{}
        foreach ($Key in @($Value.Keys | Sort-Object -CaseSensitive)) {
            $Result[$Key] = ConvertTo-CanonicalValue $Value[$Key]
        }
        return $Result
    }
    if (($Value -is [Collections.IEnumerable]) -and ($Value -isnot [string])) {
        $Items = [Collections.Generic.List[object]]::new()
        foreach ($Item in $Value) { $Items.Add((ConvertTo-CanonicalValue $Item)) }
        return ,($Items.ToArray())
    }
    return $Value
}
function Get-CanonicalJson($Value) {
    ConvertTo-CanonicalValue $Value | ConvertTo-Json -Depth 100 -Compress
}
function Get-TextSha256([string]$Text) {
    [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData(
        [Text.Encoding]::UTF8.GetBytes($Text))).ToLowerInvariant()
}
function Get-FileSha256([string]$Path) {
    (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}
function Assert-Within([string]$Root, [string]$Path) {
    $ResolvedRoot = [IO.Path]::GetFullPath($Root).TrimEnd([IO.Path]::DirectorySeparatorChar)
    $ResolvedPath = [IO.Path]::GetFullPath($Path)
    $Comparison = if ($IsWindows) { [StringComparison]::OrdinalIgnoreCase } else { [StringComparison]::Ordinal }
    Assert-Condition ($ResolvedPath.StartsWith($ResolvedRoot + [IO.Path]::DirectorySeparatorChar, $Comparison)) "Path must be below its owned root."
    return $ResolvedPath
}
function New-ScrubbedProcessInfo([string]$File, [string[]]$Arguments, [string]$WorkingDirectory) {
    $Info = [Diagnostics.ProcessStartInfo]::new()
    $Info.FileName = $File
    $Info.WorkingDirectory = $WorkingDirectory
    $Info.UseShellExecute = $false
    $Info.CreateNoWindow = $true
    $Info.RedirectStandardOutput = $true
    $Info.RedirectStandardError = $true
    $Info.RedirectStandardInput = $true
    $Info.StandardOutputEncoding = [Text.UTF8Encoding]::new($false)
    $Info.StandardErrorEncoding = [Text.UTF8Encoding]::new($false)
    $Info.StandardInputEncoding = [Text.UTF8Encoding]::new($false)
    foreach ($Argument in $Arguments) { $Info.ArgumentList.Add($Argument) }
    foreach ($Key in @($Info.Environment.Keys)) {
        if ($Key -match '(?i)(TOKEN|SECRET|PASSWORD|CREDENTIAL|ACCESS_KEY|SESSION_KEY|PRIVATE_KEY)' -or
            $Key -in @('GIT_ASKPASS','SSH_ASKPASS','GIT_CONFIG_PARAMETERS','AWS_PROFILE','AWS_DEFAULT_PROFILE')) {
            $null = $Info.Environment.Remove($Key)
        }
    }
    return $Info
}
function Invoke-CheckedProcess {
    param([string]$File, [string[]]$Arguments, [string]$WorkingDirectory,
          [string]$Name, [int]$TimeoutSeconds = 300, [AllowNull()][string]$InputText = $null)
    Assert-Condition ($Name -match '^[A-Za-z0-9._-]+$') 'Invalid owned log name.'
    $Process = [Diagnostics.Process]::new()
    $Started = $false
    $Process.StartInfo = New-ScrubbedProcessInfo $File $Arguments $WorkingDirectory
    try {
        Assert-Condition ($Process.Start()) "Could not start $Name."
        $Started = $true
        $OutTask = $Process.StandardOutput.ReadToEndAsync()
        $ErrTask = $Process.StandardError.ReadToEndAsync()
        if ($null -ne $InputText) { $Process.StandardInput.Write($InputText) }
        $Process.StandardInput.Close()
        if (-not $Process.WaitForExit($TimeoutSeconds * 1000)) {
            $Process.Kill($true)
            $Process.WaitForExit()
            throw "$Name exceeded its bounded runtime."
        }
        $Stdout = $OutTask.GetAwaiter().GetResult()
        $Stderr = $ErrTask.GetAwaiter().GetResult()
        [IO.File]::WriteAllText((Join-Path $script:LogRoot ($Name + '.stdout.txt')), $Stdout, [Text.UTF8Encoding]::new($false))
        [IO.File]::WriteAllText((Join-Path $script:LogRoot ($Name + '.stderr.txt')), $Stderr, [Text.UTF8Encoding]::new($false))
        Assert-Condition ($Process.ExitCode -eq 0) "$Name failed with exit code $($Process.ExitCode); inspect the private CI log."
        return $Stdout
    } finally {
        if ($Started -and -not $Process.HasExited) { $Process.Kill($true); $Process.WaitForExit() }
        $Process.Dispose()
    }
}
function Get-CheckoutSha([string]$Root, [string]$Name) {
    (Invoke-CheckedProcess 'git' @('--no-optional-locks','-c','core.fsmonitor=false','-C',$Root,'rev-parse','HEAD') $script:PrivateRoot $Name).Trim()
}
function Assert-CleanCheckout([string]$Root, [string]$Name) {
    $Result = Invoke-CheckedProcess 'git' @('--no-optional-locks','-c','core.fsmonitor=false','-C',$Root,
        'status','--porcelain','--untracked-files=all','--ignore-submodules=none') $script:PrivateRoot $Name
    Assert-Condition ([string]::IsNullOrWhiteSpace($Result)) 'A reviewed checkout has tracked modifications.'
}
function Assert-SourceHashes([string]$Root, [Collections.IDictionary]$Hashes) {
    Assert-Condition ($Hashes.Count -gt 0) 'No approved candidate source hashes were provided.'
    foreach ($Relative in $Hashes.Keys) {
        Assert-Condition (($Relative -is [string]) -and $Relative -notmatch '(^/|\\|:|\x00|(^|/)\.\.(/|$))') 'Unsafe source manifest path.'
        Assert-Condition ($Hashes[$Relative] -match '^[0-9a-f]{64}$') 'Invalid approved SHA-256.'
        $File = Assert-Within $Root (Join-Path $Root $Relative)
        Assert-Condition ((Get-FileSha256 $File) -eq $Hashes[$Relative]) "Candidate source differs from its approved hash: $Relative"
    }
    foreach ($Required in @(
        'experiments/tools/parkinsons-oracle/parkinsons-oracle.lpr',
        'experiments/tools/parkinsons-oracle/parkinsonsoracle.catalog.pas',
        'experiments/tools/parkinsons-oracle/parkinsonsoracle.catalog.linux.inc',
        'experiments/tools/parkinsons-oracle/catalog.sourcekinds.tests.lpr')) {
        Assert-Condition ($Hashes.Contains($Required)) "Missing approved native input hash: $Required"
    }
}
function Copy-ReviewedGitBlob([string]$Repo,[string]$Revision,[string]$Relative,[string]$DestinationRoot,[string]$Tag) {
    Assert-Condition ($Revision -match '^[0-9a-f]{40}$' -and $Relative -notmatch '(^/|\\|:|\x00|\r|\n|(^|/)\.\.?(/|$))') 'Unsafe reviewed Git blob path.'
    $Destination=Assert-Within $DestinationRoot (Join-Path $DestinationRoot $Relative)
    $null=[IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Destination))
    $Expected=(Invoke-CheckedProcess 'git' @('--no-optional-locks','-C',$Repo,'rev-parse',($Revision+':'+$Relative)) $script:PrivateRoot ($Tag+'-object') 120).Trim()
    Assert-Condition ($Expected -match '^[0-9a-f]{40}$') 'Reviewed object is not an immutable SHA-1 blob.'
    $Process=[Diagnostics.Process]::new()
    $Process.StartInfo=New-ScrubbedProcessInfo 'git' @('--no-optional-locks','-C',$Repo,'cat-file','blob',($Revision+':'+$Relative)) $script:PrivateRoot
    $Started=$false
    $Stream=$null
    try {
        Assert-Condition ($Process.Start()) 'Could not read reviewed Git blob.'
        $Started=$true
        $ErrTask=$Process.StandardError.ReadToEndAsync()
        $Process.StandardInput.Close()
        $Stream=[IO.FileStream]::new($Destination,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
        $Copy=$Process.StandardOutput.BaseStream.CopyToAsync($Stream)
        if(-not $Process.WaitForExit(120000)){$Process.Kill($true);$Process.WaitForExit();throw 'Reviewed Git blob read timed out.'}
        $null = $Copy.GetAwaiter().GetResult()
        $Stream.Dispose();$Stream=$null
        $ErrorText=$ErrTask.GetAwaiter().GetResult()
        [IO.File]::WriteAllText((Join-Path $script:LogRoot ($Tag+'.stderr.txt')),$ErrorText,[Text.UTF8Encoding]::new($false))
        Assert-Condition ($Process.ExitCode -eq 0) 'Reviewed Git blob read failed.'
    } finally {
        if($null -ne $Stream){$Stream.Dispose()}
        if($Started -and -not $Process.HasExited){$Process.Kill($true);$Process.WaitForExit()}
        $Process.Dispose()
    }
    $Actual=(Invoke-CheckedProcess 'git' @('--no-optional-locks','-C',$Repo,'hash-object','--no-filters',$Destination) $script:PrivateRoot ($Tag+'-verify') 120).Trim()
    Assert-Condition ($Actual -ceq $Expected) 'Materialized Git blob bytes changed.'
    return [ordered]@{path=$Relative;git_revision=$Revision;git_blob=$Expected;bytes=([IO.FileInfo]$Destination).Length;sha256=(Get-FileSha256 $Destination)}
}
function Get-VerifiedSourceClosure([string]$SubjectRoot) {
    if(-not (Get-Variable -Name SourceClosureCache -Scope Script -ErrorAction SilentlyContinue)){
        $script:SourceClosureCache=@{}
    }
    $Key=[IO.Path]::GetFullPath($SubjectRoot)
    if($script:SourceClosureCache.ContainsKey($Key)){return $script:SourceClosureCache[$Key]}
    $Revision=if($Key -ceq $CandidateRoot){$Plan.candidate_sha}elseif($Key -ceq $BaselineRoot){$Plan.trusted_fixture_sha}else{throw 'Unapproved Pascal source root.'}
    $Tag=if($Key -ceq $CandidateRoot){'candidate'}else{'baseline'}
    $StageRoot=Join-Path $script:PrivateRoot ('source-closure-'+$Tag)
    Assert-Condition (-not (Test-Path -LiteralPath $StageRoot)) 'Source staging must be fresh.'
    $null=[IO.Directory]::CreateDirectory($StageRoot)
    $Rows=[Collections.Generic.List[object]]::new()
    $Groups=@(
        @{label='oracle';repo=$SubjectRoot;sha=$Revision;prefix='experiments/tools/parkinsons-oracle'},
        @{label='tools';repo=$SubjectRoot;sha=$Revision;prefix='experiments/1000_see_what_sticks_food/tools'},
        @{label='wfc';repo=(Join-Path $CandidateRoot 'experiments/tools/vendor/wfc');sha=$Plan.approved_wfc_sha;prefix='src'}
    )
    $SearchPaths=[Collections.Generic.List[string]]::new()
    foreach($Group in $Groups){
        $Root=Join-Path $StageRoot $Group.label
        $null=[IO.Directory]::CreateDirectory($Root)
        $Raw=Invoke-CheckedProcess 'git' @('--no-optional-locks','-c','core.quotePath=false','-C',$Group.repo,'ls-tree','-r','--name-only',$Group.sha,'--',$Group.prefix) $script:PrivateRoot ('closure-list-'+$Tag+'-'+$Group.label) 120
        $Count=0
        foreach($Relative in $Raw.Split([char]10,[StringSplitOptions]::RemoveEmptyEntries)){
            $Relative=$Relative.TrimEnd([char]13)
            if($Relative -notmatch ('^'+[regex]::Escape($Group.prefix)+'/[^/]+\.(pas|inc)$')){continue}
            $Blob=Copy-ReviewedGitBlob $Group.repo $Group.sha $Relative $Root ('closure-'+$Tag+'-'+$Group.label+'-'+$Count)
            $File=Join-Path $Root $Relative
            if($Group.label -ne 'wfc' -and $Tag -ceq 'candidate' -and $Plan.source_hashes.Contains($Relative)){
                Assert-Condition ($Blob.sha256 -ceq $Plan.source_hashes[$Relative]) 'Staged approved source hash mismatch.'
            }
            $Rows.Add([ordered]@{group=$Group.label;path=$Relative;git_revision=$Group.sha;git_blob=$Blob.git_blob;sha256=$Blob.sha256})
            $Count++
        }
        Assert-Condition ($Count -gt 0) 'A required source-only unit directory is empty.'
        $SearchPaths.Add((Join-Path $Root $Group.prefix))
    }
    $Manifest=[ordered]@{source_only=$true;revision=$Revision;files=$Rows.ToArray();sha256=(Get-TextSha256 (Get-CanonicalJson $Rows.ToArray()))}
    Write-ReviewJson (Join-Path $StageRoot 'manifest.json') $Manifest
    $Closure=@{paths=$SearchPaths.ToArray();manifest=$Manifest}
    $script:SourceClosureCache[$Key]=$Closure
    return $Closure
}
function Compile-Pascal([string]$Source, [string]$SubjectRoot, [string]$Tag) {
    $BuildDirectory = Join-Path $script:PrivateRoot ('compile-' + $Tag)
    Assert-Condition (-not (Test-Path -LiteralPath $BuildDirectory)) 'Compile directory must be fresh.'
    $Units = Join-Path $BuildDirectory 'units'
    $Bin = Join-Path $BuildDirectory 'bin'
    $null = [IO.Directory]::CreateDirectory($Units)
    $null = [IO.Directory]::CreateDirectory($Bin)
    $OwnedSource=Join-Path $BuildDirectory ([IO.Path]::GetFileName($Source))
    $ApprovedProgramHash=''
    $SourceFull=[IO.Path]::GetFullPath($Source)
    $CandidatePrefix=[IO.Path]::GetFullPath($CandidateRoot).TrimEnd([IO.Path]::DirectorySeparatorChar)+[IO.Path]::DirectorySeparatorChar
    $Comparison=if($IsWindows){[StringComparison]::OrdinalIgnoreCase}else{[StringComparison]::Ordinal}
    if($SourceFull.StartsWith($CandidatePrefix,$Comparison)){
        $Relative=[IO.Path]::GetRelativePath($CandidateRoot,$SourceFull).Replace('\','/')
        Assert-Condition ($Plan.source_hashes.Contains($Relative)) 'Candidate program source has no independently approved hash.'
        $ApprovedProgramHash=$Plan.source_hashes[$Relative]
        Assert-Condition ((Get-FileSha256 $Source) -ceq $ApprovedProgramHash) 'Candidate program source changed before compilation.'
    }
    [IO.File]::Copy($Source,$OwnedSource,$false)
    Assert-Condition ((Get-FileSha256 $Source) -ceq (Get-FileSha256 $OwnedSource)) 'Program source staging changed bytes.'
    if($ApprovedProgramHash){
        Assert-Condition ((Get-FileSha256 $OwnedSource) -ceq $ApprovedProgramHash) 'Staged candidate program differs from its approved hash.'
    }
    $Arguments = [Collections.Generic.List[string]]::new()
    foreach ($Flag in @('-B','-Mdelphi','-Sa','-Cr','-Co','-Ci','-gl')) { $Arguments.Add($Flag) }
    if ($SubjectRoot) {
        $Closure=Get-VerifiedSourceClosure $SubjectRoot
        foreach($Path in $Closure.paths){$Arguments.Add('-Fu'+$Path);$Arguments.Add('-Fi'+$Path)}
    }
    $Arguments.Add('-FU' + $Units)
    $Arguments.Add('-FE' + $Bin)
    $Arguments.Add($OwnedSource)
    $null = Invoke-CheckedProcess $script:Fpc $Arguments.ToArray() $BuildDirectory ('compile-' + $Tag) 300
    $Suffix = if ($IsWindows) { '.exe' } else { '' }
    $Executable = Join-Path $Bin ([IO.Path]::GetFileNameWithoutExtension($OwnedSource) + $Suffix)
    Assert-Condition (Test-Path -LiteralPath $Executable -PathType Leaf) 'The compiler did not create the expected binary.'
    return $Executable
}

function Get-FixtureFingerprint([string]$SubjectRoot) {
    $Research = Join-Path $SubjectRoot 'research'
    $Rows = [Collections.Generic.List[object]]::new()
    foreach ($File in @(Get-ChildItem -LiteralPath $Research -File -Recurse | Sort-Object FullName -CaseSensitive)) {
        $Relative = [IO.Path]::GetRelativePath($Research, $File.FullName).Replace('\','/')
        $Rows.Add([ordered]@{path=$Relative; bytes=$File.Length; sha256=(Get-FileSha256 $File.FullName)})
    }
    return [ordered]@{sha256=(Get-TextSha256 (Get-CanonicalJson $Rows.ToArray())); file_count=$Rows.Count; files=$Rows.ToArray()}
}
function Get-ExportEvidence([string]$SearchRoot, [int]$ExpectedDocuments) {
    $Manifest = Read-ReviewJson (Join-Path $SearchRoot 'manifest.json')
    Assert-Condition ($Manifest.version -eq 1 -and $Manifest.format -eq 'oracle-fts-postings-v1') 'Unexpected search export format.'
    Assert-Condition ($Manifest.document_count -eq $ExpectedDocuments) 'Unexpected exported document count.'
    Assert-Condition ($Manifest.shards.Count -gt 64) 'Fixture did not exercise more than 64 active posting shards.'
    Assert-Condition ($Manifest.catalog.Contains('refreshed_at_utc') -and
        $Manifest.catalog.refreshed_at_utc -is [string] -and
        $Manifest.catalog.refreshed_at_utc.Length -gt 0) 'Expected exact catalog timestamp field is absent.'
    $Manifest.catalog.refreshed_at_utc = '<normalized-run-timestamp>'
    $Digests = [Collections.Generic.List[object]]::new()
    $Seen = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    foreach ($Shard in $Manifest.shards) {
        Assert-Condition ($Shard -match '^[0-9a-f]{3}$' -and $Seen.Add($Shard)) 'Invalid or duplicate exported posting shard.'
        $File = Join-Path $SearchRoot ('postings/' + $Shard + '.bin')
        $Bytes = [IO.File]::ReadAllBytes($File)
        Assert-Condition ($Bytes.Length -ge 4 -and [Text.Encoding]::ASCII.GetString($Bytes,0,4) -eq 'POC1') 'Invalid exported posting magic.'
        $Digests.Add([ordered]@{path=('postings/' + $Shard + '.bin'); bytes=$Bytes.Length; sha256=(Get-FileSha256 $File)})
    }
    $Actual = @(Get-ChildItem -LiteralPath $SearchRoot -File -Recurse)
    Assert-Condition ($Actual.Count -eq ($Digests.Count + 2)) 'Unexpected or missing export files.'
    foreach ($File in $Actual) {
        $Relative = [IO.Path]::GetRelativePath($SearchRoot,$File.FullName).Replace('\','/')
        Assert-Condition ($Relative -in @('manifest.json','documents.json') -or $Relative -match '^postings/[0-9a-f]{3}\.bin$') 'Unexpected export artifact.'
    }
    $Documents = Read-ReviewJson (Join-Path $SearchRoot 'documents.json')
    Assert-Condition ($Documents.Count -eq $ExpectedDocuments) 'Exported document list has the wrong length.'
    return [ordered]@{
        documents_sha256=(Get-FileSha256 (Join-Path $SearchRoot 'documents.json'))
        postings=$Digests.ToArray()
        normalized_manifest=$Manifest
        normalized_paths=@('catalog.refreshed_at_utc')
    }
}
function Assert-ExportEqual($Left, $Right, [string]$Label) {
    Assert-Condition ($Left.documents_sha256 -eq $Right.documents_sha256) "$Label document bytes differ."
    Assert-Condition ((Get-CanonicalJson $Left.postings) -ceq (Get-CanonicalJson $Right.postings)) "$Label posting bytes or membership differ."
    Assert-Condition ((Get-CanonicalJson $Left.normalized_manifest) -ceq (Get-CanonicalJson $Right.normalized_manifest)) "$Label nonvolatile manifest fields differ."
    Assert-Condition ((Get-CanonicalJson $Left.normalized_paths) -ceq '["catalog.refreshed_at_utc"]' -and
        (Get-CanonicalJson $Right.normalized_paths) -ceq '["catalog.refreshed_at_utc"]') 'Unexpected normalization policy.'
}
