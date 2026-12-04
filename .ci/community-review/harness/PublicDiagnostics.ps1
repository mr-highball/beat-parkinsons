# Copyright (c) 2026 beat-parkinsons contributors. All rights reserved.
# Owner-controlled metadata only. Never read or publish private diagnostic bodies.
function Get-ReviewDiagnosticLeaves {
    return @('pr11-Native','pr11-Browser','pr12-linux-x86_64','pr12-windows-i386','pr12-parity','pr13-pr14-Source')
}
function Assert-ReviewNoReparsePath([string]$Path) {
    $Current=[IO.Path]::GetFullPath($Path)
    for($Depth=0;$Depth -lt 64;$Depth++){
        try {
            $Attributes=[IO.File]::GetAttributes($Current)
            if(($Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0){throw [InvalidOperationException]::new('Owner diagnostic paths must not contain links.')}
        } catch [IO.FileNotFoundException] { } catch [IO.DirectoryNotFoundException] { }
        $Parent=[IO.Directory]::GetParent($Current)
        if($null -eq $Parent){return}
        $Current=$Parent.FullName
    }
    throw [InvalidOperationException]::new('Owner diagnostic path depth is invalid.')
}
function Assert-ReviewDiagnosticsRoot([string]$OwnerRoot) {
    if($env:GITHUB_ACTIONS -cne 'true' -or $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or
       $env:GITHUB_REPOSITORY -cne 'mr-highball/beat-parkinsons' -or $env:GITHUB_EVENT_NAME -cne 'push' -or
       $env:GITHUB_REF -cne 'refs/heads/community-review/pr12-validation-20261204'){
        throw [InvalidOperationException]::new('Owner public diagnostics require the exact hosted validation context.')
    }
    if([string]::IsNullOrWhiteSpace($OwnerRoot) -or [string]::IsNullOrWhiteSpace($env:RUNNER_TEMP) -or
       -not [IO.Path]::IsPathFullyQualified($OwnerRoot) -or -not [IO.Path]::IsPathFullyQualified($env:RUNNER_TEMP) -or
       $OwnerRoot -match '[\x00\r\n]' -or $env:RUNNER_TEMP -match '[\x00\r\n]'){
        throw [InvalidOperationException]::new('Owner diagnostic root is invalid.')
    }
    $Root=[IO.Path]::GetFullPath($OwnerRoot).TrimEnd([IO.Path]::DirectorySeparatorChar)
    $Temp=[IO.Path]::GetFullPath($env:RUNNER_TEMP).TrimEnd([IO.Path]::DirectorySeparatorChar)
    if($IsWindows -and ($Root -match '^[cC]:' -or $Temp -match '^[cC]:')){throw [InvalidOperationException]::new('Windows diagnostic work must stay off the system drive.')}
    $Comparison=if($IsWindows){[StringComparison]::OrdinalIgnoreCase}else{[StringComparison]::Ordinal}
    $Matched=$false
    foreach($Leaf in (Get-ReviewDiagnosticLeaves)){
        $Expected=[IO.Path]::GetFullPath((Join-Path (Join-Path $Temp 'community-review') $Leaf))
        if($Root.Equals($Expected,$Comparison)){$Matched=$true;break}
    }
    if(-not $Matched){throw [InvalidOperationException]::new('Owner diagnostic root is not an approved unit and phase.')}
    Assert-ReviewNoReparsePath $Root
    if([IO.File]::Exists($Root)){throw [InvalidOperationException]::new('Owner diagnostic root must be a directory.')}
    return $Root
}
function ConvertTo-ReviewDiagnosticEnum($Value,[string]$Kind) {
    $Allowed=switch($Kind){
        'status' {@('passed','failed','in_progress','review_required','missing','invalid')}
        'type' {@('Exception','RuntimeException','InvalidOperationException','IOException','HttpRequestException','HttpResponseException','WebException','TimeoutException','UnauthorizedAccessException','ArgumentException','ArgumentNullException','DirectoryNotFoundException','FileNotFoundException','FormatException','NotSupportedException','OperationCanceledException','TaskCanceledException','CommandNotFoundException','ParameterBindingException','ParseException','PSArgumentException','Win32Exception','InvalidDataException','OtherException')}
        'stage' {@('context','windows-fpc-download','windows-fpc-install','ubuntu-apt-update','ubuntu-fpc-packages','ubuntu-poppler-packages','fpc-version','fpc-cpu','fpc-os','fpc-target-gate','pas2js-package-download','fpc-source-download','pas2js-package-extract','fpc-source-extract','pas2js-build','pas2js-version','node-version','browser-tools','toolchain-publish','owner-toolchain','owner-invocation','owner-pr11-validation','owner-pr12-validation','owner-pr12-parity','reviewed-inputs','toolchain','sqlite-abi','trusted-portability','windows-explicit-catalog-programs','native-candidate','windows-baseline-control','validation','source_preflight','source_only_scope','compile_input_integrity','full_corpus_integrity','compiler_metadata','positive_headers_compile','positive_headers','catalog_compile','complete_catalog_refresh','catalog_reopen','exact_identifiers','registry_fulltext_fallback','own_summary_read_source','fresh_baseline_dedup','actual_mcp_compile','same_root_closed_db_copy','actual_mcp_protocol','post_run_corpus_integrity','wrapper_arguments','wrapper_routing','python_launch','python_runner','success_receipt')}
        'code' {@('owner_toolchain_failed','owner_invocation_failed','owner_diagnostic_write_failed','primary_evidence_missing','primary_evidence_invalid','primary_evidence_failed','diagnostic_evidence_invalid','validation_passed','validation_failed','assertion_failed','command_failed','subprocess_timeout','filesystem_or_process_error','response_or_metadata_shape_error','unexpected_validation_error','child_failed','wrapper_failed')}
        default {@()}
    }
    if($Value -is [string] -and $Allowed -ccontains $Value){return $Value}
    return 'unrecognized'
}
function ConvertTo-ReviewDiagnosticNumber($Value,[long]$Minimum,[long]$Maximum) {
    if($Value -isnot [byte] -and $Value -isnot [sbyte] -and $Value -isnot [int16] -and $Value -isnot [uint16] -and
       $Value -isnot [int32] -and $Value -isnot [uint32] -and $Value -isnot [int64] -and $Value -isnot [uint64] -and
       $Value -isnot [double] -and $Value -isnot [decimal]){return $null}
    try{$Number=[decimal]$Value}catch{return $null}
    if($Number -lt $Minimum -or $Number -gt $Maximum -or [decimal]::Truncate($Number) -ne $Number){return $null}
    return [long]$Number
}
function ConvertTo-ReviewDiagnosticVersion($Value) {
    if($Value -is [string] -and $Value.Length -le 48 -and $Value -match '^\d{1,3}\.\d{1,3}\.\d{1,6}(\.\d{1,6})?(-[A-Za-z0-9.-]{1,20})?$'){return $Value}
    return 'unrecognized'
}
function Write-ReviewDiagnosticAnnotation([ValidateSet('notice','error')][string]$Level,[Collections.IDictionary]$Metadata) {
    $Text=$Metadata | ConvertTo-Json -Depth 4 -Compress
    if($Text.Length -gt 4096){$Text='{"status":"failed","code":"diagnostic_evidence_invalid"}';$Level='error'}
    $Escaped=$Text.Replace('%','%25').Replace("`r",'%0D').Replace("`n",'%0A')
    Write-Host ('::'+$Level+' title=Owner validation metadata::'+$Escaped)
}
function Write-ReviewPublicFailure {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$OwnerRoot,[Parameter(Mandatory)][string]$RelativePath,
          [Parameter(Mandatory)][string]$FailureStage,[Parameter(Mandatory)][Management.Automation.ErrorRecord]$ErrorRecord,
          [Nullable[int]]$NativeExit=$null)
    $Root=Assert-ReviewDiagnosticsRoot $OwnerRoot
    if($RelativePath -cnotin @('public/toolchain-failure.json','harness/public/invocation-failure.json')){throw [InvalidOperationException]::new('Public failure destination is not approved.')}
    $Stage=if($FailureStage -match '^[a-z][a-z0-9_-]{0,63}$'){ConvertTo-ReviewDiagnosticEnum $FailureStage 'stage'}else{'unrecognized'}
    $Exception=$ErrorRecord.Exception
    $Type=ConvertTo-ReviewDiagnosticEnum $Exception.GetType().Name 'type'
    if($Type -ceq 'unrecognized'){$Type='OtherException'}
    $Message=[string]$Exception.Message
    if($Message.Length -gt 4096){$Message=$Message.Substring(0,4096)}
    $MessageHash=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData([Text.Encoding]::UTF8.GetBytes($Message))).ToLowerInvariant()
    $HttpStatus=$null
    $Inspect=$Exception
    for($Index=0;$Index -lt 8 -and $null -ne $Inspect;$Index++){
        if($Inspect -is [Net.Http.HttpRequestException] -and $null -ne $Inspect.StatusCode){$HttpStatus=ConvertTo-ReviewDiagnosticNumber ([int]$Inspect.StatusCode) 100 599}
        elseif($Inspect -is [Net.WebException] -and $Inspect.Response -is [Net.HttpWebResponse]){$HttpStatus=ConvertTo-ReviewDiagnosticNumber ([int]$Inspect.Response.StatusCode) 100 599}
        elseif($Inspect.GetType().FullName -ceq 'Microsoft.PowerShell.Commands.HttpResponseException' -and $Inspect.Response -is [Net.Http.HttpResponseMessage]){$HttpStatus=ConvertTo-ReviewDiagnosticNumber ([int]$Inspect.Response.StatusCode) 100 599}
        if($null -ne $HttpStatus){break};$Inspect=$Inspect.InnerException
    }
    $Line=$null
    if($null -ne $ErrorRecord.InvocationInfo){$Line=ConvertTo-ReviewDiagnosticNumber $ErrorRecord.InvocationInfo.ScriptLineNumber 0 1000000}
    $Code=if($RelativePath -ceq 'public/toolchain-failure.json'){'owner_toolchain_failed'}else{'owner_invocation_failed'}
    $Reason=if($Code -ceq 'owner_toolchain_failed'){'Owner toolchain preparation failed; private details were not published.'}else{'Owner validation invocation failed; private details were not published.'}
    $Metadata=[ordered]@{status='failed';failure_stage=$Stage;error_type=$Type;source_line=$Line;http_status=$HttpStatus;
        native_exit=(ConvertTo-ReviewDiagnosticNumber $NativeExit -2147483648 2147483647);message_sha256=$MessageHash;
        failure_code=$Code;reason=$Reason;powershell_version=$PSVersionTable.PSVersion.ToString()}
    $Destination=[IO.Path]::GetFullPath((Join-Path $Root $RelativePath))
    Assert-ReviewNoReparsePath $Destination
    if([IO.File]::Exists($Destination) -or [IO.Directory]::Exists($Destination)){throw [InvalidOperationException]::new('Public failure evidence must be a fresh regular file.')}
    $null=[IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Destination))
    Assert-ReviewNoReparsePath $Destination
    $Bytes=[Text.UTF8Encoding]::new($false).GetBytes(($Metadata | ConvertTo-Json -Depth 4 -Compress)+[char]10)
    if($Bytes.Length -gt 16384){throw [InvalidOperationException]::new('Public failure evidence exceeds its fixed size bound.')}
    $Stream=[IO.FileStream]::new($Destination,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
    try{$Stream.Write($Bytes,0,$Bytes.Length)}finally{$Stream.Dispose()}
    Assert-ReviewNoReparsePath $Destination
    Write-ReviewDiagnosticAnnotation 'error' $Metadata
}