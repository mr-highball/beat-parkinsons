"""Build the complete per-claim inputs for the repository's native scorecard and assessment mergers.

Run from any directory using Python 3. Input tables are the dated cohort proposals and
the original Git revision. Outputs are written under ignored build/ only. See README.md
for the separate native draft checks and verification of the applied revision.
"""
import csv
import io
from pathlib import Path
import subprocess

PACKET = Path(__file__).resolve().parent
ROUND = PACKET.parent.parent
ROOT = ROUND.parent.parent
BASE = "cfd091baea45e595f08a715b40ddd5591bdb0aac"
OUT = ROOT / "build" / "round2-merged-dec03"
SOURCES = {
    "a": ("proposed-scorecards.tsv", "proposed-scorecard-sources.tsv", "proposed-assessments.tsv"),
    "b": ("scorecards.tsv", "scorecard-sources.tsv", "assessments.tsv"),
    "c": ("scorecards-replace.tsv", "scorecard-sources-add.tsv", "assessments-add.tsv"),
    "d": ("scorecards-replace.tsv", "scorecard-sources-add.tsv", "assessments-add.tsv"),
    "e": ("scorecard-updates.tsv", "family-additions.tsv", "assessment-additions.tsv"),
}

def rows(data):
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")), delimiter="\t", quoting=csv.QUOTE_NONE)
    if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
        raise ValueError("Malformed header")
    result = list(reader)
    if any(None in row or None in row.values() for row in result):
        raise ValueError("Malformed TSV row")
    return reader.fieldnames, result

def archived(file):
    key = file.relative_to(ROOT).as_posix()
    return rows(subprocess.check_output(["git", "show", BASE+":"+key],cwd=ROOT))

def keyed(items, *fields):
    answer = {}
    for row in items:
        key = tuple(row[f] for f in fields)
        if key in answer or not all(key):
            raise ValueError(f"Invalid or repeated key {key}")
        answer[key] = row
    return answer

def save(name, cols, items):
    temp = OUT / (name+".tmp")
    with temp.open("w",encoding="utf-8",newline="") as stream:
        writer = csv.DictWriter(stream,fieldnames=cols,delimiter="\t",lineterminator="\n",quoting=csv.QUOTE_NONE,quotechar=None)
        writer.writeheader()
        writer.writerows(items)
    temp.replace(OUT/name)

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    frame, _ = archived(ROUND/"followup/scorecards.tsv")
    fam_fields, old_fam = archived(ROUND/"followup/scorecard-sources.tsv")
    study_fields, old_study = archived(ROUND/"followup/assessments.tsv")
    eligible = keyed(rows((PACKET/"baseline.tsv").read_bytes())[1],"id")
    families = keyed(old_fam,"id","family")
    studies = keyed(old_study,"id","study")
    changed_cards, changed_studies, audit = {}, {}, []
    for group, (cname,fname,sname) in SOURCES.items():
        folder = PACKET/group
        cfields, cards = rows((folder/cname).read_bytes())
        ffields, additions = rows((folder/fname).read_bytes())
        sfields, assessed = rows((folder/sname).read_bytes())
        if (cfields,ffields,sfields) != (frame,fam_fields,study_fields):
            raise ValueError(f"Changed canonical schema in {group}")
        if group in {"a","c"}:
            if group=="a":
                batch=folder
                names=("full-native-transfer-scorecards.tsv","full-native-transfer-scorecard-sources.tsv","full-native-transfer-assessments.tsv")
            else:
                batch=folder/"full-native-addendum"
                names=("scorecards-replace.tsv","scorecard-sources-add.tsv","assessments-add.tsv")
            extra_card_fields, extra_cards = rows((batch/names[0]).read_bytes())
            extra_family_fields, extra_families = rows((batch/names[1]).read_bytes())
            extra_study_fields, extra_studies = rows((batch/names[2]).read_bytes())
            if (extra_card_fields,extra_family_fields,extra_study_fields)!=(frame,fam_fields,study_fields):
                raise ValueError("Archive-transfer proposal schema differs")
            cumulative=keyed(cards,"id")
            updated=keyed(extra_cards,"id")
            if group=="a" and set(updated)-set(cumulative):
                raise ValueError("Expected updated rationale for an earlier almond decision")
            cumulative.update(updated)
            cards=list(cumulative.values())
            additions.extend(extra_families)
            assessed.extend(extra_studies)
        touched = keyed(cards,"id")
        if set(touched)-set(eligible) or set(touched)&set(changed_cards):
            raise ValueError(f"Unexpected claim IDs in {group}")
        changed_cards.update(touched)
        if group=="a":
            rfields, renames = rows((folder/"proposed-scorecard-source-replacements.tsv").read_bytes())
            if [f for f in rfields if f!="previous_family"]!=fam_fields:
                raise ValueError("Unexpected replacement family schema")
            for entry in renames:
                prev = entry.pop("previous_family")
                key = entry["id"],prev
                if key not in families: raise KeyError(key)
                del families[key]
                audit.append((entry["id"],"family retired",prev,entry["family"]))
                additions.append(entry)
            extra_fields, extra = rows((folder/"proposed-assessment-replacements.tsv").read_bytes())
            if extra_fields!=study_fields: raise ValueError("Unexpected assessment replacement schema")
            assessed+=extra
        for key,row in keyed(additions,"id","family").items():
            if (key[0],) not in touched: raise ValueError(f"Family without draft decision: {key}")
            audit.append((key[0],"family updated" if key in families else "family added",key[1],row["local_reference"]))
            families[key]=row
        for key,row in keyed(assessed,"id","study").items():
            if (key[0],) not in eligible or key in changed_studies: raise ValueError(f"Unexpected study key {key}")
            audit.append((key[0],"study updated" if key in studies else "study added",key[1],row["local_reference"]))
            changed_studies[key]=row
    revised_families = [row for key,row in sorted(families.items()) if (key[0],) in changed_cards]
    drafts = [row for key,row in sorted(changed_cards.items())]
    save("proposed-scorecards.tsv",frame,drafts)
    save("proposed-scorecard-sources.tsv",fam_fields,revised_families)
    save("assessments-baseline.tsv",study_fields,[row for key,row in studies.items() if key not in changed_studies])
    save("assessments-upserts.tsv",study_fields,[row for key,row in sorted(changed_studies.items())])
    # Round 2 stores role adjectives. The Round 1 native assessmentmerger accepts verbs.
    # Project only the role column for its validation. Published Round 2 rows retain their vocabulary.
    role_aliases={"supporting":"supports","opposing":"opposes","contextual":"related"}
    allowed={"supports","opposes","inconclusive","related","pending"}
    def native_role(row):
        role=role_aliases.get(row["role"],row["role"])
        if role not in allowed:raise ValueError("Unrecognized assessment role "+row["role"])
        return dict(row,role=role)
    for stem in ("assessments-baseline","assessments-upserts"):
        _, values=rows((OUT/(stem+".tsv")).read_bytes())
        save(stem+"-native.tsv",study_fields,[native_role(row) for row in values])
    fields = ["id","operation","key","reference_or_new_key"]
    save("merge-audit.tsv",fields,[dict(zip(fields,r)) for r in sorted(audit)])
    print(f"Decisions {len(drafts)}, complete family rows {len(revised_families)}, assessment upserts {len(changed_studies)}")
if __name__=="__main__":
    main()
