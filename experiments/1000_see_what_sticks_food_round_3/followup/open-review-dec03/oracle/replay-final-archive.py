"""Replay all registered Round 3 food/endpoint archive queries after scientific integration."""
from collections import Counter,defaultdict
from datetime import datetime,timezone
from hashlib import sha256
from pathlib import Path
import argparse,csv,gzip,importlib.util,io,json,os,subprocess

def read(path):
    opener=gzip.open if path.suffix==".gz" else open
    with opener(path,"rt",encoding="utf-8-sig",newline="") as stream:
        return list(csv.DictReader(stream,delimiter="\t"))

def output(path,data,cols):
    temp=path.with_name(path.name+".pending")
    body=io.StringIO(newline="")
    writer=csv.DictWriter(body,cols,delimiter="\t",lineterminator="\n")
    writer.writeheader();writer.writerows(data)
    raw=body.getvalue().encode("utf8")
    if path.suffix==".gz":
        with temp.open("wb") as disk,gzip.GzipFile(filename="",mode="wb",fileobj=disk,mtime=0) as f:f.write(raw)
    else:temp.write_bytes(raw)
    os.replace(temp,path)

def relative_file_id(f):
    return f.name.removesuffix("-queries.tsv")

def baseline(ranks,queries):
    catalog=defaultdict(dict);totals={}
    native_to_route={q["query_id"]:(q["id"],q["source_kind"],q["terms"]) for q in queries}
    for q in queries:
        key=native_to_route[q["query_id"]]
        if key in totals and totals[key]!=int(q["total"]):raise ValueError("Inconsistent prior total")
        totals[key]=int(q["total"])
    for rank in ranks:
        key=native_to_route[rank["query_id"]];n=int(rank["rank"])
        if n in catalog[key] and catalog[key][n]!=rank["path"]:raise ValueError("Conflicting prior rank")
        catalog[key][n]=rank["path"]
    return totals,catalog

def work(root,revision,baseline_stage,tails,out):
    root=root.resolve();out.mkdir(parents=True,exist_ok=True)
    prior="b5f30272582763c91365d45b4f356f9f53dd67b2"
    git=lambda *args:subprocess.check_output(["git","-C",str(root),*args])
    def guard():
        if git("rev-parse","HEAD").decode().strip()!=revision:raise ValueError("Requested revision is not the current checkout")
    guard()
    tail_status=json.loads((tails/"state.json").read_text())
    if tail_status["state"]!="complete" or tail_status["total_checked_queries"]!=566 or tail_status["total_recovered_tail_ranks"]!=68964:raise ValueError("The sealed historical SQLite audit must have verified the bounded stock windows first")
    delta=set(git("diff","--name-only","-z",prior,revision,"--","research").decode().split("\0"));delta.discard("")
    inventory={}
    for line in git("ls-tree","-rz",revision,"--","research").split(b"\0"):
        if line:
            p,path=line.split(b"\t",1);inventory[path.decode()]=p.split()[2].decode()
    module_path=Path(__file__).with_name("validate-scorecards.py")
    loader=importlib.util.spec_from_file_location("r3_stock_client",module_path)
    engine=importlib.util.module_from_spec(loader);loader.loader.exec_module(engine)
    client=engine.Client(root,out)
    try:
        report=client.call("oracle_status",{});cs=report["catalog"]
        supported=[k for k in inventory if Path(k).suffix.lower() in {".txt",".md",".tsv"}]
        if report["claims"]["revision"]!=revision or not cs["ready"] or cs["indexed"]!=len(supported) or cs["read_errors"]:
            raise ValueError("Stock current archive does not match reviewed Git count")
        global_counts=Counter();report_food=[]
        for source in sorted((baseline_stage/"supplemental").glob("*-queries.tsv")):
            nm=relative_file_id(source)
            rows=read(source)
            primary,previous=baseline(read(source.with_name(nm+"-ranks.tsv.gz")),rows)
            tails_q=read(tails/(nm+"-queries.tsv"))
            ttotal,ts=baseline(read(tails/(nm+"-ranks.tsv.gz")),tails_q)
            for key in ttotal:
                if ttotal[key]!=primary[key]:raise ValueError("Original and completed baseline FTS counts differ")
                previous[key]=ts[key]
            fresh={};pages=[];ranks=[];comparison=[];memberships=[];counts=Counter()
            for id_,kind,terms in sorted(primary):
                key=(id_,kind,terms);old=previous[key]
                if len(old)!=primary[key] or set(old)!=set(range(1,primary[key]+1)):raise ValueError("Incomplete baseline for "+repr(key))
                if (kind,terms) not in fresh:
                    found={};cursor=0
                    while True:
                        ans=client.call("oracle_search_catalog",{"source_kind":kind,"terms":terms,"offset":cursor,"limit":80})
                        if ans["revision"]!=cs["revision"]:raise ValueError("Archive revision changed")
                        found.update({rank:x["path"] for rank,x in enumerate(ans["matches"],cursor+1)})
                        pages.append(dict(id=id_,source_kind=kind,terms=terms,offset=cursor,limit=80,total=ans["total"],returned=len(ans["matches"]),next_offset=ans.get("next_offset")))
                        if ans.get("next_offset") is None:break
                        if ans["next_offset"]<=cursor:raise ValueError("Nonadvancing native cursor")
                        cursor=ans["next_offset"]
                    if len(found)!=ans["total"] or len(set(found.values()))!=ans["total"]:raise ValueError("Final native membership has duplicates")
                    fresh[kind,terms]=found
                else:found=fresh[kind,terms]
                present=set(found.values());past=set(old.values())
                added=present-past;removed=past-present
                for state,paths in (("added",added),("removed",removed)):
                    for path in sorted(paths):
                        memberships.append(dict(id=id_,source_kind=kind,terms=terms,membership=state,path=path,git_blob=inventory.get(path,""),changed_scientific_source=path in delta))
                for rank,path in sorted(found.items()):
                    ranks.append(dict(id=id_,source_kind=kind,terms=terms,rank=rank,path=path,git_blob=inventory[path]))
                different=sum(old.get(k)!=p for k,p in found.items())
                comparison.append(dict(id=id_,source_kind=kind,terms=terms,baseline=primary[key],final=len(found),shared=len(past & present),added=len(added),removed=len(removed),rank_position_changes=different,preexisting_unchanged_new_members=sum(p not in delta for p in added)))
                counts.update(queries=1,ranks=len(found),added=len(added),removed=len(removed),preexisting_unchanged_new_members=sum(p not in delta for p in added))
            output(out/(nm+"-queries.tsv"),pages,["id","source_kind","terms","offset","limit","total","returned","next_offset"])
            output(out/(nm+"-ranks.tsv.gz"),ranks,["id","source_kind","terms","rank","path","git_blob"])
            output(out/(nm+"-comparison.tsv"),comparison,["id","source_kind","terms","baseline","final","shared","added","removed","rank_position_changes","preexisting_unchanged_new_members"])
            output(out/(nm+"-member-differences.tsv"),memberships,["id","source_kind","terms","membership","path","git_blob","changed_scientific_source"])
            report_food.append(dict(ingredient=rows[0]["ingredient"],**counts));global_counts.update(counts)
            (out/"progress.json").write_text(json.dumps({"completed":len(report_food),"native_requests":client.calls}),encoding="utf8")
        guard()
        end=client.call("oracle_status",{})
        if end["claims"]["revision"]!=revision or end["catalog"]["refreshed_at_utc"]!=cs["refreshed_at_utc"]:raise ValueError("Catalog/claims changed during the final FTS sweep")
        if global_counts["queries"]!=9996:raise ValueError("Final registered FTS query count differs")
        clear=dict(revision=revision,baseline_revision=prior,historical_tail_method=tail_status["method"],historical_sealed_database_sha256=tail_status["database_sha256"],historical_verified_stock_prefix_positions=tail_status["counts"]["verified_stock_prefix"],source_tree=git("rev-parse",revision+":research").decode().strip(),stock_entry=engine.ENTRY,catalog_revision=cs["revision"],refreshed_at_utc=cs["refreshed_at_utc"],supported_files=len(supported),food_count=len(report_food),counts=global_counts,foods=report_food,native_requests=client.calls,finished=datetime.now(timezone.utc).isoformat())
        (out/"verification.json").write_text(json.dumps(clear,indent=2)+"\n",encoding="utf8")
    finally:
        client.close()

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--repo",required=True,type=Path);a.add_argument("--revision",required=True)
    a.add_argument("--baseline",required=True,type=Path);a.add_argument("--tails",required=True,type=Path)
    a.add_argument("--out",required=True,type=Path)
    v=a.parse_args();work(v.repo,v.revision,v.baseline,v.tails,v.out)
