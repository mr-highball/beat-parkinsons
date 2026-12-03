"""Verify exact identifiers and stored bibliographic paths through the current stock R3 MCP."""
from pathlib import Path
from collections import defaultdict
import argparse,csv,hashlib,importlib.util,json,re,subprocess,os
def read(path):
    with path.open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f,delimiter="\t"))
def export(path,rows,fields):
    with path.open("w",encoding="utf8",newline="") as f:
        w=csv.DictWriter(f,fields,delimiter="\t",lineterminator="\n");w.writeheader();w.writerows(rows)
def stock_engine():
    f=Path(__file__).with_name("validate-scorecards.py");s=importlib.util.spec_from_file_location("r3_stock",f);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def lexical_terms(path,body):
    title=re.search(r"(?im)^title\s*:\s*(.{5,400})$",body[:10000])
    def words(s):
        return re.findall(r"[A-Za-z0-9]+",s)
    skip={"the","and","for","with","into","study","from","food","record","text","trial","report","group","clinical","evidence","extract","source","case","randomized","cross","over","observational","published","dated","approach","human","among","effects","model","than","were","from","using","effect","research","article","annual","other"}
    raw=(title[1] if title else "")
    titlewords=sorted(dict.fromkeys(w for w in words(raw) if len(w)>=3 and w.lower() not in skip),key=lambda s:-len(s))
    fwords=[w for w in words(Path(path).stem) if len(w)>=3 and w.lower() not in skip and not re.match(r"(?i)^(?:pmid|pmc)?\d+$",w)]
    options=[]
    if len(titlewords)>=3:options += [" ".join(titlewords[:4])," ".join(titlewords[:2])]
    if len(fwords)>=2:options += [" ".join(fwords[:3])," ".join(fwords[:2])]
    ident=re.search(r"(?im)^\s*(?:PMID|PMCID)\s*:\s*(?:PMC)?(\d{6,9})\b",body[:4000])
    if ident:options.append(ident[1])
    return list(dict.fromkeys(x.lower() for x in options if x))
def run(root,rev,out,request_dir,source_plan,extra_queries=None):
    root,out=root.resolve(),out.resolve();out.mkdir(parents=True,exist_ok=True)
    call=lambda *args:subprocess.check_output(["git","-C",str(root),*args])
    def guard():
        if call("rev-parse","HEAD").decode().strip()!=rev:raise ValueError("Unexpected live revision")
    guard();engine=stock_engine();client=engine.Client(root,out)
    try:
        status=client.call("oracle_status",{});cat=status["catalog"]
        if status["claims"]["revision"]!=rev or not cat["ready"] or cat["read_errors"]:raise ValueError("Native snapshot unsuitable")
        ids=defaultdict(set)
        requests=[]
        for path in sorted(request_dir.glob("*.json")):
            req=json.loads(path.read_text(encoding="utf-8-sig"));requests.append((path.stem,req))
            for k in req["identifiers"]:ids[k].add(path.stem)
        keys=sorted(ids);exact=[]
        for start in range(0,len(keys),80):
            chunk=keys[start:start+80];v=client.call("oracle_find_sources",dict(identifiers=chunk))
            if len(v["results"])!=len(chunk) or v["revision"]!=cat["revision"]:raise ValueError("Exact result mismatch")
            for k,row in zip(chunk,v["results"]):
                pp=[m["path"] for m in row["matches"]]
                exact.append(dict(identifier=k,normalized=row["identifier"],requested_by="|".join(sorted(ids[k])),matches=len(pp),relative_paths="|".join(pp)))
        export(out/"requested-exact-identifiers.tsv",exact,["identifier","normalized","requested_by","matches","relative_paths"])
        supplemental=[]
        if extra_queries:
            for file in sorted(extra_queries.glob("text-request-*.json")):
                query=json.loads(file.read_text(encoding="utf-8-sig"))
                for kind in query["source_kinds"]:
                    offset=0
                    while True:
                        page=client.call("oracle_search_catalog",dict(terms=query["terms"],source_kind=kind,offset=offset,limit=80))
                        if page["revision"]!=cat["revision"]:raise ValueError("Locator replay revision mismatch")
                        paths=[m["path"] for m in page["matches"]]
                        supplemental.append(dict(batch=file.stem,terms=query["terms"],kind=kind,offset=offset,limit=80,total=page["total"],returned=len(paths),relative_paths="|".join(paths)))
                        nxt=page.get("next_offset")
                        if nxt is None:break
                        if nxt<=offset:raise ValueError("Stationary research-locator cursor")
                        offset=nxt
        export(out/"supplemental-locator-queries.tsv",supplemental,["batch","terms","kind","offset","limit","total","returned","relative_paths"])
        bibliographic=[];n_sources=0;located=0;by_kind=defaultdict(int)
        for row in read(source_plan):
            p=row["path"]
            if not p.endswith(".txt"):continue
            n_sources+=1
            body=call("show",rev+":"+p).decode("utf-8-sig")
            kind="conversations" if "/Conversations/" in p else ("cultural" if "/Cultural-and-Experiential/" in p else "source_text")
            by_kind[kind]+=1
            hit=False
            for option,terms in enumerate(lexical_terms(p,body),1):
                resp=client.call("oracle_search_catalog",dict(terms=terms,source_kind=kind,offset=0,limit=100))
                if resp["revision"]!=cat["revision"]:raise ValueError("FTS catalog changed")
                hits=[m["path"] for m in resp["matches"]];hit=p in hits
                bibliographic.append(dict(path=p,source_kind=kind,deterministic_term_option=option,terms_sha256=hashlib.sha256(terms.encode()).hexdigest(),total=resp["total"],offset=0,limit=100,returned=len(hits),expected_path_found=hit,rank=hits.index(p)+1 if hit else "",catalog_revision=cat["revision"]))
                if hit:break
            located+=hit
        export(out/"bibliographic-path-queries.tsv",bibliographic,["path","source_kind","deterministic_term_option","terms_sha256","total","offset","limit","returned","expected_path_found","rank","catalog_revision"])
        guard();end=client.call("oracle_status",{})
        if end["claims"]["revision"]!=rev or end["catalog"]["refreshed_at_utc"]!=cat["refreshed_at_utc"]:raise ValueError("Snapshot changed")
        summary=dict(revision=rev,stock_entry=engine.ENTRY,catalog_revision=cat["revision"],catalog_refreshed=cat["refreshed_at_utc"],requested_unique_identifiers=len(exact),identifiers_with_matches=sum(r["matches"]>0 for r in exact),registered_text_notes=n_sources,source_kinds=dict(by_kind),lexical_matched=located,bibliographic_queries=len(bibliographic),locator_query_pages=len(supplemental),native_requests=client.calls)
        (out/"verification.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf8")
    finally:client.close()
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--repo",type=Path,required=True);p.add_argument("--revision",required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--requests",type=Path,required=True);p.add_argument("--sources",type=Path,required=True)
    p.add_argument("--text-requests",type=Path)
    a=p.parse_args();run(a.repo,a.revision,a.out,a.requests,a.sources,a.text_requests)
