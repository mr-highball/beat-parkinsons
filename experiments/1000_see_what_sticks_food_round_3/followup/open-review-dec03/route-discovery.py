"""Route distinct Europe PMC title records to their assigned claim reviewers."""
import csv
from collections import defaultdict
from pathlib import Path

PACKET=Path(__file__).resolve().parent
ROOT=PACKET.parents[3]
OUT=ROOT/"build/round3-discovery-screen"

def read(name):
    with (PACKET/name).open(encoding="utf-8-sig",newline="") as src:
        return list(csv.DictReader(src,delimiter="\t"))

def dump(name,header,rows):
    path=OUT/name
    temp=path.with_suffix(".tmp")
    with temp.open("w",encoding="utf-8",newline="") as f:
        w=csv.writer(f,delimiter="\t",lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
    temp.replace(path)

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    plan={r["key"]:r for r in read("europepmc-plan.tsv")}
    rmap={r["source"]+":"+r["record"]:r for r in read("europepmc-records.tsv")}
    routes=defaultdict(lambda:defaultdict(list))
    for hit in read("europepmc-hit-map.tsv"):
        q=plan[hit["key"]]
        if hit["id"]!=q["id"] or hit["provider_record"] not in rmap:
            raise ValueError("Unresolved search record")
        routes[q["group"]][hit["provider_record"]].append(q)
    header=["record_key","pmid","pmcid","doi","first_public_date","title","ingredients","claim_ids","search_keys","symptoms"]
    count={}
    for group in "abcde":
        rows=[]
        for key,queries in sorted(routes[group].items()):
            doc=rmap[key]
            def joined(name):
                return "|".join(sorted({q[name] for q in queries}))
            rows.append([key,*[doc[k] for k in header[1:6]],joined("ingredient"),joined("id"),joined("key"),joined("symptom")])
        dump(group+".tsv",header,rows)
        count[group]=len(rows)
    receipts=read("europepmc-searches.tsv")
    print(len(receipts),"query receipts;",len(rmap),"distinct records; group records",count)

if __name__=="__main__":
    main()
