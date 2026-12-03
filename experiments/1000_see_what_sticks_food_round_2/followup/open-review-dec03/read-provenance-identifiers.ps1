function GetDeclaredSourceIds([string]$value){
    $set=[Collections.Generic.SortedSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach($m in [regex]::Matches($value,'(?i)\b(?:PMID|PubMed ID)\s*:\s*(\d{5,9})(?!\d)')){[void]$set.Add('PMID:'+$m.Groups[1].Value)}
    foreach($m in [regex]::Matches($value,'(?i)\b(?:PMCID[:\s-]*)?(PMC\d{5,10})(?!\d)')){[void]$set.Add('PMCID:'+$m.Groups[1].Value.ToUpperInvariant())}
    foreach($m in [regex]::Matches($value,'(?i)\bDOI\s*:\s*(?:https?://doi\.org/)?(10\.\d{4,9}/[^\s|]+)')){[void]$set.Add('DOI:'+$m.Groups[1].Value.TrimEnd(',','.',';'))}
    foreach($m in [regex]::Matches($value,'(?i)\b(?:NCT\d{8}|ACTRN\d{14}|ISRCTN\d{8}|DRKS\d{8}|UMIN\d{9}|TCTR\d{11}|IRCT\d{8,}[A-Z0-9]*|ChiCTR[A-Z0-9-]*\d)(?![A-Z0-9])')){[void]$set.Add($m.Value)}
    foreach($m in [regex]::Matches($value,'(?i)\bReddit:([a-z0-9]+)')){[void]$set.Add('Reddit:'+$m.Groups[1].Value)}
    foreach($id in $set){$id}
}
# Add every accession named in the cross-cohort source provenance audit.
$sourceMap=@{}
foreach($row in (Import-Csv (Join-Path $packet 'source-claim-map.tsv') -Delimiter $tsv)){
    $ids=@([regex]::Matches(($row.eligible_claim_study_ids+'|'+$row.eligible_source_family_ids+'|'+$row.eligible_signed_family_ids+'|'+$row.eligible_companion_only_ids),'(?<!\d)\d{4}(?!\d)')|ForEach-Object {$_.Value}|Sort-Object -Unique)
    $sourceMap[$row.local_reference]=@($ids)
}
$provenancePlan=[Collections.Generic.List[object]]::new()
foreach($row in (Import-Csv (Join-Path $packet 'source-provenance-audit.tsv') -Delimiter $tsv)){
    $path=$row.local_reference
    if(-not $sourceMap.ContainsKey($path)){throw "Audited source lacks a claim-map row: $path"}
    $typed=[Collections.Generic.SortedSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $label=$row.primary_identifier
    $declared=@(GetDeclaredSourceIds $label)
    foreach($id in $declared){[void]$typed.Add($id)}
    $metadata=[Collections.Generic.List[string]]::new()
    $physical=Join-Path $ReviewRoot $path
    $file=[IO.StreamReader]::new($physical,[Text.UTF8Encoding]::new($false,$true))
    try{
        for($n=0;$n -lt 30 -and -not $file.EndOfStream;$n++){
            $line=$file.ReadLine()
            if($line -match '^(?:PMID|PubMed ID|PMCID|DOI|Trial(?: registration| ID| number)?|Registry(?: ID| number)?|Registration(?: ID| number)?|Identifiers?)\s*:'){
                $metadata.Add($line)
            }
        }
    }finally{$file.Dispose()}
    $fromHeader=@(GetDeclaredSourceIds ($metadata -join ' | '))
    foreach($id in $fromHeader){[void]$typed.Add($id)}
    if($row.public_locator -match 'forum\.parkinsons\.org\.uk/t/[^/]+/(\d+)'){[void]$typed.Add('Parkinsons-UK:'+$Matches[1])}
    $claims=@($sourceMap[$path])
    foreach($key in $typed){
        if($claims.Count){foreach($id in $claims){AddSourceId $key $id}}else{AddSourceId $key ''}
    }
    $provenancePlan.Add([pscustomobject]@{local_reference=$path;path_change=$row.path_change_at_cfd091bae;primary_identifier=$label;audit_identifiers=($declared -join '|');explicit_local_header_identifiers=($fromHeader -join '|');public_locator=$row.public_locator;claim_ids=($claims -join '|');requested_identifiers=($typed -join '|');native_route=if($typed.Count){'typed accession or documented namespace fallback plus source path and category'}else{'source path, bibliographic locator and category'} })
}
if($provenancePlan.Count -ne $sourceMap.Count){throw 'Source audit and claim map disagree'}
ExportReceipt $provenancePlan (Join-Path $receipts "oracle-$Phase-source-identifier-plan.tsv")
