param([Parameter(Mandatory)][string]$ReviewRoot,[Parameter(Mandatory)][string]$BaseRoot)
$ErrorActionPreference='Stop'
$packet=Join-Path $ReviewRoot 'experiments/1000_see_what_sticks_food_round_2/followup/open-review-dec03'
$build=Join-Path $ReviewRoot 'build/round2-open-review/coverage'
$null=New-Item -ItemType Directory -Force $build
$lookups='experiments/oracle-coverage/lookups.tsv'
$batches='experiments/oracle-coverage/batches.tsv'
$tab=[char]9
$nl=[char]10
$utf8=[Text.UTF8Encoding]::new($false)
$base='cfd091baea45e595f08a715b40ddd5591bdb0aac'
$oldGap=@{}
$depth=git -C $BaseRoot show ($base+':experiments/1000_see_what_sticks_food_round_2/followup/research-status.tsv') | ConvertFrom-Csv -Delimiter $tab
foreach($item in $depth){$oldGap[$item.id]=$item.open_gaps}
$rows=@(Import-Csv (Join-Path $packet 'oracle-baseline.tsv') -Delimiter $tab)
$lines=[Collections.Generic.List[string]]::new()
$lines.Add((Get-Content (Join-Path $BaseRoot $lookups) -Encoding utf8 -TotalCount 1))
$partial=0
$unavailable=0
foreach($r in $rows){
    if($r.revision -ne $base -or $r.draft_status -ne 'valid_draft' -or $r.all_round_pair_matches -ne 1){throw "Baseline mismatch $($r.id)"}
    $outcome='partial'
    $gap=$oldGap[$r.id]
    if($r.id -in @('0064','0072','0078')){
        $outcome='unavailable'
        $gap='First-pass scorecard offered only a patent vehicle mention with unconfirmed culinary exposure or no linked symptom contrast. The full-text index was at revision 0, preventing a complete negative lookup.'
        $unavailable++
    }else{$partial++}
    $query="oracle_query assessed ingredient=$($r.ingredient) (all seven rounds, limit 100), then ingredient=$($r.ingredient) symptom=$($r.symptom); oracle_claim round=2 id=$($r.id) assessment_limit=8 with all remaining pages; oracle_evidence_rubric round=2 id=$($r.id). Clinical and cultural FTS initially unindexed."
    $ref=$r.local_references.Split('|')[0]
    $fields=@('2026-12-03','round2-open-review-dec03','food-round-2',$r.id,'claim_evidence',$r.ingredient,$r.symptom,$base,'0',$outcome,$query,$ref,$gap,'Trace cross-round assessments and dated documents, examine independent endpoint searches, and validate the individual decision in the Round 2 open-review-dec03 packet.')
    $lines.Add((($fields | ForEach-Object {([string]$_) -replace '[\r\n\t]+',' '}) -join $tab))
}
if($rows.Count -ne 886 -or $unavailable -ne 3 -or $partial -ne 883){throw 'Unexpected audited first-pass population'}
$delta=Join-Path $build 'new-lookups.tsv'
$groups=Join-Path $build 'new-batches.tsv'
[IO.File]::WriteAllText($delta,($lines -join $nl)+$nl,$utf8)
$header=Get-Content (Join-Path $BaseRoot $batches) -Encoding utf8 -TotalCount 1
$summary=@('2026-12-03','round2-open-review-dec03','food-round-2','claim_evidence',0,$partial,0,$unavailable,$partial,"0/$partial","$partial/$partial",'baseline','Preselected Unknown cohort. Recover the full catalog and distinguish contextual source leads, unconfirmed patent vehicles, and symptom-specific clinical comparisons.') -join $tab
[IO.File]::WriteAllText($groups,($header+$nl+$summary+$nl),$utf8)
$mergedLookup=Join-Path $build 'combined-lookups.tsv'
$mergedBatches=Join-Path $build 'combined-batches.tsv'
$exe=Join-Path $build 'bin/oraclecoverage.merge.exe'
& $exe (Join-Path $BaseRoot $lookups) (Join-Path $BaseRoot $batches) $delta $groups $mergedLookup $mergedBatches
if($LASTEXITCODE){throw 'Native coverage append validation failed'}
Write-Host "Staged $($rows.Count) audited lookup outcomes under ignored build output."

