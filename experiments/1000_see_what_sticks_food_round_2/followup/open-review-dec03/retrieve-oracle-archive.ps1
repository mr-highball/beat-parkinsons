# Catalog lookups use the archive indexed from the explicitly selected checkout.
# Invoke from the scorecard replay script to share its native MCP transport.
$status=CallMcp 'oracle_status' @{}
if($status.claims.revision -ne $PinnedRevision -or -not $status.catalog.ready){throw "Catalog or claims not ready: $($status|ConvertTo-Json -Depth 4 -Compress)"}
$catalogRevision=$status.catalog.revision
[IO.File]::WriteAllText((Join-Path $receipts "oracle-$Phase-status.json"),(($status|ConvertTo-Json -Depth 9)+$nl),$encoding)
$refs=@{}
$changed=@{}
$categoryTrials=@{}
$identifiers=@{}
function AddSourceId([string]$key,[string]$id) {
    if(-not $identifiers.ContainsKey($key)){ $identifiers[$key]=[Collections.Generic.SortedSet[string]]::new() }
    if($id){[void]$identifiers[$key].Add($id)}
}
if($Phase -eq 'provenance'){
    . (Join-Path $PSScriptRoot 'read-provenance-identifiers.ps1')
    . (Join-Path $PSScriptRoot 'lookup-oracle-identifiers.ps1')
    . (Join-Path $PSScriptRoot 'lookup-bibliographic-locators.ps1')
    Write-Host "Checked $($exact.Count) distinct identifiers for $($provenancePlan.Count) audited source notes"
    return
}

function AddLocator([string]$reference,[string]$id) {
    foreach($value in ($reference -split '\|')){
        $path=$value.Split('#')[0].Trim()
        if(-not $path.StartsWith('research/')){continue}
        if(-not $refs.ContainsKey($path)){$refs[$path]=[Collections.Generic.SortedSet[string]]::new()}
        [void]$refs[$path].Add($id)
    }
}
$targets=@(ReadGitObject $ServerRoot 'cfd091baea45e595f08a715b40ddd5591bdb0aac:experiments/1000_see_what_sticks_food_round_2/verdicts.tsv' | ConvertFrom-Csv -Delimiter $tsv | Where-Object verdict -eq Unknown)
if($Phase -eq 'scoped_pairs'){
    . (Join-Path $PSScriptRoot 'search-oracle-archive.ps1')
    return
}
$targetIds=@{}
foreach($target in $targets){$targetIds[$target.id]=$true}
$tabs=@(@('verdicts.tsv','local_references'),@('followup/assessments.tsv','local_reference'),@('followup/scorecard-sources.tsv','local_reference'))
foreach($tab in $tabs) {
    $tableRows=if($Phase -in @('archive','subset')){
        @(ReadGitObject $ServerRoot ("cfd091baea45e595f08a715b40ddd5591bdb0aac:experiments/1000_see_what_sticks_food_round_2/"+$tab[0]) | ConvertFrom-Csv -Delimiter $tsv)
    }else{@(Import-Csv (Join-Path $round $tab[0]) -Delimiter $tsv)}
    foreach($row in $tableRows) {
        if(-not $targetIds.ContainsKey($row.id)){continue}
        AddLocator $row.($tab[1]) $row.id
        $keys=$row.($tab[1])+' '+$row.study
        foreach($match in [regex]::Matches($keys,'(?i)\bPMID[:\s-]*(\d{5,9})(?!\d)')){AddSourceId ("PMID:"+$match.Groups[1].Value) $row.id}
        foreach($match in [regex]::Matches($keys,'(?i)\b(?:PMCID[:\s-]*)?(PMC\d{5,10})(?!\d)')){AddSourceId ("PMCID:"+$match.Groups[1].Value.ToUpperInvariant()) $row.id}
        foreach($match in [regex]::Matches($keys,'(?i)\b(NCT\d{8}|ACTRN\d{14}|ISRCTN\d{8}|DRKS\d{8}|UMIN\d{9}|TCTR\d{11}|IRCT\d{8,}[A-Z0-9]*)(?![A-Za-z0-9])')){AddSourceId $match.Groups[1].Value.ToUpperInvariant() $row.id}
        foreach($match in [regex]::Matches($row.study,'(?i)\b(10\.\d{4,9}/[-._;()/:A-Z0-9]+)')){AddSourceId ('DOI:'+$match.Groups[1].Value.TrimEnd(')', '.', ',', ';')) $row.id}
    }
}
if($Phase -eq 'refresh'){
    foreach($control in (Import-Csv (Join-Path $packet 'oracle-final-source-controls.tsv') -Delimiter $tsv)){
        if(-not $refs.ContainsKey($control.path)){$refs[$control.path]=[Collections.Generic.SortedSet[string]]::new()}
    }

    $diff=@(ReadGitLines $ServerRoot @('-c','core.quotepath=false','diff','--no-renames','--name-status','--diff-filter=AM','cfd091baea45e595f08a715b40ddd5591bdb0aac',$PinnedRevision,'--','research'))
    foreach($line in $diff){
        $change,$path=$line -split [char]9,2
        if($path -notmatch '^research/\d{4}-\d{4}/(?:Source-Text|Cultural-and-Experiential)/.+\.txt$'){continue}
        $changed[$path]=$change
        if(-not $refs.ContainsKey($path)){$refs[$path]=[Collections.Generic.SortedSet[string]]::new()}
    }
}
$blobs=@{}
$askedPaths=@($refs.Keys|Sort-Object)
for($npath=0;$npath -lt $askedPaths.Count;$npath+=40){
    $last=[Math]::Min($askedPaths.Count-1,$npath+39)
    $argsPaths=@($askedPaths[$npath..$last])
    $entries=@(ReadGitLines $ServerRoot (@('-c','core.quotepath=false','ls-tree','-r','-l',$PinnedRevision,'--')+$argsPaths))
    foreach($line in $entries){
        if($line -match '^100(?:644|755) blob ([a-f0-9]{40})\s+(\d+)\t(.+)$' -and $refs.ContainsKey($Matches[3])){
            $blobs[$Matches[3]]=@($Matches[1],[int64]$Matches[2])
        }
    }
}
function GitBlobId([byte[]]$body){
    $hash=[Security.Cryptography.IncrementalHash]::CreateHash([Security.Cryptography.HashAlgorithmName]::SHA1)
    try{
        $hash.AppendData($encoding.GetBytes('blob '+$body.Length+[char]0))
        $hash.AppendData($body)
        return [Convert]::ToHexString($hash.GetHashAndReset()).ToLowerInvariant()
    }finally{$hash.Dispose()}
}
$sourceReads=[Collections.Generic.List[psobject]]::new()
foreach($path in ($refs.Keys|Sort-Object)) {
    $returned=[IO.MemoryStream]::new()
    $expected=$blobs[$path]
    $physicalHash=''
    $cultureCollection=''
    $cultureRole=''
    $cultureKind=''
    $offset=0
    $pages=0
    $bytes=0
    $err=''
    $isCulture=$false
    $cultureFields=''
    try {
        do {
            $part=CallMcp 'oracle_read_source' @{path=$path;offset=$offset}
            if($part.path -cne $path -or [int64]$part.offset -ne $offset){throw 'Returned source locator differs'}
            if($pages -eq 0) {
                $headers=([string]$part.text -split '\r?\n'|Select-Object -First 24) -join [char]10
                $isCulture=($null -ne $part.cultural)
                if($isCulture){
                    $cultureFields=(@($part.cultural.Keys)|Sort-Object) -join '|'
                    $cultureCollection=$part.cultural.collection
                    $cultureRole=$part.cultural.evidence_role
                    $cultureKind=$part.cultural.source_kind
                }
                if($changed.ContainsKey($path)){
                    $titleMatch=[regex]::Match($headers,'(?im)^(?:Title|Thread title|Source title)\s*:\s*(.+)$')
                    $sourceTitle=if($titleMatch.Success){$titleMatch.Groups[1].Value.Trim()}else{([string]$part.text -split '\r?\n',2)[0]}
                    $terms=@([regex]::Matches($sourceTitle,'[\p{L}\p{N}]+') | ForEach-Object {$_.Value} | Select-Object -First 12) -join ' '
                    $nativeKinds=if($path -match '/Cultural-and-Experiential/([^/]+)/'){
                        $sub=$Matches[1].ToLowerInvariant().Replace('-','_')
                        if($sub -in @('conversations','traditional_practices','ceremonial_accounts','personal_reports','local_knowledge')){@($sub,'cultural')}else{@('cultural')}
                    }else{@('source_text')}
                    $categoryTrials[$path]=[pscustomobject]@{terms=$terms;kinds=@($nativeKinds)}
                }
                $linked=@($refs[$path])
                if($linked.Count -eq 0){$linked=@('')}
                foreach($m in [regex]::Matches($headers,'(?im)^PMID\s*:\s*(\d{5,9})\b')){foreach($claim in $linked){AddSourceId ('PMID:'+$m.Groups[1].Value) $claim}}
                foreach($m in [regex]::Matches($headers,'(?im)^PMCID\s*:\s*(PMC\d{5,10})\b')){foreach($claim in $linked){AddSourceId ('PMCID:'+$m.Groups[1].Value.ToUpperInvariant()) $claim}}
                foreach($m in [regex]::Matches($headers,'(?im)^DOI\s*:\s*(?:https?://doi.org/)?(10\.\d{4,9}/\S+)')){foreach($claim in $linked){AddSourceId ('DOI:'+$m.Groups[1].Value.TrimEnd('.')) $claim}}
            }
            $data=$encoding.GetBytes([string]$part.text)
            $returned.Write($data,0,$data.Length)
            $bytes+=$data.Length
            $pages++
            $offset=$part.next_offset
        }while($null -ne $offset)
        $local=[IO.File]::OpenRead((Join-Path $ServerRoot $path))
        try{$physicalHash=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($local)).ToLowerInvariant()}finally{$local.Dispose()}
    }catch{$err=($_.Exception.Message).Replace($ServerRoot,'[checkout]').Replace($ReviewRoot,'[checkout]')}
    $data=$returned.ToArray()
    $returned.Dispose()
    $hash=if($err){''}else{[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($data)).ToLowerInvariant()}
    $computedObject=if($err){''}else{GitBlobId $data}
    $expectedObject=if($expected){$expected[0]}else{''}
    $equal=($computedObject -and $computedObject -ceq $expectedObject)
    $clean=if($err -or $equal){$computedObject}else{
        $lf=$encoding.GetString($data).Replace(([string][char]13+[char]10),([string][char]10))
        GitBlobId ($encoding.GetBytes($lf))
    }
    $equivalent=if($err -or -not $expectedObject){'unavailable'}elseif($equal){'exact'}elseif($clean -ceq $expectedObject){'CRLF-to-LF'}else{'mismatch'}
    $sourceReads.Add([pscustomobject]@{path=$path;change=$changed[$path];linked_claims=($refs[$path] -join '|');native_cultural_metadata=$isCulture;native_cultural_collection=$cultureCollection;native_evidence_role=$cultureRole;native_cultural_kind=$cultureKind;native_cultural_fields=$cultureFields;pages=$pages;bytes_read=$bytes;returned_text_sha256=$hash;physical_sha256=$physicalHash;matches_physical_bytes=[bool]($hash -and $hash -ceq $physicalHash);expected_git_blob=$expectedObject;returned_git_blob=$computedObject;matches_committed_bytes=[bool]$equal;lf_git_blob=$clean;git_equivalence=$equivalent;error=$err})
    if(($sourceReads.Count % 100) -eq 0){
        ExportReceipt $sourceReads (Join-Path $receipts "oracle-$Phase-source-reads.tsv")
        Write-Host "Read $($sourceReads.Count)/$($refs.Count) archived sources"
    }
}
ExportReceipt $sourceReads (Join-Path $receipts "oracle-$Phase-source-reads.tsv")
$requests=@((Join-Path $packet 'supplemental-oracle-ids.tsv'))
foreach($dir in (Get-ChildItem -LiteralPath $packet -Directory)){
    $extra=Join-Path $dir.FullName 'oracle-identifiers.tsv'
    if(Test-Path -LiteralPath $extra -PathType Leaf){$requests+=$extra}
}
foreach($requested in $requests){
    if(Test-Path -LiteralPath $requested -PathType Leaf){
        foreach($row in (Import-Csv $requested -Delimiter $tsv)){AddSourceId $row.identifier $row.id}
    }
}
if($Phase -eq 'refresh'){. (Join-Path $PSScriptRoot 'read-provenance-identifiers.ps1')}
. (Join-Path $PSScriptRoot 'lookup-oracle-identifiers.ps1')

. (Join-Path $PSScriptRoot 'search-oracle-archive.ps1')
