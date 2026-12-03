# Independently authored maintainer validation. Never invokes subject build scripts.
[CmdletBinding()]
param(
    [string]$CandidateRoot,
    [string]$BaselineRoot,
    [string]$Compiler,
    [string]$OutputRoot,
    [string]$ExpectedCandidateSha,
    [string]$ExpectedBaselineSha,
    [string]$ValidationWorkflowSha,
    [string]$SourceManifest,
    [string]$Python = 'python'
)
$ErrorActionPreference = 'Stop'
$failureStage='wrapper_arguments'
$privateRoot=$null
function Save-PrivateBounded([string]$Name,[string]$Text){
    if(!$privateRoot){return}
    try{
        [IO.Directory]::CreateDirectory($privateRoot) | Out-Null
        if($Text.Length -gt 16384){$Text=$Text.Substring($Text.Length-16384)}
        [IO.File]::WriteAllText((Join-Path $privateRoot $Name),$Text,[Text.UTF8Encoding]::new($false))
    } catch {}
}
try {
    # Same required inputs and SHA constraints, checked inside the redacted error boundary.
    foreach($value in @($CandidateRoot,$BaselineRoot,$Compiler,$OutputRoot,$SourceManifest)){
        if([string]::IsNullOrWhiteSpace($value)){throw 'Required argument missing'}
    }
    foreach($value in @($ExpectedCandidateSha,$ExpectedBaselineSha,$ValidationWorkflowSha)){
        if($value -cnotmatch '^[0-9a-f]{40}$'){throw 'Invalid SHA argument'}
    }
    $OutputRoot=[IO.Path]::GetFullPath($OutputRoot)
    foreach($repo in @($CandidateRoot,$BaselineRoot)){
        $repoPath=[IO.Path]::GetFullPath($repo).TrimEnd('\','/')
        $r=$repoPath+[IO.Path]::DirectorySeparatorChar
        if([string]::Equals($OutputRoot.TrimEnd('\','/'),$repoPath,[StringComparison]::OrdinalIgnoreCase) -or $OutputRoot.StartsWith($r,[StringComparison]::OrdinalIgnoreCase)){
            throw 'OutputRoot must be outside both source checkouts.'
        }
    }
    $privateRoot=Join-Path $OutputRoot 'scratch'
    $failureStage='wrapper_routing'
    New-Item -ItemType Directory -Path $OutputRoot -Force | Out-Null
    $temp=Join-Path $OutputRoot 'temp'
    $cache=Join-Path $OutputRoot 'cache'
    New-Item -ItemType Directory -Path $temp,$cache -Force | Out-Null
    $env:TEMP=$temp; $env:TMP=$temp; $env:TMPDIR=$temp; $env:SQLITE_TMPDIR=$temp
    $env:PSModuleAnalysisCachePath=Join-Path $cache 'powershell-analysis-cache'
    $env:PYTHONDONTWRITEBYTECODE='1'; $env:PYTHONPYCACHEPREFIX=Join-Path $cache 'python'
    $env:GIT_NO_REPLACE_OBJECTS='1'
    $env:GIT_NO_LAZY_FETCH='1'
    $env:GIT_OPTIONAL_LOCKS='0'
    if(![string]::Equals([IO.Path]::GetFullPath([IO.Path]::GetTempPath()).TrimEnd('\','/'),$temp.TrimEnd('\','/'),[StringComparison]::OrdinalIgnoreCase)){
        throw 'Observed temporary routing differs.'
    }
    $arguments=@('-I','-S','-B',(Join-Path $PSScriptRoot 'medical_catalog_ci.py'),'--candidate-root',$CandidateRoot,'--baseline-root',$BaselineRoot,'--compiler',$Compiler,'--output-root',$OutputRoot,'--expected-candidate-sha',$ExpectedCandidateSha,'--expected-baseline-sha',$ExpectedBaselineSha,'--validation-workflow-sha',$ValidationWorkflowSha,'--source-manifest',$SourceManifest,'--fixture-root',$PSScriptRoot)
    $failureStage='python_launch'
    $start=[Diagnostics.ProcessStartInfo]::new()
    $start.FileName=$Python
    $start.WorkingDirectory=$OutputRoot
    $start.UseShellExecute=$false
    $start.CreateNoWindow=$true
    $start.RedirectStandardOutput=$true
    $start.RedirectStandardError=$true
    # Explicit runtime allowlist: no credentials, Actions channels or inherited Git configuration.
    $keepEnvironment='^(PATH|PATHEXT|SYSTEMROOT|WINDIR|COMSPEC|SYSTEMDRIVE|PROGRAMFILES|PROGRAMFILES\(X86\)|PROGRAMW6432|NUMBER_OF_PROCESSORS|PROCESSOR_ARCHITECTURE|TEMP|TMP|TMPDIR|SQLITE_TMPDIR|PSMODULEANALYSISCACHEPATH|PYTHONDONTWRITEBYTECODE|PYTHONPYCACHEPREFIX|HOME|USERPROFILE|LOCALAPPDATA|APPDATA|LANG|LC_ALL|LC_CTYPE|TZ|GIT_NO_REPLACE_OBJECTS|GIT_NO_LAZY_FETCH|GIT_OPTIONAL_LOCKS)$'
    foreach($key in @($start.Environment.Keys)){
        if($key -inotmatch $keepEnvironment){[void]$start.Environment.Remove($key)}
    }
    $start.Environment['GIT_NO_REPLACE_OBJECTS']='1'
    $start.Environment['GIT_NO_LAZY_FETCH']='1'
    $start.Environment['GIT_OPTIONAL_LOCKS']='0'
    foreach($argument in $arguments){$start.ArgumentList.Add($argument)}
    $process=[Diagnostics.Process]::new()
    $process.StartInfo=$start
    if(!$process.Start()){throw 'Python process did not start'}
    # Do not precreate scratch: Python enforces its original fresh-scratch gate.
    $stdoutTask=$process.StandardOutput.ReadToEndAsync()
    $stderrTask=$process.StandardError.ReadToEndAsync()
    $process.WaitForExit()
    $stdout=$stdoutTask.GetAwaiter().GetResult()
    $stderr=$stderrTask.GetAwaiter().GetResult()
    $exitCode=$process.ExitCode
    Save-PrivateBounded 'wrapper-child.stdout.log' $stdout
    Save-PrivateBounded 'wrapper-child.stderr.log' $stderr
    if($exitCode){
        [Console]::Error.WriteLine('MEDICAL_CI_FAILED stage=python_runner code=child_failed')
        exit $exitCode
    }
    $failureStage='success_receipt'
    $lines=@($stdout -split '\r?\n' | Where-Object {$_})
    $success=$lines[-1] | ConvertFrom-Json
    if($success.status -ne 'passed' -or $success.candidate_code_sha -ne $ExpectedCandidateSha){throw 'Unexpected success receipt'}
    # Whitelist console fields; never echo child streams, paths or exception messages.
    [ordered]@{status='passed';candidate_code_sha=$ExpectedCandidateSha;public_receipts='public/';catalog_documents=[long]$success.catalog_documents;exact_lookup_rows=[int]$success.exact_lookup_rows;historical_claims=$false} | ConvertTo-Json -Compress
} catch {
    Save-PrivateBounded 'wrapper-exception.log' $_.ToString()
    [Console]::Error.WriteLine("MEDICAL_CI_FAILED stage=$failureStage code=wrapper_failed")
    exit 1
}