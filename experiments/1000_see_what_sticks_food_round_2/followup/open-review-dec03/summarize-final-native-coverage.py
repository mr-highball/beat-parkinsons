"""Reconcile every eligible claim and both broad cultural categories to the final native results."""
import argparse
import collections
import csv
import gzip
import json
from pathlib import Path

def rows(file):
    opener=gzip.open if file.suffix==".gz" else open
    with opener(file,"rt",encoding="utf-8-sig",newline="") as f:
        yield from csv.DictReader(f,delimiter="\t")

def write(file,fields,records):
    with file.open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=fields,delimiter="\t",lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)

def main(first,final):
    frozen={r["id"]:r for r in rows(first/"oracle-baseline.tsv")}
    published={r["id"]:r for r in rows(final/"oracle-committed.tsv")}
    foods={r["ingredient"] for r in frozen.values()}
    food_names={food.casefold():food for food in foods}
    prior={(food_names[r["ingredient"].casefold()],r["path"]):r for r in rows(first/"oracle-refresh-cultural-candidate-screen.tsv")}
    if set(frozen)!=set(published):raise ValueError("Eligible claims and native publication differ")
    query=collections.Counter()
    planned=collections.Counter()
    ranked=collections.Counter()
    paths=collections.defaultdict(set)
    clinical=collections.defaultdict(set)
    culture=collections.defaultdict(set)
    culture_terms=collections.defaultdict(set)
    for record in rows(final/"oracle-refresh-searches.tsv"):
        if record["expected_path"]:continue
        key=(record["scope"],record["source_kind"])
        query[key]+=1
        planned[key]+=int(record["total_paths"])
    for record in rows(final/"oracle-refresh-candidates.tsv.gz"):
        if record["expected_path"]:continue
        s,kind,path=record["scope"],record["source_kind"],record["path"]
        ranked[s,kind]+=1
        if s in frozen:
            paths[s].add(path)
            if "/Source-Text/" in path and path.lower().endswith(".txt"):clinical[s].add(path)
        elif s in foods and kind in ("cultural","conversations"):
            culture[s,path,record["git_blob"]].add(kind)
            culture_terms[s,path,record["git_blob"]].add(record["terms"])
    if any(planned[k]!=ranked[k] for k in planned) or ranked.keys()-planned.keys():
        raise ValueError("Native search counts do not match the full ranked receipt")
    claim_rows=[]
    for i,record in sorted(frozen.items()):
        if not all(query[i,k] for k in ("all","source_text")):raise ValueError("Eligible claim missing a search: "+i)
        count=sum(n for (scope,k),n in query.items() if scope==i)
        hits=sum(n for (scope,k),n in ranked.items() if scope==i)
        claim_rows.append(dict(id=i,ingredient=record["ingredient"],preparation=record["preparation"],symptom=record["symptom"],
                          published_display=published[i]["display_verdict"],research_tier=published[i]["research_tier"],native_queries=count,
                          all_category_queries=query[i,"all"],clinical_source_text_queries=query[i,"source_text"],ranked_entries=hits,
                          distinct_returned_paths=len(paths[i]),distinct_scientific_texts=len(clinical[i])))
    write(final/"per-claim-catalog-search.tsv",list(claim_rows[0]),claim_rows)
    culture_rows=[]
    for key,kinds in sorted(culture.items()):
        food,path,blob=key
        before=prior.get((food,path))
        status="previously screened same food and identical source bytes" if before and before["git_blob"]==blob else "requires comparison"
        culture_rows.append(dict(ingredient=food,path=path,git_blob=blob,categories="|".join(sorted(kinds)),
                           terms="|".join(sorted(culture_terms[key])),prior_disposition=before["action"] if before else "",status=status))
    write(final/"cultural-search-crosswalk.tsv",list(culture_rows[0]),culture_rows)
    category_rows=[dict(ingredient=food,source_kind=kind,query_count=query[food,kind],ranked_entries=ranked[food,kind])
                   for food in sorted(foods) for kind in ("cultural","conversations")]
    if not all(r["query_count"] for r in category_rows):raise ValueError("Cultural source filters incomplete")
    write(final/"food-cultural-search-counts.tsv",list(category_rows[0]),category_rows)
    out=dict(eligible_claims=len(claim_rows),eligible_claim_searches=sum(r["native_queries"] for r in claim_rows),
             eligible_claims_with_returned_paths=sum(bool(r["distinct_returned_paths"]) for r in claim_rows),
             eligible_claims_with_zero_returned_paths=sum(not r["distinct_returned_paths"] for r in claim_rows),
             eligible_claim_scientific_source_pairs=sum(r["distinct_scientific_texts"] for r in claim_rows),
             cultural_foods=len(foods),cultural_filter_queries=sum(r["query_count"] for r in category_rows),
             cultural_food_source_pairs=len(culture_rows),cultural_distinct_sources=len({r["path"] for r in culture_rows}),
             cultural_crosswalk=dict(collections.Counter(r["status"] for r in culture_rows)),
             previous_cultural_pairs_missing=sum((f,p) not in {(r["ingredient"],r["path"]) for r in culture_rows} for (f,p) in prior))
    (final/"coverage-summary.json").write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(out))
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first",type=Path)
    parser.add_argument("final",type=Path)
    args=parser.parse_args()
    main(args.first,args.final)
