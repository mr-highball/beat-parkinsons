"""Check committed source fingerprints, new local links and new clinical source references."""
import argparse
import csv
import hashlib
import io
import json
import os
import re
import subprocess
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

PACKET = Path(__file__).resolve().parent
ROUND = PACKET.parents[1]
ROOT = ROUND.parents[1]
BASE = "b5f30272582763c91365d45b4f356f9f53dd67b2"

def git(*args, data=None):
    return subprocess.check_output(["git","-c","core.quotepath=false",*args],cwd=ROOT,input=data)

def blobs(ref,paths):
    if not paths:
        return {}
    stream=io.BytesIO(git("cat-file","--batch",data=("\n".join(ref+":"+s for s in paths)+"\n").encode()))
    result={}
    for s in paths:
        header=stream.readline().split()
        if len(header)!=3 or header[1]!=b"blob":
            raise ValueError("Missing source blob "+s)
        result[s]=(header[0].decode(),stream.read(int(header[2])))
        if stream.read(1)!=b"\n":
            raise ValueError("Invalid Git framing")
    if stream.read():
        raise ValueError("Unexpected Git blob output")
    return result

def read(data):
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig")),delimiter="\t",quoting=csv.QUOTE_NONE))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def mdlinks(data):
    text=re.sub(r"(?ms)^\x60{3}.*?^\x60{3}[^\n]*","",data.decode("utf-8-sig"))
    pattern=r"\[[^\]\n]*\]\((<[^>\n]+>|[^)\s]+)\)"
    return {m.group(1).strip("<>") for m in re.finditer(pattern,text)}

def run(ref,out,git_only):
    ref=git("rev-parse","--verify",ref+"^{commit}").decode().strip()
    members=set(git("ls-tree","-r","--name-only",ref).decode().splitlines())
    before=set(git("ls-tree","-r","--name-only",BASE).decode().splitlines())
    r=ROUND.relative_to(ROOT).as_posix()
    p=PACKET.relative_to(ROOT).as_posix()
    names=[p+"/source-records.tsv",r+"/verdicts.tsv",r+"/followup/scorecard-sources.tsv",r+"/followup/assessments.tsv"]
    meta=blobs(ref,names)
    records=read(meta[names[0]][1])
    paths=[x["local_reference"] for x in records]
    if len(paths)!=len(set(paths)):
        raise ValueError("Duplicate sources in register")
    material=blobs(ref,paths)
    fingerprints=[]
    for row in records:
        path=row["local_reference"]
        oid,content=material[path]
        actual=sha(content)
        physical=content if git_only else (ROOT/path).read_bytes()
        alternate=sha(content.replace(b"\r\n",b"\n").replace(b"\n",b"\r\n"))
        if row["file_sha256"] not in {actual,alternate} or (physical!=content and physical.replace(b"\r\n",b"\n")!=content):
            raise ValueError("Source/checksum mismatch: "+path)
        fingerprints.append(dict(local_reference=path,operation=row["operation"],git_blob=oid,git_sha256=actual,git_bytes=len(content),
            recorded_sha256=row["file_sha256"],physical_eol_variation="not checked" if git_only else ("yes" if content!=physical else "no")))
    changes=git("diff","--name-only","--diff-filter=AM",BASE,ref).decode().splitlines()
    docs=[f for f in changes if f.lower().endswith(".md")]
    prior=blobs(BASE,[f for f in docs if f in before])
    nlinks=0
    for f,(_,content) in blobs(ref,docs).items():
        for href in sorted(mdlinks(content)-(mdlinks(prior[f][1]) if f in prior else set())):
            url=urlsplit(href)
            if url.scheme or url.netloc or not url.path:
                continue
            link=PurePosixPath(f).parent/unquote(url.path)
            target=os.path.normpath(str(link)).replace("\\","/")
            if target not in members and not any(v.startswith(target.rstrip("/")+"/") for v in members):
                raise ValueError(f"Missing new local link in {f}: {href}")
            nlinks+=1
    baseline=blobs(BASE,names[1:])
    references=0
    for table in names[1:]:
        field="local_references" if table.endswith("/verdicts.tsv") else "local_reference"
        def refs(data):
            return {(v["id"],t) for v in read(data) for t in v[field].split("|") if t}
        for ident,s in refs(meta[table][1])-refs(baseline[table][1]):
            if s.split("#",1)[0].strip() not in members:
                raise ValueError(f"Missing new claim reference {ident}: {s}")
            references+=1
    if out:
        out.mkdir(parents=True,exist_ok=True)
        with (out/"source-fingerprints.tsv").open("w",encoding="utf-8",newline="") as f:
            w=csv.DictWriter(f,fieldnames=list(fingerprints[0]),delimiter="\t",lineterminator="\n")
            w.writeheader()
            w.writerows(fingerprints)
    print(json.dumps(dict(revision=ref,changed_chronological_sources=len(fingerprints),added_local_links_verified=nlinks,
        changed_markdown_files=len(docs),new_claim_reference_links_verified=references,
        source_byte_matches=sum(v["git_sha256"]==v["recorded_sha256"] for v in fingerprints),
        physical_eol_variations=sum(v["physical_eol_variation"]=="yes" for v in fingerprints)),indent=2))

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision",nargs="?",default="HEAD")
    parser.add_argument("--output",type=Path)
    parser.add_argument("--git-only",action="store_true",help="Verify the stored revision without checking a mutable worktree.")
    args=parser.parse_args()
    run(args.revision,args.output,args.git_only)
