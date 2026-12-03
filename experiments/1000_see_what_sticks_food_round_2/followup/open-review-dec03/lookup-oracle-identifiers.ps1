$keys=@($identifiers.Keys|Sort-Object)
$idPlan=@(foreach($key in $keys){[pscustomobject]@{identifier=$key;linked_claims=($identifiers[$key] -join '|')}})
ExportReceipt $idPlan (Join-Path $receipts "oracle-$Phase-identifier-plan.tsv")
$exact=[Collections.Generic.List[psobject]]::new()
function RecordIdentifier([string]$asked,[string]$normalized,$entries,[string]$fault) {
    $terms=''
    $kind=''
    $total=''
    $ranked=@()
    if($null -eq $entries -or $entries.Count -eq 0){
        $kind='all'
        $terms=$asked -replace '^(?:PMID:|PMCID:|DOI:)',''
        if($asked -match '^(?:Parkinsons-UK|Reddit):(.+)$'){$kind='cultural';$terms=$Matches[1]}
        $offset=0
        $retrieved=0
        do{
            $page=CallMcp 'oracle_search_catalog' @{source_kind=$kind;terms=$terms;limit=100;offset=$offset}
            if($page.revision -ne $catalogRevision){throw 'Catalog changed during alternate source lookup'}
            if($offset -eq 0){$ranked=@($page.matches|Select-Object -First 5|ForEach-Object {$_.path})}
            $retrieved+=$page.matches.Count
            $total=$page.total
            $offset=$page.next_offset
        }while($null -ne $offset)
        if($retrieved -ne $total){throw "Incomplete lexical result for $asked"}
    }
    $number=if($null -eq $entries){''}else{$entries.Count}
    $paths=if($null -eq $entries){''}else{$entries.path -join '|'}
    $exact.Add([pscustomobject]@{identifier=$asked;normalized_identifier=$normalized;linked_claims=($identifiers[$asked] -join '|');archive_matches=$number;paths=$paths;lexical_kind=$kind;lexical_query=$terms;lexical_total=$total;lexical_first_five=($ranked -join '|');error=$fault})
}
function FindExactGroup([string[]]$group) {
    try {
        $result=CallMcp 'oracle_find_sources' @{identifiers=$group}
    }catch{
        if($_.Exception.Message -notmatch 'Expected a PMID, PMCID, DOI or supported registry ID'){throw}
        if($group.Count -gt 1){
            $mid=[int][Math]::Floor($group.Count/2)
            FindExactGroup $group[0..($mid-1)]
            FindExactGroup $group[$mid..($group.Count-1)]
        }else{
            RecordIdentifier $group[0] '' $null 'Identifier namespace is unsupported by native exact lookup'
        }
        return
    }
    if($result.revision -ne $catalogRevision -or $result.results.Count -ne $group.Count){throw 'Incomplete or changed exact-ID response'}
    for($k=0;$k -lt $group.Count;$k++){
        $entry=$result.results[$k]
        RecordIdentifier $group[$k] $entry.identifier $entry.matches ''
    }
}
for($i=0;$i -lt $keys.Count;$i+=80){
    $upper=[Math]::Min($i+79,$keys.Count-1)
    FindExactGroup $keys[$i..$upper]
    ExportReceipt $exact (Join-Path $receipts "oracle-$Phase-exact-ids.tsv")
}
ExportReceipt $exact (Join-Path $receipts "oracle-$Phase-exact-ids.tsv")
