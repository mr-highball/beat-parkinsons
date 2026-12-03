"""Verify a refreshed stock catalog, physical inventory, and selected native source reads."""
import argparse
import csv
import gzip
import hashlib
import importlib.util
import io
import json
import os
import re
import sqlite3
import subprocess
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

def stock_module():
    module_path=Path(__file__).with_name("validate-scorecards.py")
    loader=importlib.util.spec_from_file_location("round3_stock_client",module_path)
    module=importlib.util.module_from_spec(loader)
    loader.loader.exec_module(module)
    return module

def digest(data):
    return hashlib.sha256(data).hexdigest()

def blob_id(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()

def write_rows(path, rows, fields):
    with path.open("w",encoding="utf8",newline="") as file:
        writer=csv.DictWriter(file,fields,delimiter="\t",lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

def eligible_path(path):
    return path.startswith("research/") and Path(path).suffix.lower() in {".txt",".md",".tsv"}

def candidates(path, content, registry):
    keys=set(registry)
    name=Path(path).name
    keys.update("PMID:"+value for value in re.findall(r"\bPMID[: _-]?(\d{5,9})\b",name,re.I))
    keys.update("PMC"+value for value in re.findall(r"\bPMC[: _-]?(\d{4,10})\b",name,re.I))
    if not path.lower().endswith(".txt"):
        return keys
    for line in content.splitlines()[:35]:
        field=re.match(r"^\s*(PMID|PMCID|DOI)\s*:\s*([^\n|]{1,180})$",line,re.I)
        if not field:continue
        label,value=field.groups()
        if label.upper()=="PMID":
            m=re.match(r"(\d{5,9})\b",value)
            if m:keys.add("PMID:"+m[1])
        elif label.upper()=="PMCID":
            m=re.match(r"PMC\s*(\d{4,10})\b",value,re.I)
            if m:keys.add("PMC"+m[1])
        else:
            m=re.match(r"(?:https?://doi.org/)?(10\.\d{4,9}/[^\s;|]+)",value,re.I)
            if m:keys.add("DOI:"+m[1].strip(".,;"))
    return keys

def verify(root,revision,out,prior=None,source_file=None,path_column="path",id_column=None,partial_only=False):
    root,out=root.resolve(),out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    get=lambda *args:subprocess.check_output(["git","-C",str(root),*args])
    def guard():
        if get("rev-parse","HEAD").decode().strip()!=revision:raise ValueError("The requested Git revision is not the live checkout")
    guard()
    start=datetime.now(timezone.utc).isoformat()
    db=root/"build/parkinsons-oracle/catalog.sqlite3"
    if not db.is_file() or any(Path(str(db)+s).exists() for s in ("-journal","-wal")):
        raise ValueError("An active or unfinished stock database transaction needs to finish first")
    blobs={}
    for item in get("ls-tree","-rz",revision,"--","research").split(b"\0"):
        if item:
            metadata,p=item.split(b"\t",1)
            path=p.decode()
            if eligible_path(path):blobs[path]=metadata.split()[2].decode()
    file_inventory={}
    for top,dirs,files in os.walk(root/"research"):
        for name in files:
            path=Path(top,name)
            rel=path.relative_to(root).as_posix()
            if eligible_path(rel):file_inventory[rel]=path.stat()
    if set(file_inventory)!=set(blobs):raise ValueError("Git versus physical source membership differs")
    if os.name=="nt":
        from readonly_winsqlite import ReadOnlySQLite
        connection=ReadOnlySQLite(db)
    else:
        connection=sqlite3.connect(db.as_uri()+"?mode=ro&immutable=1",uri=True)
    with connection as cn:
        cn.execute("PRAGMA temp_store=MEMORY")
        cn.execute("PRAGMA query_only=ON")
        owner,ver,stamp,skipped=cn.execute("SELECT repo_root,revision,refreshed_at,skipped_reparse_points FROM catalog_state").fetchone()
        if os.path.normcase(os.path.abspath(owner))!=os.path.normcase(str(root)):
            raise ValueError("Stock SQLite root does not identify this checkout")
        if cn.execute("PRAGMA quick_check").fetchall()!=[("ok",)]:
            raise ValueError("SQLite quick_check failed")
        catalog=dict((p,(size,mtime,error)) for p,size,mtime,error in cn.execute("SELECT path,bytes,mtime,read_error FROM documents"))
        if set(catalog)!=set(file_inventory):raise ValueError("Stock catalog versus Git membership differs")
        if skipped:raise ValueError("Unexpected skipped reparse points")
        for path,stat in file_inventory.items():
            size,mtime,error=catalog[path]
            if error or size!=stat.st_size or mtime!=116444736000000000+stat.st_mtime_ns//100:
                raise ValueError("Catalog/physical bytes, timestamp or read status differ for "+path)
    requested=defaultdict(set)
    if prior:
        for path in get("diff","--name-only","--diff-filter=ACMRT","-z",prior,revision,"--","research").decode().split("\0"):
            if eligible_path(path):requested[path]
    if source_file is not None:
        with source_file.open(encoding="utf-8-sig",newline="") as source:
            for row in csv.DictReader(source,delimiter="\t"):
                if partial_only and row.get("native_complete")!="False":continue
                path=row[path_column]
                if path not in blobs:raise ValueError("Registered source absent from tree "+path)
                keys=requested[path]
                if id_column:
                    for token in re.split(r"[|;]\s*",row.get(id_column,"")):
                        token=token.strip()
                        if token:keys.add(token)
    stock=stock_module()
    client=stock.Client(root,out)
    try:
        actual=client.call("oracle_status",{})
        if actual["claims"]["revision"]!=revision or actual["catalog"]["indexed"]!=len(blobs) or actual["catalog"]["revision"]!=ver or actual["catalog"]["refreshed_at_utc"]!=stamp or actual["catalog"]["read_errors"]:
            raise ValueError("Stock MCP disagrees with closed default catalog or requested Git SHA")
        source_rows=[];indexed=defaultdict(set)
        for path,ids in sorted(requested.items()):
            raw=b"";offset=0;pages=0;cultural=None
            parts=[]
            while True:
                page=client.call("oracle_read_source",{"path":path,"offset":offset})
                if page["path"]!=path or page["offset"]!=offset:
                    raise ValueError("Wrong stock source page "+path)
                parts.append(page["text"].encode())
                pages+=1
                cultural=cultural or page.get("cultural")
                offset=page.get("next_offset")
                if offset is None:break
            raw=b"".join(parts)
            disk=(root/path).read_bytes()
            if disk==raw:
                equality="exact physical bytes"
            elif disk.replace(b"\r\n",b"\n")==raw.replace(b"\r\n",b"\n"):
                equality="line ending equivalence"
            else:raise ValueError("Native content differs from physical source "+path)
            if blobs[path] not in (blob_id(raw),blob_id(raw.replace(b"\r\n",b"\n"))):
                raise ValueError("Native content differs from requested Git blob "+path)
            ids=candidates(path,raw.decode("utf8"),ids)
            for key in ids:indexed[key].add(path)
            source_rows.append(dict(path=path,git_blob=blobs[path],physical_bytes=len(disk),native_bytes=len(raw),native_body_sha256=digest(raw),physical_sha256=digest(disk),physical_equivalence=equality,pages=pages,collection=(cultural or {}).get("collection",""),evidence_role=(cultural or {}).get("evidence_role",""),requested_identifiers="|".join(sorted(ids))))
        exact=[]
        keys=sorted(indexed)
        for offset in range(0,len(keys),80):
            batch=keys[offset:offset+80]
            reply=client.call("oracle_find_sources",{"identifiers":batch})
            if len(reply["results"])!=len(batch) or reply["revision"]!=ver:raise ValueError("Incomplete native exact-ID result")
            for key,native in zip(batch,reply["results"]):
                matched=[m["path"] for m in native["matches"]]
                for path in sorted(indexed[key]):
                    exact.append(dict(requested=key,normalized=native["identifier"],path=path,own_path_match=path in matched,total=len(matched),matched_paths="|".join(matched)))
        guard()
        last=client.call("oracle_status",{})
        if last["claims"]["revision"]!=revision or last["catalog"]["refreshed_at_utc"]!=stamp:raise ValueError("Review snapshot changed during verification")
        write_rows(out/"source-reads.tsv",source_rows,["path","git_blob","physical_bytes","native_bytes","native_body_sha256","physical_sha256","physical_equivalence","pages","collection","evidence_role","requested_identifiers"])
        write_rows(out/"identifier-results.tsv",exact,["requested","normalized","path","own_path_match","total","matched_paths"])
        result=dict(revision=revision,stock_entry=stock.ENTRY,stock_protocol=client.initialize["protocolVersion"],bound_to_actual_checkout=True,research_tree=get("rev-parse",revision+":research").decode().strip(),catalog_revision=ver,refreshed_at_utc=stamp,quick_check="ok",git_supported_paths=len(blobs),physical_supported_paths=len(file_inventory),catalog_documents=len(catalog),source_bytes=sum(v.st_size for v in file_inventory.values()),all_native_sizes_and_filetimes_match=True,skipped_reparse_points=skipped,native_source_reads=len(source_rows),complete_source_pages=sum(r["pages"] for r in source_rows),typed_identifiers=len(keys),identifier_path_pairs=len(exact),exact_identifier_path_pairs=sum(r["own_path_match"] for r in exact),native_requests=client.calls,read_table_sha256=digest((out/"source-reads.tsv").read_bytes()),identifier_table_sha256=digest((out/"identifier-results.tsv").read_bytes()),started=start,finished=datetime.now(timezone.utc).isoformat())
        (out/"verification.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
        print(json.dumps(result))
    finally:
        client.close()

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo",type=Path,required=True)
    parser.add_argument("--revision",required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--prior")
    parser.add_argument("--sources",type=Path)
    parser.add_argument("--path-column",default="path")
    parser.add_argument("--id-column")
    parser.add_argument("--partial-only",action="store_true")
    a=parser.parse_args()
    verify(a.repo,a.revision,a.out,a.prior,a.sources,a.path_column,a.id_column,a.partial_only)
