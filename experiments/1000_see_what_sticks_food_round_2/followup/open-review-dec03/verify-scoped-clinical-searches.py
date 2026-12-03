"""Verify a complete native scoped pair search and route genuinely new primary-study candidates."""
import collections
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys


PACKET=Path(__file__).resolve().parent
ROUND=PACKET.parent.parent
ROOT=ROUND.parent.parent
BASE="cfd091baea45e595f08a715b40ddd5591bdb0aac"


def read(path):
    opener=gzip.open if path.suffix==".gz" else open
    with opener(path,"rt",encoding="utf-8-sig",newline="") as f:
        yield from csv.DictReader(f,delimiter="\t")


def pattern(names):
    terms=[]
    for name in names:
        parts=re.findall(r"[a-z0-9]+",name.lower())
        if parts: terms.append(r"[^a-z0-9]+".join(map(re.escape,parts)))
    return re.compile(r"(?<![a-z0-9])(?:"+"|".join(terms)+r")(?![a-z0-9])",re.I)


def proposals():
    refs=collections.defaultdict(set)
    for row in read(PACKET/"oracle-subset-source-reads.tsv"):
        for i in row["linked_claims"].split("|"): refs[i].add(row["path"])
    f=ROOT/"build/round2-merged-dec03"
    staged=[f/"assessments-upserts.tsv",f/"proposed-scorecard-sources.tsv"]
    if not all(p.exists() for p in staged):
        staged=[ROUND/"followup/assessments.tsv",ROUND/"followup/scorecard-sources.tsv"]
    for p in staged:
        for row in read(p):
            refs[row["id"]].update(x.partition("#")[0].strip() for x in row["local_reference"].split("|"))
    return refs


def main():
    status=json.loads((PACKET/"oracle-scoped_pairs-status.json").read_text("utf-8-sig"))
    if status["claims"]["revision"]!=BASE or status["catalog"]["inventoried"]!=2118: raise ValueError("Wrong scoped selection")
    clinical={r["id"]:r for r in read(PACKET/"oracle-baseline.tsv")}
    source_tree={r["path"]:r["git_blob"] for r in read(PACKET/"oracle-subset-members.tsv")}
    pinned={(r["id"],r["path"]) for r in read(PACKET/"git-archive-candidates.tsv.gz")}
    refs=proposals()
    fields=["scope","source_kind","route","terms","expected_path"]
    key=lambda r: tuple(r[k] for k in fields)
    plan=list(read(PACKET/"oracle-scoped_pairs-query-plan.tsv"))
    searches=list(read(PACKET/"oracle-scoped_pairs-searches.tsv"))
    if [key(r) for r in plan]!=[key(r) for r in searches] or len({key(r) for r in plan})!=len(plan):
        raise ValueError("The ordered native query plan is incomplete")
    if any({r["scope"] for r in plan if r["source_kind"]==k}!=set(clinical) for k in ("source_text","all")):
        raise ValueError("Required pair routes incomplete")
    totals={key(r):int(r["total_paths"]) for r in searches}
    if any(r["total_paths"]!=r["retrieved_paths"] or int(r["catalog_revision"])!=status["catalog"]["revision"] for r in searches):
        raise ValueError("Incomplete native search or changed revision")
    ranks=collections.Counter()
    routes=collections.defaultdict(set)
    all_pairs=set()
    raw=ROOT/"build/round2-open-review/scoped_pairs-candidate-paths.tsv"
    packed=PACKET/"oracle-scoped_pairs-candidates.tsv.gz"
    with raw.open("rt",encoding="utf-8-sig",newline="") as f, packed.open("wb") as dest, gzip.GzipFile(filename="",fileobj=dest,mode="wb",mtime=0) as gz:
        with io.TextIOWrapper(gz,encoding="utf-8",newline="") as out:
            reader=csv.DictReader(f,delimiter="\t")
            w=csv.writer(out,delimiter="\t",lineterminator="\n")
            w.writerow([*reader.fieldnames,"pinned_claim_pair","already_assessed","git_blob"])
            for row in reader:
                i,p=row["scope"],row["path"];k=key(row);ranks[k]+=1
                if k not in totals or int(row["rank"])!=ranks[k] or p not in source_tree: raise ValueError("Unrecognized native ranked path")
                previous=(i,p) in pinned;cited=p in refs[i]
                w.writerow([*(row[c] for c in reader.fieldnames),int(previous),int(cited),source_tree[p]])
                if "/Source-Text/" in p and p.lower().endswith(".txt"):
                    all_pairs.add((i,p))
                    if not previous and not cited: routes[p,i].add(row["route"])
    if any(ranks[k]!=n for k,n in totals.items()):raise ValueError("Ranked path count differs from native total")
    food_terms=collections.defaultdict(set)
    for p,col in [(PACKET/"exposure-terms.tsv","discovery_terms"),(ROUND/"ingredients.tsv","aliases")]:
        for r in read(p):food_terms[r["ingredient"].casefold()].update([r["ingredient"],*(r.get(col) or "").split("|")])
    foods={k:pattern(values) for k,values in food_terms.items()}
    symptoms={r["symptom"]:pattern([r["symptom"],*r["aliases"].split("|")]) for r in read(ROUND/"symptoms.tsv")}
    pd=pattern(["Parkinson disease","Parkinson's disease","Parkinsons disease","Parkinsonism","Parkinsonian","shaking palsy","Parkinson patients"])
    candidates=collections.defaultdict(list)
    for p,i in routes:candidates[p].append(i)
    reader=subprocess.Popen(["git","-C",str(ROOT),"cat-file","--batch"],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    columns=["group","id","ingredient","preparation","symptom","path","git_blob","native_retrieval_routes",
             "exposure_in_title_or_filename","endpoint_in_title_or_filename","parkinsonism_in_title_or_filename",
             "exposure_phrase_present_in_text","endpoint_phrase_present_in_text","nearby_exposure_endpoint","priority","pmid","doi","bibliographic_title"]
    signals=collections.Counter()
    group_counts=collections.Counter()
    lead=PACKET/"oracle-scoped_pairs-study-leads.tsv"
    allrows=PACKET/"oracle-scoped_pairs-additional-source-text.tsv.gz"
    with lead.open("w",encoding="utf-8",newline="") as limited, allrows.open("wb") as dest, gzip.GzipFile(filename="",fileobj=dest,mode="wb",mtime=0) as gz:
        with io.TextIOWrapper(gz,encoding="utf-8",newline="") as full:
            wa=csv.writer(full,delimiter="\t",lineterminator="\n");wh=csv.writer(limited,delimiter="\t",lineterminator="\n")
            wa.writerow(columns);wh.writerow(columns)
            for path,ids in sorted(candidates.items()):
                oid=source_tree[path]
                reader.stdin.write((oid+"\n").encode());reader.stdin.flush()
                header=reader.stdout.readline().decode().split()
                if len(header)!=3 or header[:2]!=[oid,"blob"]:raise ValueError("Git blob not found")
                n=int(header[2]);data=reader.stdout.read(n)
                if len(data)!=n or reader.stdout.read(1)!=b"\n":raise ValueError("Incomplete source blob")
                body=data.decode("utf-8-sig",errors="strict")
                head=body[:8192]
                metadata=dict((k.lower()," ".join(v.split())) for k,v in re.findall(r"(?im)^(Title|PMID|DOI)\s*:\s*([^\r\n]+)",head))
                title=metadata.get("title","")
                biblio=title+" "+Path(path).stem
                pd_title=bool(pd.search(biblio))
                for i in sorted(ids):
                    c=clinical[i];food=foods[c["ingredient"].casefold()];sym=symptoms[c["symptom"]]
                    f_title=bool(food.search(biblio));s_title=bool(sym.search(biblio))
                    f_body=bool(food.search(body));s_body=bool(sym.search(body))
                    nearby=any(sym.search(body[max(0,m.start()-160):m.end()+160]) for m in food.finditer(body)) if s_body else False
                    if f_title and s_title: flag="exposure and outcome in bibliographic metadata"
                    elif f_title and pd_title and s_body: flag="food and Parkinsonism study with named endpoint in source"
                    elif pd_title and nearby: flag="Parkinsonism study with nearby food and endpoint"
                    elif f_title and nearby: flag="food-specific study with nearby outcome for comparison review"
                    else: flag="broad FTS match without a study-specific exposure/outcome signal"
                    sector="A" if int(i)<=193 else "B" if int(i)<=399 else "C" if int(i)<=612 else "D" if int(i)<=828 else "E"
                    row=[sector,i,c["ingredient"],c["preparation"],c["symptom"],path,oid,"|".join(sorted(routes[path,i])),int(f_title),int(s_title),int(pd_title),int(f_body),int(s_body),int(nearby),flag,metadata.get("pmid",""),metadata.get("doi",""),title]
                    wa.writerow(row);signals[flag]+=1
                    if not flag.startswith("broad "):wh.writerow(row);group_counts[sector]+=1
    reader.stdin.close()
    if reader.wait():raise ValueError("Git source reader failed")
    summary=dict(baseline=BASE,scoped_catalog_revision=status["catalog"]["revision"],scope_paths=len(source_tree),
        eligible_claims=len(clinical),native_queries=len(plan),ranked_paths=sum(ranks.values()),distinct_native_clinical_pairs=len(all_pairs),
        already_pin_matched=sum((i,p) in pinned for i,p in all_pairs),otherwise_already_assessed=sum((i,p) not in pinned and p in refs[i] for i,p in all_pairs),
        additional_uncited_pairs=len(routes),additional_uncited_source_paths=len(candidates),screening_signals=signals,priority_group_counts=group_counts,
        ranked_sha256=hashlib.sha256(packed.read_bytes()).hexdigest(),triage_sha256=hashlib.sha256(allrows.read_bytes()).hexdigest())
    if summary["distinct_native_clinical_pairs"]!=summary["already_pin_matched"]+summary["otherwise_already_assessed"]+len(routes):raise ValueError("Distinct pair classifications do not reconcile")
    (PACKET/"oracle-scoped_pairs-verification.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(summary))


if __name__=="__main__":
    main()
