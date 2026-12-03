"""Map dated source records to exact Round 2 assessment rows, preserving companion-only scientific references."""
import csv
from collections import defaultdict
from pathlib import Path
import re

PACKET=Path(__file__).resolve().parent
ROUND=PACKET.parent.parent
def read(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f,delimiter="\t",quoting=csv.QUOTE_NONE))
def references(value):
    return {entry.split("#",1)[0] for entry in value.split("|") if entry}
def joined(values):
    return "|".join(sorted(values))
def main():
    notes=read(PACKET/"source-provenance-audit.tsv")
    statuses={r["id"] for r in read(PACKET/"baseline.tsv")}
    assessments=read(ROUND/"followup/assessments.tsv")
    families=read(ROUND/"followup/scorecard-sources.tsv")
    relevant=defaultdict(set)
    scored=defaultdict(set)
    signed=defaultdict(set)
    for row in assessments:
        for path in references(row["local_reference"]):
            relevant[path].add(row["id"])
    for row in families:
        for path in references(row["local_reference"]):
            scored[path].add(row["id"])
            if row["claim_effect"] in {"eases","worsens"}:
                signed[path].add(row["id"])
    result=[]
    for note in sorted(notes,key=lambda row:row["local_reference"]):
        path=note["local_reference"]
        companions=set()
        audit_basis="Primary local reference on a claim-study or source-family row"
        if not relevant[path] and not scored[path]:
            if not path.endswith("2024-PMID38790850-Cardenas-Toro-Annatto-Seed-Tocols.txt"):
                raise ValueError("New unlinked source requires an individual review: "+path)
            # This composition experiment is cited in the Yong assessment text as a distinct chemical measurement.
            for row in assessments:
                if re.search(r"(?<!\d)38790850(?!\d)"," ".join(row.values())):
                    companions.add(row["id"])
            if companions!={"0180","0193"}:
                raise ValueError("Annatto chemical identity citations differ")
            audit_basis="PMID 38790850 in the Yong assessment narrative supports constituent identity only"
        result.append({
            "local_reference":path,"source_identifier":note["primary_identifier"],
            "first_public_date":note["first_public_date_or_precision"],"path_change":note["path_change_at_cfd091bae"],
            "eligible_claim_study_ids":joined(relevant[path]&statuses),"eligible_source_family_ids":joined(scored[path]&statuses),
            "eligible_signed_family_ids":joined(signed[path]&statuses),"eligible_companion_only_ids":joined(companions&statuses),
            "other_round2_claim_ids":joined((relevant[path]|scored[path]|companions)-statuses),"mapping_basis":audit_basis,
        })
    if not result or len(result)!=len(notes) or len({r["local_reference"] for r in result})!=len(notes):
        raise ValueError("Provenance record coverage changed")
    target=PACKET/"source-claim-map.tsv"
    with target.open("w",encoding="utf-8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(result[0]),delimiter="\t",quoting=csv.QUOTE_NONE,lineterminator="\n")
        writer.writeheader()
        writer.writerows(result)
    print(f"Mapped {len(result)} source records, including {sum(bool(r['eligible_companion_only_ids']) for r in result)} companion-only records")
if __name__=="__main__":
    main()
