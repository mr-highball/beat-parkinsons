# Copyright (c) 2026 beat-parkinsons contributors. All rights reserved.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$OutputRoot,[Parameter(Mandatory)][string]$Unit,[Parameter(Mandatory)][string]$Phase)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'PublicDiagnostics.ps1')
try{
    $ValidPair=($Unit -ceq 'pr11' -and $Phase -cin @('Native','Browser')) -or
        ($Unit -ceq 'pr12' -and $Phase -cin @('linux-x86_64','windows-i386','parity')) -or
        ($Unit -ceq 'pr13-pr14' -and $Phase -ceq 'Source')
    if(-not $ValidPair){throw [InvalidOperationException]::new('Invalid owner unit and phase pair.')}
    $Leaf=$Unit+'-'+$Phase
    if((Get-ReviewDiagnosticLeaves) -cnotcontains $Leaf){throw [InvalidOperationException]::new('Invalid owner unit and phase.')}
    $Root=Assert-ReviewDiagnosticsRoot $OutputRoot
    if([IO.Path]::GetFileName($Root) -cne $Leaf){throw [InvalidOperationException]::new('Owner output root and phase differ.')}
    $Primary=if($Unit -ceq 'pr11'){'harness/public/result.json'}elseif($Unit -ceq 'pr12'){'harness/public/receipt.json'}else{'harness/public/medical-run.json'}
    $Paths=@('public/toolchain-failure.json','harness/public/invocation-failure.json',$Primary)
    if($Unit -ceq 'pr13-pr14'){$Paths+= 'harness/public/failure.json'}
    $Failed=$false;$PrimarySeen=$false
    foreach($Relative in $Paths){
        $Full=[IO.Path]::GetFullPath((Join-Path $Root $Relative))
        Assert-ReviewNoReparsePath $Full
        if(-not [IO.File]::Exists($Full)){
            if([IO.Directory]::Exists($Full)){throw [InvalidOperationException]::new('Evidence destination is not a regular file.')}
            continue
        }
        $PrimaryFile=$Relative -ceq $Primary
        if($PrimaryFile){$PrimarySeen=$true}
        $Bound=if($Unit -ceq 'pr12' -and $PrimaryFile){4194304}else{262144}
        try{
            $Attributes=[IO.File]::GetAttributes($Full)
            if(($Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0 -or ($Attributes -band [IO.FileAttributes]::Directory) -ne 0){throw [InvalidOperationException]::new('Evidence is not a normal public JSON file.')}
            $Length=([IO.FileInfo]$Full).Length
            if($Length -le 0 -or $Length -gt $Bound){throw [InvalidOperationException]::new('Public JSON evidence size is invalid.')}
            $ReadStream=[IO.FileStream]::new($Full,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
            try{
                if($ReadStream.Length -ne $Length){throw [InvalidOperationException]::new('Public evidence changed before bounded read.')}
                $Bytes=[byte[]]::new([int]$Length)
                $Offset=0
                while($Offset -lt $Bytes.Length){
                    $Count=$ReadStream.Read($Bytes,$Offset,$Bytes.Length-$Offset)
                    if($Count -le 0){throw [InvalidOperationException]::new('Public evidence ended before its bounded length.')}
                    $Offset+=$Count
                }
                if($ReadStream.ReadByte() -ne -1){throw [InvalidOperationException]::new('Public evidence grew beyond its bounded length.')}
            }finally{$ReadStream.Dispose()}
            Assert-ReviewNoReparsePath $Full
            $Text=[Text.UTF8Encoding]::new($false,$true).GetString($Bytes).TrimStart([char]0xFEFF)
            $JsonArgs=@{InputObject=$Text;AsHashtable=$true;Depth=16;ErrorAction='Stop'}
            if((Get-Command ConvertFrom-Json).Parameters.ContainsKey('DateKind')){$JsonArgs.DateKind='String'}
            $Data=ConvertFrom-Json @JsonArgs
            if($Data -isnot [Collections.IDictionary]){throw [InvalidOperationException]::new('Public evidence must be a JSON object.')}
            $Status='failed';$Code='validation_failed';$Stage='validation'
            if($PrimaryFile){
                if($Unit -ceq 'pr11'){
                    $PassKey=if($Phase -ceq 'Native'){'native_pass'}else{'browser_pass'}
                    if(-not $Data.Contains($PassKey) -or $Data[$PassKey] -isnot [bool]){throw [InvalidOperationException]::new('Primary PR11 evidence is missing its phase result.')}
                    if($Data[$PassKey]){$Status='passed';$Code='validation_passed'}
                }elseif($Unit -ceq 'pr12'){
                    if(-not $Data.Contains('passed') -or $Data.passed -isnot [bool]){throw [InvalidOperationException]::new('Primary native evidence is missing its result.')}
                    if($Data.passed){$Status='passed';$Code='validation_passed'}
                }else{
                    if(-not $Data.Contains('status')){throw [InvalidOperationException]::new('Primary medical evidence is missing its result.')}
                    $Status=ConvertTo-ReviewDiagnosticEnum $Data.status 'status'
                    if($Status -ceq 'passed'){$Code='validation_passed'}
                }
            }else{
                if(-not $Data.Contains('status') -or $Data.status -cne 'failed'){throw [InvalidOperationException]::new('Failure evidence status is invalid.')}
            }
            if($PrimaryFile -and ($Data.Contains('failed_gate') -or $Data.Contains('failure_code') -or $Data.Contains('error'))){$Status='failed';$Code='validation_failed'}
            foreach($Key in @('failure_stage','stage','failed_gate')){if($Data.Contains($Key)){$Stage=ConvertTo-ReviewDiagnosticEnum $Data[$Key] 'stage';break}}
            foreach($Key in @('failure_code','code')){if($Data.Contains($Key)){$Code=ConvertTo-ReviewDiagnosticEnum $Data[$Key] 'code';break}}
            $Safe=[ordered]@{unit=$Unit;phase=$Phase;status=$Status;stage=$Stage;code=$Code}
            foreach($Key in @('source_line','pinned_harness_line')){if($Data.Contains($Key)){$Safe[$Key]=ConvertTo-ReviewDiagnosticNumber $Data[$Key] 0 1000000}}
            if($Data.Contains('error_type')){$Safe.error_type=ConvertTo-ReviewDiagnosticEnum $Data.error_type 'type'}
            if($Data.Contains('http_status')){$Safe.http_status=ConvertTo-ReviewDiagnosticNumber $Data.http_status 100 599}
            if($Data.Contains('native_exit')){$Safe.native_exit=ConvertTo-ReviewDiagnosticNumber $Data.native_exit -2147483648 2147483647}
            if($Data.Contains('message_sha256')){$Safe.message_sha256=if($Data.message_sha256 -is [string] -and $Data.message_sha256 -cmatch '^[0-9a-f]{64}$'){$Data.message_sha256}else{'unrecognized'}}
            if($Data.Contains('powershell_version')){$Safe.powershell_version=ConvertTo-ReviewDiagnosticVersion $Data.powershell_version}
            if($Status -cne 'passed' -or -not $PrimaryFile){$Failed=$true;Write-ReviewDiagnosticAnnotation 'error' $Safe}else{Write-ReviewDiagnosticAnnotation 'notice' $Safe}
        }catch{
            $Failed=$true
            Write-ReviewDiagnosticAnnotation 'error' ([ordered]@{unit=$Unit;phase=$Phase;status='invalid';stage='validation';code=$(if($PrimaryFile){'primary_evidence_invalid'}else{'diagnostic_evidence_invalid'})})
        }
    }
    if(-not $PrimarySeen){$Failed=$true;Write-ReviewDiagnosticAnnotation 'error' ([ordered]@{unit=$Unit;phase=$Phase;status='missing';stage='validation';code='primary_evidence_missing'})}
    if($Failed){exit 1}
    exit 0
}catch{
    Write-Host '::error title=Owner validation metadata::{"status":"invalid","stage":"context","code":"diagnostic_evidence_invalid"}'
    exit 1
}