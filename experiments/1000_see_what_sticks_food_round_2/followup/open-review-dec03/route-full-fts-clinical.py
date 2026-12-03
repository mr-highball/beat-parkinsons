"""Route full-corpus clinical leads after the pinned, cited and scoped reviews."""
import collections
import csv
import gzip
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

def rows(path):
    source=gzip.open if path.suffix==".gz" else open
    with source(path,"rt",encoding="utf-8-sig",newline="") as handle:
        yield from csv.DictReader(handle,delimiter="\t")

def cue_labels(text,pattern):
    return "|".join(name for name,regex in pattern if re.search(regex,text,re.I))

EXPOSURE=[("comparator/control",r"\bcompar(?:ator|ed|ison)|\bcontrol"),("random allocation",r"\brandomi[sz]"),("placebo",r"\bplacebo"),("usual diet or intake",r"\b(?:usual|habitual|dietary)\s+(?:diet|intake|consumption|pattern)"),("dietary replacement",r"\b(?:substitut|replac|isocaloric)"),("food frequency",r"\bfood.frequency|\bFFQ\b"),("multiple foods",r"\bmixture|\bcombination|\bmulticomponent"),("food or dose assigned",r"\b(?:fed|dose[ds]?|administer|consum|intake|meals?|servings?)"),("trial arm",r"\b(?:arm|groups?)\b")]
MEASURE=[("measured or assessed",r"\b(?:measur|assess|evaluat)"),("change or between-group test",r"\b(?:compar|difference|significan|increase|decrease|unchanged)"),("score or scale",r"\b(?:scores?|scales?|ratings?|UPDRS)\b"),("patient report or questionnaire",r"\b(?:self.report|patient.report|questionnaire|interview)"),("frequency/rate",r"\b(?:frequency|incidence|rates?)\b")]
def source_locator(body,title,path,r):
    lines=body[:22000]
    for key in ("Public URL","Primary URL","Article URL","Source URL","Publisher URL","URL","Permalink","Source locator"):
        m=re.search(r"(?im)^"+key+r"\s*:\s*(https?://\S+)",lines)
        if m:return m[1].strip(").,;>")
    doi=re.search(r"10\.\d{4,9}/[^\s|]+",r["doi"] or "",re.I)
    if doi:return "https://doi.org/"+doi[0].rstrip(".,;")
    pmid=re.search(r"\d{5,9}",r["pmid"] or "")
    if pmid:return "https://pubmed.ncbi.nlm.nih.gov/"+pmid[0]+"/"
    pmc=re.search(r"PMC\d{4,10}",path,re.I)
    if pmc:return "https://pmc.ncbi.nlm.nih.gov/articles/"+pmc[0].upper()+"/"
    return ""

def main(packet):
    root=packet.parent.parent.parent.parent
    results=collections.defaultdict(list)
    canonical={r["id"]:r for r in rows(packet/"oracle-baseline.tsv")}
    priority={(r["id"],r["path"],r["git_blob"]) for r in rows(packet/"oracle-refresh-primary-screen-queue.tsv")}
    statuses=collections.Counter();npairs=0
    for r in rows(packet/"oracle-refresh-secondary-triage.tsv.gz"):
        npairs+=1
        k=(r["id"],r["path"],r["git_blob"])
        reasons=[]
        if k in priority:reasons.append("food or comparator and measured endpoint in the study body")
        if r["food_in_bibliographic_metadata"]=="1":reasons.append("food or derivative named in bibliographic title or filename")
        if r["disease_in_bibliographic_metadata"]=="1" and int(r["exposure_offset"])>=0 and int(r["endpoint_offset"])>=0:
            reasons.append("Parkinsonism-titled source with food and endpoint occurrences")
        if not reasons:
            statuses[r["route"]]+=1
            continue
        results[r["path"],r["git_blob"]].append((r,"|".join(reasons)))
    plan=collections.defaultdict(set)
    for r in rows(packet/"oracle-refresh-additional-clinical-leads.tsv"):
        plan[r["id"],r["path"]].update(r["retrieval_routes"].split("|"))
    fields=["group","id","ingredient","frozen_preparation","frozen_symptom","path","git_blob","public_locator","pmid","doi","study_title","priority_reason","native_routes","body_exposure_offset","body_endpoint_offset","near_exposure_design_cues","near_endpoint_measure_cues","bibliographic_food","bibliographic_endpoint","bibliographic_parkinsonism"]
    output=[]
    proc=subprocess.Popen(["git","-C",str(root),"cat-file","--batch"],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    for (path,oid),items in sorted(results.items()):
        proc.stdin.write((oid+"\n").encode());proc.stdin.flush();header=proc.stdout.readline().decode().split()
        if len(header)!=3 or header[:2]!=[oid,"blob"]:raise ValueError("Unknown Git blob "+oid)
        n=int(header[2]);raw=proc.stdout.read(n)
        if len(raw)!=n or proc.stdout.read(1)!=b"\n" or hashlib.sha1(b"blob "+str(n).encode()+b"\0"+raw).hexdigest()!=oid:raise ValueError("Git bytes differ "+path)
        body=raw.decode("utf-8-sig")
        for r,why in items:
            i=r["id"];f=int(r["exposure_offset"]);e=int(r["endpoint_offset"])
            fpart=body[max(f-230,0):f+230] if f>=0 else ""
            epart=body[max(e-230,0):e+230] if e>=0 else ""
            title=r["title"] or Path(path).stem
            output.append(dict(zip(fields,[r["group"],i,r["ingredient"],canonical[i]["preparation"],r["symptom"],path,oid,source_locator(body,title,path,r),r["pmid"],r["doi"],title,why,"|".join(sorted(plan[i,path])),f,e,cue_labels(fpart,EXPOSURE),cue_labels(epart,MEASURE),r["food_in_bibliographic_metadata"],r["endpoint_in_bibliographic_metadata"],r["disease_in_bibliographic_metadata"]])))
    proc.stdin.close()
    if proc.wait():raise ValueError("Git reader failed")
    output.sort(key=lambda r:(r["group"],r["id"],r["path"]))
    out=packet/"oracle-full-fts-group-queue.tsv"
    with out.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields,delimiter="\t",lineterminator="\n");w.writeheader();w.writerows(output)
    if len({(r["id"],r["path"],r["git_blob"]) for r in output})!=len(output):raise ValueError("Duplicate queue key")
    summary=dict(clinical_pairs_after_pinned_cited_scoped_exclusions=npairs,body_priority_pairs=len(priority),union_queue_pairs=len(output),independent_bibliographic_additions=len(output)-len(priority),distinct_source_paths=len(results),distinct_eligible_claims=len({r["id"] for r in output}),group_pairs=dict(collections.Counter(r["group"] for r in output)),unrouted_screen_categories=dict(statuses),queue_sha256=hashlib.sha256(out.read_bytes()).hexdigest())
    if sum(statuses.values())+len(output)!=npairs:raise ValueError("Incomplete union")
    (packet/"oracle-full-fts-group-queue.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(summary))
if __name__=="__main__":main(Path(sys.argv[1]))

