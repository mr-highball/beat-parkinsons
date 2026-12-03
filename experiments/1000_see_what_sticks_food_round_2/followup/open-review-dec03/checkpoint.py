"""Build a claim-keyed December queue from the baseline joins and reviewers' individual dispositions.

With --final, require dispositions for the entire baseline and compare them to the
worktree's native verdict and scorecard tables. With --statuses, also stage a new
research-status table under ignored build/ using per-claim gaps and dated receipts.
"""
import argparse
from collections import Counter
import csv
import io
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve().parent
ROUND=HERE.parent.parent
ROOT=ROUND.parent.parent
BASE="cfd091baea45e595f08a715b40ddd5591bdb0aac"

def read(data):
    reader=csv.DictReader(io.StringIO(data.decode("utf-8-sig")),delimiter="\t",quoting=csv.QUOTE_NONE)
    rows=list(reader)
    if any(None in r or None in r.values() for r in rows):raise ValueError("Malformed TSV")
    return rows
def table(path):
    return read(path.read_bytes())
def by(rows,field="id"):
    result={r[field]:r for r in rows}
    if len(result)!=len(rows):raise ValueError("Duplicate "+field)
    return result
def saved(path,rows):
    temp=path.with_suffix(".tmp")
    with temp.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),delimiter="\t",lineterminator="\n",quoting=csv.QUOTE_NONE,quotechar=None)
        w.writeheader()
        w.writerows(rows)
    temp.replace(path)
def first(record,*keys):
    return next((record[k] for k in keys if record.get(k)), "")
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--final", action="store_true")
    parser.add_argument("--statuses", action="store_true")
    args=parser.parse_args()
    if args.statuses and not args.final:raise ValueError("--statuses requires --final")
    queue=table(HERE/"baseline.tsv")
    eligible=by(queue)
    cards=by(table(ROUND/"followup/scorecards.tsv"))
    verdicts=by(table(ROUND/"verdicts.tsv"))
    status_path=ROUND/"followup/research-status.tsv"
    prior=by(read(subprocess.check_output(["git","show",BASE+":"+status_path.relative_to(ROOT).as_posix()],cwd=ROOT)))
    details={}
    statuses={}
    record_paths={}
    for cohort,fname in [("a",None),("b","research-status.tsv"),("c","research-status-replace.tsv"),("d",None),("e","research-status-updates.tsv")]:
        folder=HERE/cohort
        file=folder/"dispositions.tsv"
        if not file.exists():continue
        if fname and (folder/fname).exists():statuses.update(by(table(folder/fname)))
        e_verdicts = {}
        if cohort=="e" and (folder/"verdict-updates.tsv").exists():
            e_verdicts=by(table(folder/"verdict-updates.tsv"))
        dispositions=by(table(file))
        if cohort=="c":
            extra=by(table(folder/"full-native-addendum/dispositions-replace.tsv"))
            if set(extra)-set(dispositions):raise ValueError("A later disposition lacks its baseline")
            dispositions.update(extra)
            statuses.update(by(table(folder/"full-native-addendum/research-status-replace.tsv")))
        for r in dispositions.values():
            ident=r["id"]
            if ident in details or ident not in eligible:raise ValueError("Invalid disposition key "+ident)
            for field in ["ingredient","preparation","symptom"]:
                if r[field]!=eligible[ident][field]:raise ValueError((ident,field))
            frozen_dir=first(r,"direction","frozen_direction","hypothesis_direction")
            if frozen_dir and frozen_dir!=eligible[ident]["direction"]:raise ValueError(ident+" direction")
            stage=first(r,"disposition","dec03_disposition")
            if stage in {"baseline_verified","queued",""} or "pending" in stage.lower():continue
            reason=first(r,"reason","judgment","new_evidence_or_limit","rationale","dec03_evidence")
            proposal=first(r,"provisional_verdict","proposed_verdict","final_verdict")
            if cohort=="e":
                proposal=e_verdicts.get(ident,{}).get("verdict","Unknown")
            if not reason or proposal not in {"Maybe True","Maybe False","Unknown","True","False"}:
                raise ValueError(f"Incomplete {cohort} disposition for {ident}, {proposal!r}")
            record_paths[ident]=(cohort+"/full-native-addendum/dispositions-replace.tsv" if cohort=="c" and ident in extra else cohort+"/dispositions.tsv")
            details[ident]=(cohort,reason,proposal,first(r,"remaining_gap") or statuses.get(ident,{}).get("open_gaps","") or eligible[ident]["baseline_gap"])
    prs={x["ingredient"]:x["key"] for x in table(HERE/"pubmed-queries.tsv")}
    regs={x["ingredient"]:x["key"] for x in table(HERE/"registry-queries.tsv")}
    ep_file=HERE/"epmc-queries.tsv"
    ep={x["eligible_ids"]:x for x in table(ep_file)} if ep_file.exists() else {}
    if args.statuses and set(ep)!=set(eligible):
        raise ValueError("Final research-status staging needs an attempted supplemental search for each eligible ID")
    retry_file=HERE/"epmc-retries.tsv"
    retries={x["eligible_ids"]:x for x in table(retry_file)} if retry_file.exists() else {}
    cultural_file=HERE/"native-cultural-screen-index.tsv"
    cultural=Counter(r["ingredient"].casefold() for r in table(cultural_file)) if cultural_file.is_file() else Counter()
    clinical_file=HERE/"oracle-scoped_pairs-searches.tsv"
    clinical=Counter(r["scope"] for r in table(clinical_file)) if clinical_file.is_file() else Counter()
    if args.final and (set(clinical)!=set(eligible) or not cultural_file.is_file()):
        raise ValueError("Final queue requires a screened native cultural index and completed clinical search for every claim")
    full_file=HERE/"oracle-refresh-per-claim.tsv"
    full=by(table(full_file)) if full_file.is_file() else {}
    full_screen=HERE/"full-fts-screen-index.tsv"
    routed=Counter(r["id"] for r in table(full_screen)) if full_screen.is_file() else Counter()
    if args.final and (set(full)!=set(eligible) or not full_screen.is_file()):
        raise ValueError("Final queue requires the full native catalog receipts and all routed source decisions")
    summary=[]
    for base in queue:
        ident=base["id"]
        ingr=base["ingredient"]
        reviewed=ident in details
        if args.final and not reviewed:raise ValueError("Missing reviewed disposition "+ident)
        cohort,reason,proposal,gap=details.get(ident,("","","",""))
        if args.final and proposal!=verdicts[ident]["verdict"]:
            raise ValueError(f"Submitted decision differs from native ledger {ident}: {proposal}")
        scope=ep.get(ident,{})
        first_status=scope.get("status","pending")
        retry_status=retries.get(ident,{}).get("status","")
        final_status=("retrieved after retry" if first_status!="retrieved" and retry_status=="retrieved" else first_status)
        archive=full.get(ident,{})
        if archive and any(archive[f]!=base[f] for f in ("ingredient","symptom","preparation")):
            raise ValueError("Final native search uses a different frozen claim "+ident)
        summary.append(dict(id=ident,ingredient=ingr,preparation=base["preparation"],symptom=base["symptom"],
            frozen_direction=base["direction"],baseline_verdict=base["baseline_verdict"],baseline_tier=base["baseline_tier"],
            baseline_status=base["baseline_status"],december_disposition="reviewed" if reviewed else "pending",
            proposed_verdict=proposal,canonical_verdict=verdicts[ident]["verdict"],canonical_tier=cards[ident]["tier"],
            canonical_symptom_effect=cards[ident]["symptom_effect"],disposition_detail=reason,open_gap=gap,
            per_claim_record=(record_paths[ident]+" row "+ident) if reviewed else "",
            oracle_receipt="oracle-baseline.tsv row "+ident,pubmed_query=prs[ingr],registry_query=regs[ingr],
            scoped_clinical_receipt="oracle-scoped_pairs-searches.tsv scope "+ident if clinical[ident] else "",
            scoped_clinical_queries=clinical[ident],
            scoped_cultural_receipt="oracle-subset-searches.tsv scope "+ingr if cultural_file.is_file() else "",
            cultural_pair_screen="native-cultural-screen-index.tsv ingredient "+ingr if cultural_file.is_file() else "",
            screened_cultural_paths=cultural[ingr.casefold()],
            full_archive_receipt="oracle-refresh-per-claim.tsv row "+ident if archive else "",
            full_archive_queries=archive.get("native_fts_queries",""),
            full_archive_distinct_source_text=archive.get("distinct_source_text_paths",""),
            full_archive_additional_paths=archive.get("additional_source_text_paths_after_prior_reviews",""),
            full_archive_primary_screen="full-fts-screen-index.tsv id "+ident if routed[ident] else "",
            full_archive_primary_pairs=routed[ident] if full_screen.is_file() else "",
            europe_pmc_query=scope.get("key","EP-"+ident),europe_pmc_initial_status=first_status,europe_pmc_retry_status=retry_status,europe_pmc_status=final_status))
        if args.statuses:
            status=prior[ident].copy()
            status["last_checked_utc"]="2026-12-03"
            # Preserve the historical sweep and identify the dated new evidence for this ID.
            status["search_basis"] += (" | December 3 review, followup/open-review-dec03/dispositions.tsv row "+ident+
                "; Oracle claim and scorecard, "+prs[ingr]+", "+regs[ingr]+", "+record_paths[ident]+". "+
                "Supplemental Europe PMC "+final_status+". Scoped native clinical searches "+str(clinical[ident])+
                ", cultural food/source pairs screened "+str(cultural[ingr.casefold()])+
                ". Full reviewed catalog, "+archive["native_fts_queries"]+" claim searches and "+str(routed[ident])+
                " additional prioritized study comparisons, see the dated full-archive receipts.")
            status["open_gaps"]=gap
            prior[ident]=status
    saved(HERE/"dispositions.tsv",summary)
    if args.statuses:
        dest=ROOT/"build/round2-merged-dec03"
        dest.mkdir(exist_ok=True,parents=True)
        saved(dest/"research-status.tsv",[prior[k] for k in sorted(prior)])
    print("Baseline",len(queue),"reviewed",len(details),"remaining",len(queue)-len(details))
if __name__=="__main__":main()
