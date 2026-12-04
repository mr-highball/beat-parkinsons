# Copyright (c) 2026 beat-parkinsons contributors. All rights reserved.
# CI ONLY. This file must never be invoked to install tools on an owner's desktop.
[CmdletBinding()]
param([switch]$IncludePas2js,[switch]$IncludeBrowserProof)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
. (Join-Path $PSScriptRoot 'PublicDiagnostics.ps1')
$script:ReviewToolStage='context'
$script:ReviewToolExit=$null
try {
  $null=Assert-ReviewDiagnosticsRoot $env:COMMUNITY_REVIEW_OUTPUT
if($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted'){
  throw 'Tool setup is restricted to an ephemeral GitHub-hosted job.'
}
if(-not $env:COMMUNITY_REVIEW_OUTPUT){throw 'Resolve and review the plan before preparing tools.'}
# Scrub only this setup process. Later artifact-action steps receive their own
# runner-scoped runtime token; no credential removal is persisted to GITHUB_ENV.
foreach($Variable in @([Environment]::GetEnvironmentVariables('Process').Keys)){
  if($Variable -match '(?i)(TOKEN|SECRET|PASSWORD|CREDENTIAL|ACCESS_KEY|SESSION_KEY|PRIVATE_KEY)' -or $Variable -in @('GIT_ASKPASS','SSH_ASKPASS','SSH_AUTH_SOCK','SSH_AGENT_PID','GIT_CONFIG_PARAMETERS','AWS_PROFILE','AWS_DEFAULT_PROFILE')){
    [Environment]::SetEnvironmentVariable([string]$Variable,$null,'Process')
  }
}
$Output=[IO.Path]::GetFullPath($env:COMMUNITY_REVIEW_OUTPUT)
foreach($Variable in @('PPC_CONFIG_PATH','FPCDIR','FPCOPT','FPMAKEOPT')){
  [Environment]::SetEnvironmentVariable($Variable,'','Process')
  Add-Content -LiteralPath $env:GITHUB_ENV -Value ($Variable+'=') -Encoding utf8
}
$Tools=Join-Path $Output 'toolchain'
New-Item -ItemType Directory -Path $Tools -Force|Out-Null
function Check-Native([string]$Name){$script:ReviewToolExit=$LASTEXITCODE;if($LASTEXITCODE -ne 0){throw "$Name failed with exit $LASTEXITCODE"}}
function Get-Verified([string]$Url,[string]$Path,[string]$Sha256){
  Invoke-WebRequest -Uri $Url -OutFile $Path
  if((Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Sha256){throw 'Official tool archive SHA-256 mismatch.'}
}
if($IsWindows){
  if([IO.Path]::GetPathRoot($Tools) -like 'C:*'){throw 'Refusing a C: tool install.'}
  $FpcRoot=Join-Path $Tools 'fpc-3.2.2'
  $Installer=Join-Path $Tools 'fpc-3.2.2.i386-win32.exe'
$script:ReviewToolStage='windows-fpc-download';$script:ReviewToolExit=$null
  Get-Verified 'https://downloads.freepascal.org/fpc/dist/3.2.2/i386-win32/fpc-3.2.2.i386-win32.exe' $Installer '7ec78b1790ecac7685f440b17f9e03865bc09846b7c068a9270c4d37704b5ac8'
$script:ReviewToolStage='windows-fpc-install';$script:ReviewToolExit=$null
  $Install=Start-Process -FilePath $Installer -Wait -PassThru -WindowStyle Hidden -ArgumentList @('/SP-','/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/NOICONS',"/DIR=$FpcRoot")
  $script:ReviewToolExit=$Install.ExitCode
  if($Install.ExitCode -ne 0){throw 'Verified FPC installer failed.'}
  $Compiler=Join-Path $FpcRoot 'bin/i386-win32/fpc.exe'
}else{
  if(-not $IsLinux){throw 'Only the reviewed Linux and Windows hosted targets are supported.'}
$script:ReviewToolStage='ubuntu-apt-update';$script:ReviewToolExit=$null
  & sudo apt-get update
  Check-Native 'apt metadata update'
$script:ReviewToolStage='ubuntu-fpc-packages';$script:ReviewToolExit=$null
  & sudo apt-get install -y --no-install-recommends 'fp-compiler-3.2.2=3.2.2+dfsg-32' 'fp-units-fcl-3.2.2=3.2.2+dfsg-32' 'fp-units-db-3.2.2=3.2.2+dfsg-32'
  Check-Native 'pinned Ubuntu FPC packages'
  $Compiler=(Get-Command fpc -ErrorAction Stop).Source
  if($IncludeBrowserProof){
$script:ReviewToolStage='ubuntu-poppler-packages';$script:ReviewToolExit=$null
    & sudo apt-get install -y --no-install-recommends 'poppler-utils=24.02.0-1ubuntu9.11' 'libpoppler134=24.02.0-1ubuntu9.11'
    Check-Native 'pinned Ubuntu Poppler packages'
  }
}
$script:ReviewToolStage='fpc-version';$script:ReviewToolExit=$null
$Version=(& $Compiler -iV|Out-String).Trim();Check-Native 'FPC version probe'
$script:ReviewToolStage='fpc-cpu';$script:ReviewToolExit=$null
$Cpu=(& $Compiler -iTP|Out-String).Trim();Check-Native 'FPC CPU probe'
$script:ReviewToolStage='fpc-os';$script:ReviewToolExit=$null
$Os=(& $Compiler -iTO|Out-String).Trim();Check-Native 'FPC OS probe'
$script:ReviewToolStage='fpc-target-gate';$script:ReviewToolExit=$null
if($Version -cne '3.2.2'){throw 'Unexpected native compiler version.'}
if($IsWindows -and ($Cpu -cne 'i386' -or $Os -cne 'win32')){throw 'Expected the existing Win32 ABI baseline.'}
if($IsLinux -and ($Cpu -cne 'x86_64' -or $Os -cne 'linux')){throw 'Unexpected Linux target.'}
$Pas2js='';$Rtl='';$Packages=''
if($IncludePas2js){
  $PasRevision='fa10c59214cd226c60af465c831d66a7321f0214'
  $SourceRevision='d7f522a5611b13f37164c5eac87ade49b2f5b324'
  $PasTar=Join-Path $Tools 'pas2js.tar.gz';$SourceTar=Join-Path $Tools 'fpc-source.tar.gz'
$script:ReviewToolStage='pas2js-package-download';$script:ReviewToolExit=$null
  Get-Verified ("https://gitlab.com/freepascal.org/fpc/pas2js/-/archive/$PasRevision/pas2js-$PasRevision.tar.gz") $PasTar '5a2ad292c8606b899ba384d81b97e789171a335759b67e338d4a37903dbe18f1'
$script:ReviewToolStage='fpc-source-download';$script:ReviewToolExit=$null
  Get-Verified ("https://gitlab.com/freepascal.org/fpc/source/-/archive/$SourceRevision/source-$SourceRevision.tar.gz") $SourceTar '84c70c67fd6b7da2be53bfc2613da2710a302432505489abdc732f89485fdc18'
  $PasSource=Join-Path $Tools 'pas2js-source';$FpcSource=Join-Path $Tools 'fpc-source'
  $Bin=Join-Path $Tools 'pas2js-bin';$Units=Join-Path $Tools 'pas2js-units'
  New-Item -ItemType Directory -Path $PasSource,$FpcSource,$Bin,$Units -Force|Out-Null
$script:ReviewToolStage='pas2js-package-extract';$script:ReviewToolExit=$null
  & tar -xzf $PasTar --strip-components=1 -C $PasSource "pas2js-$PasRevision/packages" "pas2js-$PasRevision/LICENSE" "pas2js-$PasRevision/COPYING.txt"
  Check-Native 'verified pas2js source extraction'
$script:ReviewToolStage='fpc-source-extract';$script:ReviewToolExit=$null
  & tar -xzf $SourceTar --strip-components=1 -C $FpcSource "source-$SourceRevision/packages/pastojs" "source-$SourceRevision/packages/fcl-passrc" "source-$SourceRevision/packages/fcl-js" "source-$SourceRevision/packages/fcl-json" "source-$SourceRevision/utils/pas2js"
  Check-Native 'verified compiler source extraction'
  $Arguments=@('-Mobjfpc','-O2',"-Fu$FpcSource/packages/pastojs/src","-Fi$FpcSource/packages/pastojs/src","-Fu$FpcSource/packages/fcl-passrc/src","-Fi$FpcSource/packages/fcl-passrc/src","-Fu$FpcSource/packages/fcl-js/src","-Fi$FpcSource/packages/fcl-js/src","-Fu$FpcSource/packages/fcl-json/src","-Fi$FpcSource/packages/fcl-json/src","-FU$Units","-FE$Bin","$FpcSource/utils/pas2js/pas2js.pp")
$script:ReviewToolStage='pas2js-build';$script:ReviewToolExit=$null
  & $Compiler @Arguments;Check-Native 'pinned pas2js compiler build'
  $Pas2js=Join-Path $Bin ('pas2js'+$(if($IsWindows){'.exe'}else{''}))
$script:ReviewToolStage='pas2js-version';$script:ReviewToolExit=$null
  if(((& $Pas2js -iV|Out-String).Trim()) -cne '3.3.1'){throw 'Unexpected browser compiler version.'}
  Check-Native 'pas2js version probe'
  $Rtl=Join-Path $FpcSource 'utils/pas2js/dist/rtl.js'
  $Packages=Join-Path $PasSource 'packages'
}
$Node='';$Browser='';$PdfInfo='';$PdfToPpm='';$PdfToText='';$Python=(Get-Command python -ErrorAction Stop).Source
if($IncludePas2js -or $IncludeBrowserProof){
  $script:ReviewToolStage='node-version';$script:ReviewToolExit=$null
  $Node=(Get-Command node -ErrorAction Stop).Source
  $NodeVersion=(& $Node --version|Out-String).Trim();Check-Native 'Node version probe'
  if([version]$NodeVersion.TrimStart('v') -lt [version]'22.0.0'){throw 'The review harness needs the reviewed Node capability.'}
}
if($IncludeBrowserProof){
  $script:ReviewToolStage='browser-tools';$script:ReviewToolExit=$null
  $Browser=(Get-Command google-chrome -ErrorAction Stop).Source
  $PdfInfo=(Get-Command pdfinfo -ErrorAction Stop).Source
  $PdfToPpm=(Get-Command pdftoppm -ErrorAction Stop).Source
  $PdfToText=(Get-Command pdftotext -ErrorAction Stop).Source
}
$script:ReviewToolStage='toolchain-publish';$script:ReviewToolExit=$null
$Values=[ordered]@{compiler=$Compiler;pas2js=$Pas2js;pas2js_rtl=$Rtl;pas2js_unitroot=$Packages;node=$Node;browser=$Browser;pdfinfo=$PdfInfo;pdftoppm=$PdfToPpm;pdftotext=$PdfToText;python=$Python}
foreach($Key in $Values.Keys){Add-Content -LiteralPath $env:GITHUB_OUTPUT -Value ($Key+'='+$Values[$Key]) -Encoding utf8}
$Receipt=[ordered]@{
 schema='community-review-toolchain-1';fpc_version=$Version;fpc_cpu=$Cpu;fpc_os=$Os
 powershell_version=$PSVersionTable.PSVersion.ToString()
 image_os=$env:ImageOS;image_version=$env:ImageVersion
 source_windows_installer_sha256='7ec78b1790ecac7685f440b17f9e03865bc09846b7c068a9270c4d37704b5ac8'
 ubuntu_fpc_package_version='3.2.2+dfsg-32';pas2js_requested=[bool]$IncludePas2js
 browser_requested=[bool]$IncludeBrowserProof;tools=$Values
 note='Runner labels select updated images; this receipt records the actual image, not an immutable VM image claim.'
}
$Receipt|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $Output 'public/toolchain.json') -Encoding utf8

} catch {
  $Failure=$_
  try {
    Write-ReviewPublicFailure -OwnerRoot $env:COMMUNITY_REVIEW_OUTPUT -RelativePath 'public/toolchain-failure.json' -FailureStage $script:ReviewToolStage -ErrorRecord $Failure -NativeExit $script:ReviewToolExit
  } catch {
    Write-Output '::error title=Community review toolchain::Bounded owner toolchain diagnostic could not be written.'
  }
  throw 'Owner toolchain setup failed; bounded public metadata only.'
}
