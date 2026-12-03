# Reproduce the scientific merge and verify the installed, reviewed ledgers.
[CmdletBinding()]
param(
    [string]$BinaryDirectory,
    [string]$Compiler = 'fpc',
    [string]$Python = 'python'
)
$ErrorActionPreference = 'Stop'
$packet = $PSScriptRoot
$round = (Resolve-Path -LiteralPath (Join-Path $packet '../..')).Path
$repo = (Resolve-Path -LiteralPath (Join-Path $round '../..')).Path
$output = Join-Path $repo 'build/round2-merged-dec03'
$native = Join-Path $output 'native'
$toolsDirectory = Join-Path $repo 'experiments/1000_see_what_sticks_food/tools'
$oracleDirectory = Join-Path $repo 'experiments/tools/parkinsons-oracle'

function Invoke-Checked([string]$Program, [string[]]$Arguments) {
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program exited with code $LASTEXITCODE" }
}

Push-Location -LiteralPath $repo
try {
    $null = New-Item -ItemType Directory -Force -Path $native
    if (!$BinaryDirectory) {
        $BinaryDirectory = Join-Path $output 'replay-bin'
        $units = Join-Path $output 'replay-units'
        $null = New-Item -ItemType Directory -Force -Path $BinaryDirectory,$units
        $flags = @('-B','-Sa','-Cr','-Co','-Ci','-gl',"-Fu$toolsDirectory","-Fu$oracleDirectory","-FU$units","-FE$BinaryDirectory")
        foreach ($program in @('scorecardmerge','assessmentmerge','researchstatus','review')) {
            Invoke-Checked $Compiler ($flags + (Join-Path $toolsDirectory "foodexperiment.$program.lpr"))
        }
    }
    $BinaryDirectory = (Resolve-Path -LiteralPath $BinaryDirectory).Path
    Invoke-Checked $Python @('-B',(Join-Path $packet 'prepare-review.py'))
    Copy-Item -LiteralPath (Join-Path $packet 'oracle-integrated-draft.tsv') -Destination (Join-Path $output 'oracle-draft-checks.tsv') -Force
    Invoke-Checked (Join-Path $BinaryDirectory 'foodexperiment.scorecardmerge.exe') @(
        '--batch',$round,(Join-Path $output 'proposed-scorecards.tsv'),(Join-Path $output 'proposed-scorecard-sources.tsv'),$native
    )
    $newAssessments = Join-Path $native ('assessment-output-' + [Guid]::NewGuid().ToString('N') + '.tsv')
    Invoke-Checked (Join-Path $BinaryDirectory 'foodexperiment.assessmentmerge.exe') @(
        (Join-Path $output 'assessments-baseline-native.tsv'),$newAssessments,(Join-Path $output 'assessments-upserts-native.tsv')
    )
    Move-Item -LiteralPath $newAssessments -Destination (Join-Path $native 'assessments.tsv') -Force
    Invoke-Checked $Python @('-B',(Join-Path $packet 'reconcile-native.py'),'--check-installed')
    Invoke-Checked (Join-Path $BinaryDirectory 'foodexperiment.researchstatus.exe') @('verify-complete',$round)
    Invoke-Checked (Join-Path $BinaryDirectory 'foodexperiment.review.exe') @('verify',$round)
}
finally {
    Pop-Location
}
