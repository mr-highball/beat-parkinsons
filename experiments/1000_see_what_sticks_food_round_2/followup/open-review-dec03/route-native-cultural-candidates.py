"""Route native cultural search paths and link prior pair searches and evidence assessments."""
import collections
import csv
import gzip
import json
import re
from pathlib import Path

PACKET=Path(__file__).resolve().parent
REVIEW=PACKET.parent.parent.parent.parent


def rows(path):
    opener=gzip.open if path.suffix==".gz" else open
    with opener(path,"rt",encoding="utf-8-sig",newline="") as stream:
        yield from csv.DictReader(stream,delimiter="\t")


def group(i):
    n=int(i)
    return "A" if n<=193 else "B" if n<=399 else "C" if n<=612 else "D" if n<=828 else "E"


def main():
    claim={r["id"]:r for r in rows(PACKET/"oracle-baseline.tsv")}
    group_food={r["ingredient"].casefold():group(i) for i,r in claim.items()}
    member={r["path"]:r for r in rows(PACKET/"oracle-subset-members.tsv")}
    jobs=collections.defaultdict(list)
    for r in rows(PACKET/"oracle-subset-candidates.tsv.gz"):
        jobs[r["scope"].casefold(),r["path"]].append(r)
    earlier=collections.defaultdict(set)
    for r in rows(PACKET/"git-archive-candidates.tsv.gz"):
        if "/Cultural-and-Experiential/" in r["path"]:
            earlier[claim[r["id"]]["ingredient"].casefold(),r["path"]].add(r["id"])
    cited=collections.defaultdict(set)
    for r in rows(PACKET/"oracle-subset-source-reads.tsv"):
        for i in r["linked_claims"].split("|"):
            if i in claim:
                cited[claim[i]["ingredient"].casefold(),r["path"]].add(i)
    sibling=collections.defaultdict(set)
    for r in rows(PACKET/"oracle-other-claim-assessments.tsv"):
        for locator in r["local_reference"].split("|"):
            sibling[r["ingredient"].casefold(),locator.partition("#")[0].strip()].add("R"+r["round"]+":"+r["id"])
    proposed=collections.defaultdict(set)
    merged=REVIEW/"build/round2-merged-dec03"
    checkpoint="corrected consolidated review proposal"
    canonical=PACKET.parent
    if (merged/"proposed-scorecard-sources.tsv").is_file() and (merged/"assessments-upserts.tsv").is_file():
        sources=[merged/"proposed-scorecard-sources.tsv",merged/"assessments-upserts.tsv"]
    else:
        checkpoint="materialized canonical family and assessment tables"
        sources=[canonical/"scorecard-sources.tsv",canonical/"assessments.tsv"]
    for file in sources:
        for r in rows(file):
            i=r["id"]
            if i not in claim:
                continue
            for locator in r["local_reference"].split("|"):
                proposed[claim[i]["ingredient"].casefold(),locator.partition("#")[0].strip()].add(i)
    screen=collections.defaultdict(set)
    for sector in "abcde":
        for file in (PACKET/sector).glob("*.tsv"):
            if file.name in {"archive-source-screen.tsv","archive-proximity-screen.tsv","archive-title-screen.tsv",
                             "archive-source-rechecks.tsv","archive-leads.tsv","culture-fixture-sources.tsv"}:
                for r in rows(file):
                    for col,value in r.items():
                        if value and isinstance(value,str) and "/Cultural-and-Experiential/" in value:
                            for path in re.findall(r"research/[^|\t\r\n#]+?\.txt",value):
                                record_ids=sorted({s for k,v in r.items() if k and re.search(r"id|claim",k,re.I) and isinstance(v,str) for s in re.findall(r"(?<!\d)\d{4}(?!\d)",v) if s in claim})
                                if record_ids:
                                    for i in record_ids: screen[claim[i]["ingredient"].casefold(),path].add(sector+"/"+file.name+"#"+i)
                                else: screen["",path].add(sector+"/"+file.name)
    out=[]
    for k,hits in sorted(jobs.items()):
        food,path=k
        terms=sorted({r["terms"] for r in hits})
        kinds=sorted({r["source_kind"] for r in hits})
        note=member[path]
        if note["cultural_text"]!="1": raise ValueError("Native cultural result outside pinned cultural text set")
        out.append(dict(group=group_food[food],ingredient=hits[0]["scope"],path=path,git_blob=note["git_blob"],
                        native_collection=path.split("/Cultural-and-Experiential/")[1].split("/")[0],
                        native_filters="|".join(kinds),matched_native_terms="|".join(terms),ranked_native_appearances=len(hits),
                        best_native_rank=min(int(r["rank"]) for r in hits),pinned_pair_candidate_ids="|".join(sorted(earlier[k])),
                        previously_cited_eligible_ids="|".join(sorted(cited[k])),other_assessed_claims="|".join(sorted(sibling[k])),
                        reviewed_reference_ids="|".join(sorted(proposed[k])),reviewed_reference_basis=checkpoint,
                        prior_screen_records="|".join(sorted(screen[k]|screen["",path])),
                        native_scope_for_review="existing claim-specific lexical candidate" if earlier[k] else "additional broad food/path result",
                        catalog_revision=1,source_git_revision="cfd091baea45e595f08a715b40ddd5591bdb0aac"))
    out.sort(key=lambda r:(r["group"],r["ingredient"].casefold(),r["path"]))
    with (PACKET/"oracle-subset-cultural-candidate-queue.tsv").open("w",encoding="utf-8",newline="") as stream:
        w=csv.DictWriter(stream,fieldnames=list(out[0]),delimiter="\t",lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    if len(out)!=272 or sum(bool(r["pinned_pair_candidate_ids"]) for r in out)!=53:raise ValueError("Native job count changed")
    print(json.dumps({sector:dict(rows=sum(r["group"]==sector for r in out),broad=sum(r["group"]==sector and not r["pinned_pair_candidate_ids"] for r in out)) for sector in "ABCDE"}))


if __name__=="__main__":
    main()
