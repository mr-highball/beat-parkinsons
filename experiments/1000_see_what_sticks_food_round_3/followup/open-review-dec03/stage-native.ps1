[CmdletBinding()]
param(
    [string]$BinaryDirectory,
    [string]$Python = 'python',
    [string]$Compiler = 'fpc'
)

$ErrorActionPreference = 'Stop'
$packet = $PSScriptRoot
$round = (Resolve-Path -LiteralPath (Join-Path $packet '../..')).Path
$repo = (Resolve-Path -LiteralPath (Join-Path $round '../..')).Path
$out = Join-Path $repo 'build/round3-merged-dec03'
$native = Join-Path $out 'native'
$tools = Join-Path $repo 'experiments/1000_see_what_sticks_food/tools'
$oracle = Join-Path $repo 'experiments/tools/parkinsons-oracle'

function Invoke-Checked([string]$Program, [string[]]$Arguments) {
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program returned $LASTEXITCODE" }
}

Push-Location -LiteralPath $repo
try {
    $null = New-Item -ItemType Directory -Force -Path $native
    if (!$BinaryDirectory) {
        $BinaryDirectory = Join-Path $out 'native-tools'
        $units = Join-Path $BinaryDirectory 'units'
        $null = New-Item -ItemType Directory -Force -Path $units
        $flags = @('-B','-Sa','-Cr','-Co','-Ci','-gl',"-Fu$tools","-Fu$oracle","-FU$units","-FE$BinaryDirectory")
        foreach ($program in @('scorecardmerge','assessmentmerge','review','researchstatus')) {
            Invoke-Checked $Compiler ($flags + (Join-Path $tools "foodexperiment.$program.lpr"))
        }
    }
    Invoke-Checked $Python @('-B',(Join-Path $packet 'stage-proposals.py'))
    Invoke-Checked (Join-Path $BinaryDirectory 'foodexperiment.scorecardmerge.exe') @(
        '--batch',$round,(Join-Path $out 'proposed-scorecards.tsv'),(Join-Path $out 'proposed-scorecard-sources.tsv'),$native
    )
    $batch = Join-Path $native ('assessments-' + [Guid]::NewGuid().ToString('N') + '.tsv')
    Invoke-Checked (Join-Path $BinaryDirectory 'foodexperiment.assessmentmerge.exe') @(
        (Join-Path $out 'empty-assessments.tsv'),$batch,(Join-Path $out 'native-assessment-proposals.tsv')
    )
    Move-Item -LiteralPath $batch -Destination (Join-Path $native 'assessment-proposals-validated.tsv') -Force
}
finally {
    Pop-Location
}
