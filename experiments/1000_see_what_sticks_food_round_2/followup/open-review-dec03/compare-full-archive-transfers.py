"""Summarize source and decision changes made after the first full-corpus Oracle search."""
import argparse
import csv
import io
from pathlib import Path
import subprocess

PACKET = Path(__file__).resolve().parent
ROUND = PACKET.parents[1]
ROOT = PACKET.parents[3]
FIRST = "859988c5aadad4ac0098873316cb9141b0255011"

def rows(revision, name):
    path = ROUND / name
    data = path.read_bytes() if revision is None else subprocess.check_output(
        ["git", "show", revision + ":" + path.relative_to(ROOT).as_posix()], cwd=ROOT)
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig")), delimiter="\t", quoting=csv.QUOTE_NONE))

def groups(items, field):
    result = {}
    for row in items:
        group = result.setdefault(row["id"], {})
        key = row[field]
        if key in group:
            raise ValueError(f"Duplicate source key {row['id']} {key}")
        group[key] = row
    return result

def changes(left, right):
    old, new = set(left), set(right)
    return ("|".join(sorted(new-old)), "|".join(sorted(k for k in old&new if left[k]!=right[k])), "|".join(sorted(old-new)))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--revision")
    mode.add_argument("--working-tree",action="store_true")
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    rev=subprocess.check_output(["git","rev-parse","--verify",args.revision+"^{commit}"],cwd=ROOT,text=True).strip() if args.revision else None
    eligible={r["id"] for r in csv.DictReader((PACKET/"baseline.tsv").read_text(encoding="utf-8-sig").splitlines(),delimiter="\t")}
    base={r["id"]:r for r in rows(FIRST,"freeze.tsv")}
    if base!={r["id"]:r for r in rows(rev,"freeze.tsv")}:raise ValueError("Frozen data changed")
    old_verdict={r["id"]:r for r in rows(FIRST,"verdicts.tsv")}
    new_verdict={r["id"]:r for r in rows(rev,"verdicts.tsv")}
    old_studies=groups(rows(FIRST,"followup/assessments.tsv"),"study")
    new_studies=groups(rows(rev,"followup/assessments.tsv"),"study")
    old_families=groups(rows(FIRST,"followup/scorecard-sources.tsv"),"family")
    new_families=groups(rows(rev,"followup/scorecard-sources.tsv"),"family")
    head=["id","ingredient","preparation","symptom","frozen_direction","first_verdict","final_verdict",
          "first_anchor","final_anchor","added_studies","amended_studies","retired_studies",
          "added_families","amended_families","retired_families","first_revision","reviewed_revision"]
    out=io.StringIO(newline="")
    writer=csv.writer(out,delimiter="\t",quoting=csv.QUOTE_NONE,quotechar=None,lineterminator="\n")
    writer.writerow(head)
    n=0
    for i, claim in sorted(base.items()):
        study=changes(old_studies.get(i,{}),new_studies.get(i,{}))
        family=changes(old_families.get(i,{}),new_families.get(i,{}))
        a, b=old_verdict[i],new_verdict[i]
        if not any(study+family) and a==b:continue
        if i not in eligible:raise ValueError("Outside original cohort "+i)
        writer.writerow([i,claim["ingredient"],claim["preparation"],claim["symptom"],claim["direction"],
                         a["verdict"],b["verdict"],a["confidence"],b["confidence"],*study,*family,FIRST,rev or "installed working tree"])
        n+=1
    data=out.getvalue()
    if args.output:args.output.write_bytes(data.encode("utf-8"))
    else:print(data,end="")
    if args.output:print(n,"claims with further evidence changes after full archive discovery")
if __name__=="__main__":
    main()
