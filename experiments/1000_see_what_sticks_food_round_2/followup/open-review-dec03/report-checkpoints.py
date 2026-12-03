"""Report eligibility, completed dispositions and committed verdicts at each local review checkpoint."""
import argparse
import csv
from collections import Counter
import io
from pathlib import Path
import subprocess

BASE="cfd091baea45e595f08a715b40ddd5591bdb0aac"
PACKET=Path(__file__).resolve().parent
ROOT=PACKET.parents[3]
ROUND=PACKET.parents[1].relative_to(ROOT).as_posix()
def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)
def read(data):
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig")),delimiter="\t",quoting=csv.QUOTE_NONE))
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reviewed_revision")
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    revision=git("rev-parse","--verify",args.reviewed_revision+"^{commit}").decode().strip()
    ids={r["id"] for r in read(git("show",BASE+":"+ROUND+"/verdicts.tsv")) if r["verdict"]=="Unknown"}
    if len(ids)!=886:raise ValueError("Eligibility changed")
    log=git("log","--first-parent","--reverse","--format=%H%x09%cI%x09%s",BASE+".."+revision).decode("utf-8").splitlines()
    history=[(BASE,git("show","-s","--format=%cI",BASE).decode().strip(),"Trusted eligibility baseline")]
    history.extend(tuple(line.split("\t",2)) for line in log)
    fields=["revision","committed_at","checkpoint","eligible","december_dispositions","remaining","proposed_maybe_true","proposed_maybe_false","committed_maybe_true","committed_maybe_false","committed_unknown"]
    lines=["\t".join(fields)]
    for sha,date,subject in history:
        qpath=ROUND+"/followup/open-review-dec03/dispositions.tsv"
        exists=git("ls-tree",sha,"--",qpath)
        queue=read(git("show",sha+":"+qpath)) if exists else []
        reviewed=[r for r in queue if r.get("december_disposition","").lower()=="reviewed"]
        if not exists:
            # The first completed cohort was committed before the consolidated disposition table existed.
            first_cohort=ROUND+"/followup/open-review-dec03/b/dispositions.tsv"
            if git("ls-tree",sha,"--",first_cohort):
                for row in read(git("show",sha+":"+first_cohort)):
                    if row["proposed_verdict"] in {"Maybe True","Maybe False","Unknown"} and row["disposition"] and "pending" not in row["disposition"].lower():
                        reviewed.append(row)
        if len({r["id"] for r in reviewed})!=len(reviewed) or any(r["id"] not in ids for r in reviewed):raise ValueError(sha)
        proposals=Counter(r.get("proposed_verdict","") for r in reviewed)
        committed=Counter(r["verdict"] for r in read(git("show",sha+":"+ROUND+"/verdicts.tsv")) if r["id"] in ids)
        values=[sha,date,subject,len(ids),len(reviewed),len(ids)-len(reviewed),proposals["Maybe True"],proposals["Maybe False"],committed["Maybe True"],committed["Maybe False"],committed["Unknown"]]
        lines.append("\t".join(map(str,values)))
    text="\n".join(lines)+"\n"
    if args.output:args.output.write_bytes(text.encode("utf-8"))
    else:print(text,end="")
if __name__=="__main__":
    main()
