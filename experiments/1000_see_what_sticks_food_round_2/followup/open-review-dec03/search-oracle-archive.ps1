# Use the frozen symptom's published alias table as the first alternate endpoint;
# then widen an exact culinary name with a common or botanical search alias.
# Broad taxa, food classes, and related exposures are discovery routes only.
$foodAlias=@{
    'adzuki beans'='Vigna angularis';'allspice'='Pimenta dioica';'almond'='Prunus dulcis';'almond oil'='sweet almond oil';
    'amaranth'='Amaranthus';'anise seed'='Pimpinella anisum';'annatto'='Bixa orellana';'apple'='Malus domestica';
    'apricot'='Prunus armeniaca';'artichoke'='Cynara';'arugula'='Eruca';'asparagus'='Asparagus officinalis';'avocado oil'='Persea americana oil';
    'banana'='Musa';'barley'='Hordeum vulgare';'basil'='Ocimum basilicum';'bay leaf'='Laurus nobilis';
    'beef'='red meat';'beetroot'='beet';'bell pepper'='Capsicum annuum';'black beans'='Phaseolus vulgaris';'black pepper'='Piper nigrum';
    'black tea'='Camellia sinensis';'black-eyed peas'='Vigna unguiculata';'blackberry'='Rubus';'blueberry'='Vaccinium';
    'bok choy'='pak choi';'brazil nut'='Bertholletia excelsa';'broccoli'='broccoli sprouts';'brown rice'='whole grain rice';
    'brussels sprouts'='Brassica oleracea';'buckwheat groats'='Fagopyrum esculentum';'butternut squash'='Cucurbita moschata';
    'button mushroom'='Agaricus bisporus';'canola oil'='rapeseed oil';'cantaloupe'='Cucumis melo'
}
$frozenAliases=@{}
foreach($ingredient in (Import-Csv (Join-Path $round 'ingredients.tsv') -Delimiter $tsv)){$frozenAliases[$ingredient.ingredient]=@($ingredient.aliases -split '\|'|Where-Object {$_})}
$sharedAliases=@{}
foreach($ingredient in (Import-Csv (Join-Path $packet 'exposure-terms.tsv') -Delimiter $tsv)){
    $sharedAliases[$ingredient.ingredient]=@($ingredient.discovery_terms -split '\|'|Where-Object {$_})
}
$alternate=@{}
foreach($sym in (Import-Csv (Join-Path $round 'symptoms.tsv') -Delimiter $tsv)){$alternate[$sym.symptom]=($sym.aliases -split '\|')[0]}
$freeze=@{}
foreach($item in (Import-Csv (Join-Path $round 'freeze.tsv') -Delimiter $tsv)){$freeze[$item.id]=$item}
$catalogQueries=[Collections.Generic.List[psobject]]::new()
$allPaths=[IO.StreamWriter]::new((Join-Path $scratch "$Phase-candidate-paths.tsv"),$false,$encoding)
$allPaths.WriteLine((@('scope','source_kind','route','terms','expected_path','rank','path') -join $tsv))
function SearchArchive([string]$id,[string]$kind,[string]$terms,[string]$expectedPath,[string]$route) {
    $paths=[Collections.Generic.List[string]]::new()
    $start=0
    do {
        $page=CallMcp 'oracle_search_catalog' @{terms=$terms;source_kind=$kind;offset=$start;limit=100}
        if($page.revision -ne $catalogRevision){throw 'Catalog revision changed during retrieval'}
        foreach($entry in $page.matches) {
            $paths.Add([string]$entry.path)
            $allPaths.WriteLine((@($id,$kind,$route,$terms,$expectedPath,$paths.Count,$entry.path) -join $tsv))
        }
        $start=$page.next_offset
    }while($null -ne $start)
    if($paths.Count -ne $page.total){throw "Page count mismatch for $id / $terms"}
    $catalogQueries.Add([pscustomobject]@{scope=$id;source_kind=$kind;route=$route;terms=$terms;expected_path=$expectedPath;expected_path_found=if($expectedPath){$paths.Contains($expectedPath)}else{''};total_paths=$page.total;retrieved_paths=$paths.Count;ranked_first_five=(@($paths|Select-Object -First 5) -join '|');catalog_revision=$catalogRevision})
}
$plans=[Collections.Generic.List[psobject]]::new()
$seen=[Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
function PlanArchive([string]$scope,[string]$kind,[string]$terms,[string]$expectedPath,[string]$route){
    $key=@($scope,$kind,$terms,$expectedPath) -join $tsv
    if($terms.Trim() -and $seen.Add($key)){
        $plans.Add([pscustomobject]@{scope=$scope;source_kind=$kind;terms=$terms;expected_path=$expectedPath;route=$route})
    }
}
foreach($path in ($categoryTrials.Keys|Sort-Object)){
    $test=$categoryTrials[$path]
    foreach($kind in $test.kinds){PlanArchive 'changed_source' $kind $test.terms $path 'changed note title in its indexed category'}
}
$foods=@($targets|ForEach-Object{$freeze[$_.id].ingredient}|Sort-Object -Unique)
$cultureFoods=if($Phase -ne 'scoped_pairs'){$foods}else{@()}
foreach($name in $cultureFoods){
    foreach($kind in @('cultural','conversations')){PlanArchive $name $kind $name '' 'culinary name'}
}
if($Phase -ne 'subset'){
    foreach($target in $targets){
        $item=$freeze[$target.id]
        PlanArchive $item.id 'all' "$($item.ingredient) $($alternate[$item.symptom])" '' 'canonical exposure and clinical endpoint alias'
    }
    foreach($target in $targets){
        $item=$freeze[$target.id]
        PlanArchive $item.id 'source_text' "$($foodAlias[$item.ingredient]) $($alternate[$item.symptom])" '' 'scientific or common exposure alias and clinical endpoint alias'
    }
    foreach($target in $targets){
        $item=$freeze[$target.id]
        PlanArchive $item.id 'source_text' "$($item.ingredient) $($item.preparation) $($alternate[$item.symptom]) Parkinson" '' 'frozen preparation with Parkinson marker and clinical endpoint alias'
        PlanArchive $item.id 'all' "$($item.ingredient) $($item.symptom)" '' 'frozen exposure and symptom wording'
    }
    foreach($target in $targets){
        $item=$freeze[$target.id]
        $names=@($frozenAliases[$item.ingredient])+@($sharedAliases[$item.ingredient])|Where-Object {$_ -and $_ -ne $item.ingredient}|Sort-Object -Unique
        foreach($name in $names){PlanArchive $item.id 'source_text' "$name $($alternate[$item.symptom])" '' 'frozen or expanded exposure alias and clinical endpoint alias'}
    }
}
foreach($name in $cultureFoods){
    $names=@($frozenAliases[$name])+@($sharedAliases[$name])|Where-Object {$_ -and $_ -ne $name}|Sort-Object -Unique
    foreach($alias in $names){
        foreach($kind in @('cultural','conversations')){PlanArchive $name $kind $alias '' 'culinary discovery alias'}
    }
}
ExportReceipt $plans (Join-Path $receipts "oracle-$Phase-query-plan.tsv")
try {
    foreach($plan in $plans){
        SearchArchive $plan.scope $plan.source_kind $plan.terms $plan.expected_path $plan.route
        if(($catalogQueries.Count % 100) -eq 0){
            $allPaths.Flush()
            ExportReceipt $catalogQueries (Join-Path $receipts "oracle-$Phase-searches.tsv")
            Write-Host "Completed $($catalogQueries.Count)/$($plans.Count) archive searches"
        }
    }
}finally{
    $allPaths.Dispose()
    if($catalogQueries.Count){ExportReceipt $catalogQueries (Join-Path $receipts "oracle-$Phase-searches.tsv")}
}
ExportReceipt $catalogQueries (Join-Path $receipts "oracle-$Phase-searches.tsv")
if($Phase -eq 'scoped_pairs'){Write-Host "Completed $($catalogQueries.Count) scoped, claim-specific clinical FTS searches";return}
Write-Host "Read $($sourceReads.Count) linked archive files ($(@($sourceReads|Where-Object error).Count) access issues), looked up $($exact.Count) identifiers and paged $($catalogQueries.Count) archive searches."
