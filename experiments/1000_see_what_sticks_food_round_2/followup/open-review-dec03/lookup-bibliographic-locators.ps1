# Query the pinned baseline catalog by recorded bibliographic terms for the six notes without typed accessions.
$untyped=[Collections.Generic.List[object]]::new()
foreach($note in $provenancePlan | Where-Object {-not $_.requested_identifiers}){
    $path=$note.local_reference
    $sourceKind=if($path -match '/Cultural-and-Experiential/'){'cultural'}else{'source_text'}
    $stream=[IO.StreamReader]::new((Join-Path $ReviewRoot $path),[Text.UTF8Encoding]::new($false,$true))
    $title=''
    try{for($lineNum=0;$lineNum -lt 24 -and -not $stream.EndOfStream;$lineNum++){
        $head=$stream.ReadLine()
        if($head -match '^(?:Title|Source title|Thread title)\s*:\s*(.+)$'){$title=$Matches[1];break}
    }}finally{$stream.Dispose()}
    $origin='source title'
    if(-not $title){$title=([IO.Path]::GetFileNameWithoutExtension($path)) -replace '^\d{4}-','' -replace '-',' ';$origin='bibliographic filename terms'}
    $terms=@([regex]::Matches($title,'[\p{L}\p{N}]+')|ForEach-Object {$_.Value}|Select-Object -First 12) -join ' '
    $questions=@([pscustomobject]@{terms=$terms;basis=$origin})
    if($note.primary_identifier -match '^US\d+[A-Z]\d$'){$questions+=@([pscustomobject]@{terms=$note.primary_identifier;basis='patent number'})}
    foreach($ask in $questions){
        $ranked=[Collections.Generic.List[string]]::new();$offset=0
        do{
            $response=CallMcp 'oracle_search_catalog' @{source_kind=$sourceKind;terms=$ask.terms;limit=100;offset=$offset}
            if($response.revision -ne $catalogRevision){throw 'Catalog changed during source provenance checks'}
            foreach($r in $response.matches){$ranked.Add([string]$r.path)}
            $offset=$response.next_offset
        }while($null -ne $offset)
        if($ranked.Count -ne $response.total){throw 'Incomplete source provenance search'}
        $untyped.Add([pscustomobject]@{local_reference=$path;primary_identifier=$note.primary_identifier;source_kind=$sourceKind;route=$ask.basis;terms=$ask.terms;catalog_revision=$catalogRevision;ranked_total=$ranked.Count;paths=($ranked -join '|')})
    }
}
ExportReceipt $untyped (Join-Path $receipts "oracle-$Phase-bibliographic-locators.tsv")
