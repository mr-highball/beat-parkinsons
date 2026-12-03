# Maintainer-owned bounded news fixture support; declarations only.
# Extracted from the reviewed native CI helpers; no candidate entrypoint is sourced.

function Assert-Condition([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw $Message }
}

function Assert-Within([string]$Root, [string]$Path) {
    $ResolvedRoot = [IO.Path]::GetFullPath($Root).TrimEnd([IO.Path]::DirectorySeparatorChar)
    $ResolvedPath = [IO.Path]::GetFullPath($Path)
    $Comparison = if ($IsWindows) { [StringComparison]::OrdinalIgnoreCase } else { [StringComparison]::Ordinal }
    Assert-Condition ($ResolvedPath.StartsWith($ResolvedRoot + [IO.Path]::DirectorySeparatorChar, $Comparison)) "Path must be below its owned root."
    return $ResolvedPath
}

function Get-FileSha256([string]$Path) {
    (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Get-TextSha256([string]$Text) {
    [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData(
        [Text.Encoding]::UTF8.GetBytes($Text))).ToLowerInvariant()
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

function Write-ReviewJson([string]$Path, $Value) {
    [IO.File]::WriteAllText($Path, (($Value | ConvertTo-Json -Depth 100) + [char]10),
        [Text.UTF8Encoding]::new($false))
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
  $KeepEnvironment='^(PATH|PATHEXT|SYSTEMROOT|WINDIR|COMSPEC|SYSTEMDRIVE|PROGRAMFILES|PROGRAMFILES\(X86\)|PROGRAMW6432|NUMBER_OF_PROCESSORS|PROCESSOR_ARCHITECTURE|TEMP|TMP|TMPDIR|SQLITE_TMPDIR|PSMODULEANALYSISCACHEPATH|PYTHONDONTWRITEBYTECODE|PYTHONPYCACHEPREFIX|NPM_CONFIG_CACHE|NODE_COMPILE_CACHE|HOME|USERPROFILE|LOCALAPPDATA|APPDATA|LANG|LC_ALL|LC_CTYPE|TZ|GIT_NO_REPLACE_OBJECTS|GIT_NO_LAZY_FETCH|GIT_OPTIONAL_LOCKS|GIT_CONFIG_COUNT|GIT_CONFIG_KEY_0|GIT_CONFIG_VALUE_0|GITHUB_ACTIONS|GITHUB_REPOSITORY|GITHUB_REF|GITHUB_EVENT_NAME|GITHUB_SHA|GITHUB_WORKSPACE|GITHUB_WORKFLOW_SHA|GITHUB_RUN_ID|GITHUB_RUN_ATTEMPT|RUNNER_TEMP|RUNNER_ENVIRONMENT|RUNNER_ARCH|IMAGEOS|IMAGEVERSION)$'
  foreach($Key in @($info.Environment.Keys)) {
    if($Key -inotmatch $KeepEnvironment){[void]$info.Environment.Remove($Key)}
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

function Copy-ReviewedGitBlob([string]$Repo,[string]$Revision,[string]$Relative,[string]$DestinationRoot,[string]$Tag) {
    Assert-Condition ($Revision -match '^[0-9a-f]{40}$' -and $Relative -notmatch '(^/|\\|:|[\x00-\x1f\x7f]|(^|/)\.\.?(/|$))') 'Unsafe reviewed Git blob path.'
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
        $Copy.GetAwaiter().GetResult()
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

function New-NewsTestData {
    $Root=Join-Path $script:PrivateRoot 'news-test-data'
    Assert-Condition (-not (Test-Path -LiteralPath $Root)) 'News test data root must be fresh.'
    $null=[IO.Directory]::CreateDirectory($Root)
    $Copied=[Collections.Generic.List[object]]::new()
    foreach($Part in @(
        @{path='news/articles';filter='*.md'},
        @{path='news/evidence';filter='*.json'},
        @{path='experiments/1000_see_what_sticks_food_all_recipes/recipes';filter='*.json'}
    )){
        $From=Join-Path $CandidateRoot $Part.path
        $To=Join-Path $Root $Part.path
        $null=[IO.Directory]::CreateDirectory($To)
        $ExpectedInputs=@{}
        foreach($Row in (Git-Read $CandidateRoot @('ls-tree','-r',$ExpectedCandidateSha,'--',$Part.path))) {
            Assert-Condition ($Row -match '^100(?:644|755) blob ([0-9a-f]{40})\t(.+)$') 'Unexpected news-test Git entry.'
            $Object=$Matches[1];$RelativeInput=$Matches[2]
            if([IO.Path]::GetDirectoryName($RelativeInput).Replace('\','/') -ceq $Part.path -and
                [IO.Path]::GetFileName($RelativeInput) -clike $Part.filter){$ExpectedInputs[$RelativeInput]=$Object}
        }
        $Files=@(Get-ChildItem -LiteralPath $From -Filter $Part.filter -File | Sort-Object Name -CaseSensitive)
        Assert-Condition ($Files.Count -eq $ExpectedInputs.Count) 'News-test input inventory differs from the exact subject.'
        Assert-Condition ($Files.Count -gt 0) 'Required news-test input collection is empty.'
        foreach($File in $Files){
            Assert-Condition (($File.Attributes -band [IO.FileAttributes]::ReparsePoint) -eq 0) 'News test inputs must be ordinary reviewed files.'
            $RelativeInput=$Part.path+'/'+$File.Name
            Assert-NoInputLink $RelativeInput
            Assert-Condition ($ExpectedInputs.ContainsKey($RelativeInput) -and (Blob-Hash $File.FullName) -ceq $ExpectedInputs[$RelativeInput]) 'News-test input bytes differ from the exact subject.'
            $Destination=Assert-Within $Root (Join-Path $To $File.Name)
            [IO.File]::Copy($File.FullName,$Destination,$false)
            $Hash=Get-FileSha256 $Destination
            Assert-Condition ($Hash -ceq (Get-FileSha256 $File.FullName)) 'News test input copy changed bytes.'
            $Copied.Add([ordered]@{path=$RelativeInput;git_blob=$ExpectedInputs[$RelativeInput];sha256=$Hash;bytes=$File.Length})
        }
    }
    $Lister=Build-Native (Join-Path $PSScriptRoot 'news.references.lpr') 'news-reference-lister'
    $Raw=Invoke-Logged $Lister @($CandidateRoot) 'news-reference-list' 120
    $Paths=$Raw | ConvertFrom-Json -NoEnumerate
    Assert-Condition ($Paths -is [array] -and $Paths.Count -gt 0 -and $Paths.Count -le 256) 'Unexpected bounded news-reference list.'
    $Seen=[Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    $Archives=[Collections.Generic.List[object]]::new()
    foreach($Relative in $Paths){
        Assert-Condition ($Relative -is [string] -and $Relative.StartsWith('research/',[StringComparison]::Ordinal) -and
            $Relative -notmatch '(^/|\\|:|[\x00-\x1f\x7f]|(^|/)\.\.?(/|$))' -and
            [IO.Path]::GetExtension($Relative).ToLowerInvariant() -in @('.txt','.md','.tsv') -and
            $Seen.Add($Relative)) 'Unsafe or duplicate news archive reference.'
        $Blob=Copy-ReviewedGitBlob $CandidateRoot $ExpectedCandidateSha $Relative $Root ('news-archive-'+$Archives.Count)
        $Archives.Add($Blob)
    }
    $Manifest=[ordered]@{source_revision=$ExpectedCandidateSha;parser_revision=$TrustedBaseline;
        article_recipe_files=$Copied.ToArray();archive_blobs=$Archives.ToArray()}
    Write-ReviewJson (Join-Path $script:PrivateRoot 'news-test-data-manifest.json') $Manifest
    $script:NewsDataRoot=$Root
    return [ordered]@{passed=$true;source_revision=$ExpectedCandidateSha;parser_revision=$TrustedBaseline;
        article_recipe_file_count=$Copied.Count;article_recipe_manifest_sha256=(Get-TextSha256 (Get-CanonicalJson $Copied.ToArray()));
        archive_blobs=$Archives.ToArray();manifest_sha256=(Get-TextSha256 (Get-CanonicalJson $Manifest))}
}
