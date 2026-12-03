param(
    [Parameter(Mandatory)][string]$ServerRoot,
    [Parameter(Mandatory)][string]$ReviewRoot,
    [Parameter(Mandatory)][string]$Oracle,
    [Parameter(Mandatory)][string]$PinnedRevision,
    [Parameter(Mandatory)][ValidateSet('baseline','draft','committed','controls','archive','refresh','subset','provenance','scoped_pairs','related','smoke')][string]$Phase,
    [string]$Proposals,
    [ValidatePattern('^[a-z0-9][a-z0-9-]+$')][string]$ReceiptDirectory,
    [switch]$CompleteFamilies,
    [switch]$StockLauncher,
    [ValidatePattern('^[a-z0-9-]+$')][string]$CheckpointName,
    [Nullable[datetimeoffset]]$SearchCutoffUtc
)
$ErrorActionPreference = 'Stop'
$packet = Join-Path $ReviewRoot 'experiments/1000_see_what_sticks_food_round_2/followup/open-review-dec03'
$round = Join-Path $ReviewRoot 'experiments/1000_see_what_sticks_food_round_2'
$baseRound = Join-Path $ServerRoot 'experiments/1000_see_what_sticks_food_round_2'
$scratch = Join-Path $ReviewRoot 'build/round2-open-review'
$receipts = $packet
if ($ReceiptDirectory) {
    $receipts = Join-Path $packet $ReceiptDirectory
    $scratch = Join-Path $scratch $ReceiptDirectory
}
$null = New-Item -ItemType Directory -Force $receipts,$scratch
$tsv = [char]9
$nl = [char]10
$encoding = [Text.UTF8Encoding]::new($false)
$receiptKey=if($CheckpointName){"$Phase-$CheckpointName"}else{$Phase}
$checkPublication=$Phase -in @('committed','controls')
function ReadGitLines([string]$root,[string[]]$commandArgs) {
    $native=[Diagnostics.ProcessStartInfo]::new()
    $native.FileName=(Get-Command git -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
    $native.UseShellExecute=$false
    $native.RedirectStandardOutput=$true
    $native.StandardOutputEncoding=[Text.UTF8Encoding]::new($false,$true)
    foreach($arg in (@('-C',$root)+$commandArgs)){$native.ArgumentList.Add($arg)}
    $gitProcess=[Diagnostics.Process]::Start($native)
    try{
        while($null -ne ($gitLine=$gitProcess.StandardOutput.ReadLine())){$gitLine}
        $gitProcess.WaitForExit()
        if($gitProcess.ExitCode -ne 0){throw "Git source read failed with exit $($gitProcess.ExitCode)"}
    }finally{$gitProcess.Dispose()}
}
function ReadGitObject([string]$root,[string]$objectName) {
    ReadGitLines $root @('show',$objectName)
}
function IndexRows([string[]]$all) {
    $byId=@{}
    foreach($line in $all | Select-Object -Skip 1) {
        $id=$line.Split($tsv)[0]
        if(-not $byId.ContainsKey($id)) { $byId[$id]=[Collections.Generic.List[string]]::new() }
        $byId[$id].Add($line)
    }
    return @{header=$all[0]; rows=$byId}
}
function Tables($file) { return IndexRows ([IO.File]::ReadAllLines($file,$encoding)) }
$start=[Diagnostics.ProcessStartInfo]::new()
if($StockLauncher) {
    $start.FileName=(Get-Command pwsh -ErrorAction Stop).Source
    $start.ArgumentList.Add('-NoProfile')
    $start.ArgumentList.Add('-File')
    $start.ArgumentList.Add((Join-Path $ServerRoot 'experiments/tools/parkinsons-oracle/serve.ps1'))
}else{
    $start.FileName=$Oracle
    $start.ArgumentList.Add('serve')
    $start.ArgumentList.Add($ServerRoot)
}
$start.RedirectStandardInput=$true
$start.RedirectStandardOutput=$true
$start.StandardInputEncoding=$encoding
$start.StandardOutputEncoding=$encoding
$start.UseShellExecute=$false
$p=[Diagnostics.Process]::Start($start)
$n=0
function ReadProtocolLine {
    if($null -eq $SearchCutoffUtc){return $p.StandardOutput.ReadLine()}
    $stopAt=$SearchCutoffUtc.AddMinutes(15).AddSeconds(-30)
    $remaining=$stopAt-[datetimeoffset]::UtcNow
    if($remaining -le [timespan]::Zero){
        if(-not $p.HasExited){$p.Kill($true)}
        throw 'Review session hard stop reached'
    }
    $readTask=$p.StandardOutput.ReadLineAsync()
    if(-not $readTask.Wait($remaining)){
        if(-not $p.HasExited){$p.Kill($true)}
        throw 'Review session hard stop reached while waiting for MCP'
    }
    return $readTask.Result
}

function MetaRpc([string]$method,[hashtable]$arguments) {
    $script:n++
    $wire=@{jsonrpc='2.0';id=$script:n;method=$method;params=$arguments} | ConvertTo-Json -Depth 8 -Compress
    $p.StandardInput.WriteLine($wire)
    $p.StandardInput.Flush()
    $line=ReadProtocolLine
    if(-not $line){throw "MCP EOF on $method"}
    $response=$line|ConvertFrom-Json -AsHashtable
    if($response.id -ne $script:n -or $response.error){throw "MCP failure on $method"}
    return $response.result
}
function CallMcp([string]$tool,[hashtable]$arguments) {
    if($null -ne $SearchCutoffUtc -and [datetimeoffset]::UtcNow -ge $SearchCutoffUtc -and $tool -in @('oracle_query','oracle_search_catalog','oracle_find_sources')) {throw 'Search cutoff reached'}
    $script:n++
    $wire=@{jsonrpc='2.0';id=$script:n;method='tools/call';params=@{name=$tool;arguments=$arguments}} | ConvertTo-Json -Depth 9 -Compress
    $p.StandardInput.WriteLine($wire)
    $p.StandardInput.Flush()
    $line=ReadProtocolLine
    if(-not $line){throw "MCP EOF on $tool; call $script:n"}
    $response=$line | ConvertFrom-Json -AsHashtable
    if($response.error -or $response.result.isError -or $response.id -ne $script:n){throw "MCP failure at $tool/$script:n $line"}
    $value=$response.result.content[0].text | ConvertFrom-Json -AsHashtable
    if($tool -in @('oracle_query','oracle_claim','oracle_evidence_rubric','oracle_check_scorecard','oracle_backlog','oracle_ingredient_effects') -and $value.revision -ne $PinnedRevision){throw "MCP revision changed for $tool/$script:n"}
    return $value
}
function ExportReceipt($rows,[string]$path) {
    # Controlled fields, with exact canonical spellings and project-relative paths.
    $fields=$rows[0].psobject.properties.Name
    $lines=[Collections.Generic.List[string]]::new()
    $lines.Add(($fields -join $tsv))
    foreach($row in $rows) {
        $values=foreach($field in $fields){([string]$row.$field) -replace '[\t\r\n]+',' '}
        $lines.Add(($values -join $tsv))
    }
    [IO.File]::WriteAllText($path,($lines -join $nl)+$nl,$encoding)
}
try {
    if($StockLauncher) {
        $init=MetaRpc 'initialize' @{protocolVersion='2025-03-26';capabilities=@{};clientInfo=@{name='round2-reviewed-worktree-check';version='1'}}
        $p.StandardInput.WriteLine('{"jsonrpc":"2.0","method":"notifications/initialized"}')
        $p.StandardInput.Flush()
        $list=MetaRpc 'tools/list' @{}
        $names=@($list.tools|ForEach-Object {$_.name})
        foreach($tool in @('oracle_status','oracle_query','oracle_claim','oracle_evidence_rubric','oracle_check_scorecard','oracle_search_catalog','oracle_find_sources','oracle_read_source')){
            if($tool -notin $names){throw "Stock launcher lacks $tool"}
        }
        $state=CallMcp 'oracle_status' @{}
        if($state.claims.revision -ne $PinnedRevision){throw 'Stock launcher resolved the wrong Git revision'}
        $receipt=[ordered]@{entry='experiments/tools/parkinsons-oracle/serve.ps1';protocol=$init.protocolVersion;server=$init.serverInfo;tools=$names;claims=$state.claims;catalog=$state.catalog;checked_utc=[datetimeoffset]::UtcNow.ToString('u')}
        [IO.File]::WriteAllText((Join-Path $receipts "oracle-$receiptKey-launcher.json"),(($receipt|ConvertTo-Json -Depth 8)+$nl),$encoding)
    }
    $rubric=CallMcp 'oracle_evidence_rubric' @{}
    if($Phase -eq 'smoke'){
        $c=CallMcp 'oracle_claim' @{round=2;id='0001';assessment_limit=8}
        if($c.claim_id -ne '0001' -or $c.ingredient -ne 'adzuki beans'){throw 'Smoke claim mismatch'}
        Write-Host "MCP smoke: revision=$($rubric.revision), R2 $($c.claim_id) $($c.display_verdict), v$($rubric.rubric_version)"
        return
    }
    if($rubric.rubric_version -ne '1'){throw 'Unexpected rubric'}
    if($Phase -in @('archive','refresh','subset','provenance','scoped_pairs')){
        . (Join-Path $PSScriptRoot 'retrieve-oracle-archive.ps1')
        return
    }
    $baseline='cfd091baea45e595f08a715b40ddd5591bdb0aac'
    $baselineVerdicts=@(ReadGitObject $ServerRoot "$($baseline):experiments/1000_see_what_sticks_food_round_2/verdicts.tsv" | ConvertFrom-Csv -Delimiter $tsv)
    if($baselineVerdicts.Count -ne 1000){throw 'Baseline verdict cohort did not resolve'}
    $targets=if($Phase -eq 'controls'){@($baselineVerdicts | Where-Object verdict -ne 'Unknown')}else{@($baselineVerdicts | Where-Object verdict -eq 'Unknown')}
    $freeze=@{}
    foreach($row in (Import-Csv (Join-Path $baseRound 'freeze.tsv') -Delimiter $tsv)){$freeze[$row.id]=$row}
    if($Phase -eq 'baseline'){ $round=$baseRound }
    if($Phase -eq 'related') {
        $siblings=[Collections.Generic.List[psobject]]::new()
        $evidence=[Collections.Generic.List[psobject]]::new()
        $targetSet=@{}
        foreach($row in $targets){$targetSet[$row.id]=$true}
        $names=@($targets|ForEach-Object {$freeze[$_.id].ingredient}|Sort-Object -Unique)
        foreach($name in $names) {
            $list=CallMcp 'oracle_query' @{ingredient=$name;scope='assessed';limit=100;include_culture=$false}
            if($list.options.Count -ne $list.total_matches){throw "Ingredient query truncated $name"}
            foreach($option in $list.options) {
                $siblings.Add([pscustomobject]@{ingredient=$name;round=$option.round;id=$option.claim_id;preparation=$option.preparation;symptom=$option.symptom;display_verdict=$option.display_verdict;assessment_count=$option.assessment_rows;first_citation=$option.first_local_reference;claim_revision=$list.revision})
                if($option.round -eq 2 -and $targetSet.ContainsKey($option.claim_id)){continue}
                $off=0
                $nRows=0
                do {
                    $claim=CallMcp 'oracle_claim' @{round=$option.round;id=$option.claim_id;assessment_limit=100;assessment_offset=$off;include_culture=$false}
                    foreach($study in $claim.assessments) {
                        $evidence.Add([pscustomobject]@{ingredient=$name;round=$option.round;id=$option.claim_id;symptom=$option.symptom;study=$study.study;role=$study.role;fit=$study.fit;local_reference=$study.local_reference})
                        $nRows++
                    }
                    $off=$claim.next_assessment_offset
                }while($null -ne $off)
                if($nRows -ne $option.assessment_rows){throw "Sibling assessment count mismatch $name"}
            }
        }
        ExportReceipt $siblings (Join-Path $packet 'oracle-all-round-ingredients.tsv')
        ExportReceipt $evidence (Join-Path $packet 'oracle-other-claim-assessments.tsv')
        Write-Host "Retrieved $($siblings.Count) assessed claim options for $($names.Count) ingredients and $($evidence.Count) assessment rows from sibling claims"
        return
    }
    $decisions=Tables (Join-Path $round 'followup/scorecards.tsv')
    $sources=Tables (Join-Path $round 'followup/scorecard-sources.tsv')
    if($Proposals) {
        if($Phase -ne 'draft'){throw 'Proposals only apply to the draft phase'}
        $proposedDecisions=Tables (Join-Path $Proposals 'proposed-scorecards.tsv')
        $proposedSources=Tables (Join-Path $Proposals 'proposed-scorecard-sources.tsv')
        $schemaRoot='experiments/1000_see_what_sticks_food_round_2/followup/'
        $decisions=IndexRows @(ReadGitObject $ServerRoot ($PinnedRevision+':'+$schemaRoot+'scorecards.tsv'))
        $sources=IndexRows @(ReadGitObject $ServerRoot ($PinnedRevision+':'+$schemaRoot+'scorecard-sources.tsv'))
        if($decisions.header -cne $proposedDecisions.header -or $sources.header -cne $proposedSources.header){throw 'Proposal header differs from repository schema'}
        $replacements=@{rows=@{}}
        $renameFile=Join-Path $Proposals 'proposed-scorecard-source-replacements.tsv'
        if(-not $CompleteFamilies -and (Test-Path -LiteralPath $renameFile -PathType Leaf)){
            $replacements=Tables $renameFile
            $expectedHeader='id'+$tsv+'previous_family'+$tsv+($sources.header.Substring(3))
            if($replacements.header -cne $expectedHeader){throw 'Family replacement header differs from expected schema'}
        }
        $applyIds=@($proposedDecisions.rows.Keys)+@($proposedSources.rows.Keys)+@($replacements.rows.Keys) | Sort-Object -Unique
        $targets=@($targets | Where-Object {$_.id -in $applyIds})
        if($targets.Count -ne $applyIds.Count){throw 'Proposal contains an ID outside baseline cohort'}
        $verifiedSources=@{}
        foreach($id in $applyIds){
            if($proposedDecisions.rows.ContainsKey($id)) {
                if($proposedDecisions.rows[$id].Count -ne 1){throw "Multiple proposed decisions for $id"}
                $decisions.rows[$id]=$proposedDecisions.rows[$id]
            }
            $byFamily=[ordered]@{}
            if(-not $CompleteFamilies){foreach($line in $sources.rows[$id]){ $cols=$line.Split($tsv); $byFamily[$cols[1]]=$line }}
            $seen=[Collections.Generic.HashSet[string]]::new()
            $newRows=[Collections.Generic.List[string]]::new()
            foreach($entry in $replacements.rows[$id]){
                $cells=$entry.Split($tsv)
                if($cells.Count -ne 18 -or -not $byFamily.Contains($cells[1])) {throw "Missing or invalid previous family $id / $($cells[1])"}
                $byFamily.Remove($cells[1])
                $newRows.Add((@($cells[0]) + @($cells[2..17])) -join $tsv)
            }
            foreach($entry in $proposedSources.rows[$id]){$newRows.Add($entry)}
            foreach($line in $newRows) {
                $cols=$line.Split($tsv)
                if($cols.Count -ne 17 -or -not $seen.Add($cols[1])){throw "Malformed/duplicate new family for $id"}
                foreach($loc in ($cols[15] -split '\|')) {
                    $rel=$loc.Split('#')[0].Trim()
                    if(-not $rel.StartsWith('research/') -or $rel.Contains('..') -or $rel.Contains('\')){throw "Invalid project source path for $id $rel"}
                    if($verifiedSources.ContainsKey($rel)){continue}
                    if(-not (Test-Path -LiteralPath (Join-Path $ReviewRoot $rel) -PathType Leaf)) {
                        git -C $ServerRoot cat-file -e ($PinnedRevision+':'+$rel)
                        if($LASTEXITCODE -ne 0){throw "Missing source for $id $rel"}
                    }
                    $verifiedSources[$rel]=$true
                }
                $byFamily[$cols[1]]=$line
            }
            if($CompleteFamilies){$sources.rows[$id]=$newRows.ToArray()}else{$sources.rows[$id]=@($byFamily.Values)}
        }
    }
    $clientView=@{}
    if($checkPublication) {
        $schema='experiments/1000_see_what_sticks_food_round_2/'
        $expectedVerdicts=@{};$expectedStatus=@{};$expectedCards=@{}
        $options=@(@('verdicts.tsv',$expectedVerdicts),@('followup/research-status.tsv',$expectedStatus),@('followup/scorecards.tsv',$expectedCards))
        foreach($opt in $options){
            $pinnedTable=@(ReadGitObject $ServerRoot ($PinnedRevision+':'+$schema+$opt[0]) | ConvertFrom-Csv -Delimiter $tsv)
            if($pinnedTable.Count -ne 1000){throw "Incomplete pinned $($opt[0])"}
            foreach($row in $pinnedTable){$opt[1][$row.id]=$row}
        }
        $decisions=IndexRows @(ReadGitObject $ServerRoot ($PinnedRevision+':'+$schema+'followup/scorecards.tsv'))
        $sources=IndexRows @(ReadGitObject $ServerRoot ($PinnedRevision+':'+$schema+'followup/scorecard-sources.tsv'))
        $backlog=CallMcp 'oracle_backlog' @{}
        $roundState=@($backlog.rounds|Where-Object {$_.round -eq 2})[0]
        if($roundState.frozen -ne 1000 -or $roundState.v1_scorecards -ne 1000){throw 'Round 2 backlog count mismatch'}
        $filters=CallMcp 'oracle_filter_options' @{}
        $knownFoods=@{}
        foreach($choice in $filters.ingredients){$knownFoods[$choice.value]=$choice.preparations}
        $knownSymptoms=@($filters.symptoms|ForEach-Object {$_.value})
        $groups=$targets|Group-Object {$freeze[$_.id].symptom}
        foreach($group in $groups){
            if($group.Name -notin $knownSymptoms){throw "Missing selected symptom $($group.Name)"}
            $effects=CallMcp 'oracle_ingredient_effects' @{symptoms=@($group.Name)}
            if($effects.ingredient_count -ne $filters.ingredients.Count){throw "Unreconciled ingredient view for $($group.Name)"}
            $reported=@{}
            foreach($effect in @('may_ease','may_worsen','mixed')){
                foreach($food in $effects[$effect]){
                    foreach($finding in $food.findings){if($finding.round -eq 2){$reported[$finding.claim_id]=$finding}}
                }
            }
            foreach($target in $group.Group){
                $f=$freeze[$target.id]
                if($f.preparation -notin $knownFoods[$f.ingredient]){throw "Missing culinary preparation for $($f.id)"}
                if($reported.ContainsKey($f.id)){
                    $found=$reported[$f.id]
                    if($found.preparation -ne $f.preparation -or $found.symptom -ne $f.symptom -or -not $found.local_reference){throw "Incomplete directional client entry $($f.id)"}
                    $clientView[$f.id]=$found.trend
                }elseif($f.ingredient -in $effects.unresolved){$clientView[$f.id]='none'}else{throw "Missing client evidence group for $($f.id)"}
            }
        }
        [IO.File]::WriteAllText((Join-Path $receipts "oracle-$receiptKey-round.json"),(($roundState|ConvertTo-Json)+$nl),$encoding)
    }
    $rows=[Collections.Generic.List[psobject]]::new()
    foreach($target in $targets) {
        $id=$target.id
        $f=$freeze[$id]
        if($Phase -eq 'baseline') {
            $q=CallMcp 'oracle_query' @{scope='assessed';ingredient=$f.ingredient;symptom=$f.symptom;limit=100;include_culture=$false}
            $c=CallMcp 'oracle_claim' @{round=2;id=$id;assessment_limit=8}
            $assessments=[Collections.Generic.List[object]]::new()
            $assessments.AddRange([object[]]$c.assessments)
            $next=$c.next_assessment_offset
            while($null -ne $next){
                $page=CallMcp 'oracle_claim' @{round=2;id=$id;assessment_limit=100;assessment_offset=[int]$next;include_culture=$false}
                $assessments.AddRange([object[]]$page.assessments)
                $next=$page.next_assessment_offset
            }
            if($c.statement -cne $f.statement -or $c.claim_id -ne $id -or $assessments.Count -ne $c.assessment_rows){throw "Claim source mismatch $id"}
            if(@($q.options | Where-Object{ $_.round -eq 2 -and $_.claim_id -eq $id }).Count -ne 1){throw "Assessed query mismatch $id"}
        }
        $r=CallMcp 'oracle_evidence_rubric' @{round=2;id=$id}
        if($r.review_status -ne 'recorded'){throw "Scorecard not recorded $id ($($r.review_status))"}
        $d=(@($decisions.header)+@($decisions.rows[$id])) -join $nl
        $s=if($sources.rows.ContainsKey($id)){(@($sources.header)+@($sources.rows[$id])) -join $nl}else{$sources.header}
        $v=CallMcp 'oracle_check_scorecard' @{round=2;id=$id;revision=$r.revision;decision_tsv=$d;sources_tsv=$s}
        if($v.review_status -ne 'valid_draft'){throw "Invalid $id $($v|ConvertTo-Json -Depth 5 -Compress)"}
        if($Phase -ne 'draft' -and $v.scorecard.expected_verdict -ne $r.published_verdict){throw "Published verdict mismatch $id"}
        if($checkPublication -and $v.scorecard.symptom_effect -ne $clientView[$id]){throw "Client trend differs from committed scorecard $id"}
        if($checkPublication){
            $claim=CallMcp 'oracle_claim' @{round=2;id=$id;assessment_limit=1;include_culture=$false}
            $canonical=$expectedVerdicts[$id];$card=$expectedCards[$id];$research=$expectedStatus[$id].research_status
            $display=if($canonical.verdict -eq 'Unknown' -and $research -eq 'researched'){'Unknown (Researched)'}else{$canonical.verdict}
            if($claim.claim_id -cne $id -or $claim.statement -cne $f.statement -or $claim.verdict -cne $canonical.verdict -or $claim.display_verdict -cne $display -or $claim.research_status -cne $research){throw "Native display, status or statement does not match committed row $id"}
            if([decimal]$claim.confidence -ne [decimal]$canonical.confidence -or $r.scorecard.tier -cne $card.tier -or $v.scorecard.tier -cne $card.tier -or $r.scorecard.symptom_effect -cne $card.symptom_effect -or [decimal]$r.scorecard.score_anchor -ne [decimal]$canonical.confidence){throw "Native published confidence, tier or trend does not match committed row $id"}
        }
        if($Phase -eq 'baseline'){
            $rows.Add([pscustomobject]@{id=$id;ingredient=$f.ingredient;preparation=$f.preparation;symptom=$f.symptom;all_round_pair_matches=$q.total_matches;display_verdict=$c.display_verdict;research_status=$c.research_status;assessment_rows=$assessments.Count;study_keys=($assessments.study -join '|');local_references=($c.local_references -join '|');cultural_pair_matches=@($c.culture_sources | Where-Object { $_.ingredient_match -and $_.symptom_match }).Count;rubric_version=$r.rubric_version;scorecard_status=$r.review_status;draft_status=$v.review_status;score=$v.scorecard.score_anchor;context_families=$v.family_counts.context;revision=$r.revision})
        } else {
            $rows.Add([pscustomobject]@{id=$id;revision=$r.revision;rubric_version=$r.rubric_version;published_status=$r.review_status;published_verdict=$r.published_verdict;draft_status=$v.review_status;expected_verdict=$v.scorecard.expected_verdict;client_symptom_effect=$clientView[$id];score_anchor=$v.scorecard.score_anchor;easing_families=$v.family_counts.eases;worsening_families=$v.family_counts.worsens;context_families=$v.family_counts.context;uncertain_families=$v.family_counts.uncertain;decision_tsv_sha256=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($encoding.GetBytes($d))).ToLowerInvariant();sources_tsv_sha256=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($encoding.GetBytes($s))).ToLowerInvariant()})
        }
        if($checkPublication){
            $receipt=$rows[$rows.Count-1]
            $receipt|Add-Member -NotePropertyName review_group -NotePropertyValue $(if($Phase -eq 'controls'){'outside eligible review cohort'}else{'baseline Unknown review cohort'})
            $receipt|Add-Member -NotePropertyName canonical_verdict -NotePropertyValue $canonical.verdict
            $receipt|Add-Member -NotePropertyName display_verdict -NotePropertyValue $claim.display_verdict
            $receipt|Add-Member -NotePropertyName research_status -NotePropertyValue $research
            $receipt|Add-Member -NotePropertyName confidence -NotePropertyValue $claim.confidence
            $receipt|Add-Member -NotePropertyName research_tier -NotePropertyValue $r.scorecard.tier
        }
        if(($rows.Count % 100) -eq 0){Write-Host "$Phase $($rows.Count)/$($targets.Count)"}
    }
    if($rows.Count -ne $targets.Count){throw 'Target count mismatch'}
    $final=Join-Path $receipts "oracle-$receiptKey.tsv"
    if($Proposals){$final=Join-Path $Proposals 'oracle-draft-checks.tsv'}
    ExportReceipt $rows $final
    Write-Host "$Phase checked $($rows.Count) targets using $script:n MCP requests"
} finally {
    $p.StandardInput.Close()
    $p.WaitForExit()
    $p.Dispose()
}
