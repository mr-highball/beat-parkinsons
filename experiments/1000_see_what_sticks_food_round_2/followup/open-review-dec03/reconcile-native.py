"""Install only verified native staging outputs; each canonical row and draft fingerprint is checked."""
import argparse
import csv
import hashlib
import io
import subprocess
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT=Path.cwd()
ROUND=ROOT/"experiments/1000_see_what_sticks_food_round_2"
OUT=ROOT/"build/round2-merged-dec03"
NATIVE=OUT/"native"
BASE="cfd091baea45e595f08a715b40ddd5591bdb0aac"

def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)
def clean(data):
    return data.decode("utf-8-sig").replace("\r\n","\n").rstrip("\n")+"\n"
def source(file):
    return clean(git("show",BASE+":"+file.relative_to(ROOT).as_posix()))
def read(text):
    reader=csv.DictReader(io.StringIO(text),delimiter="\t",quoting=csv.QUOTE_NONE)
    rows=list(reader)
    if not rows or len(set(reader.fieldnames))!=len(reader.fieldnames) or any(None in row or None in row.values() for row in rows):
        raise ValueError("Malformed native table")
    return rows
def keys(rows,*names):
    d={tuple(r[n] for n in names):r for r in rows}
    if len(d)!=len(rows):raise ValueError("Duplicate canonical key")
    return d
def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()
def grouped_lines(path):
    head,*items=clean(path.read_bytes()).splitlines()
    g={}
    for line in items:g.setdefault(line.split("\t",1)[0],[]).append(line)
    return {i:sha("\n".join([head]+v)) for i,v in g.items()}
def file_rows(path):
    return read(clean(path.read_bytes()))
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply",action="store_true",help="install the four verified native outputs in the isolated review checkout")
    parser.add_argument("--check-installed",action="store_true",help="also require the installed canonical tables to match")
    args=parser.parse_args()
    if args.apply and git("branch","--show-current").decode().strip()!="review/round2-evidence-dec03":raise ValueError("Unexpected worktree")
    receipt=keys(file_rows(OUT/"oracle-draft-checks.tsv"),"id")
    decisions=keys(file_rows(OUT/"proposed-scorecards.tsv"),"id")
    families=keys(file_rows(OUT/"proposed-scorecard-sources.tsv"),"id","family")
    changed={k[0] for k in decisions}
    if set(receipt)!=set(decisions):raise ValueError("Incomplete merged draft validation")
    dh=grouped_lines(OUT/"proposed-scorecards.tsv")
    fh=grouped_lines(OUT/"proposed-scorecard-sources.tsv")
    for (i,),row in receipt.items():
        if (row["draft_status"],row["rubric_version"],row["decision_tsv_sha256"],row["sources_tsv_sha256"])!=("valid_draft","1",dh[i],fh[i]):
            raise ValueError(f"Draft validator input differs for {i}")
    save={}
    for name,cols,subdir in [("assessments.tsv",("id","study"),"followup"),("scorecards.tsv",("id",),"followup"),
                              ("scorecard-sources.tsv",("id","family"),"followup"),("verdicts.tsv",("id",),"")]:
        dest=ROUND/subdir/name
        old_text=source(dest)
        final_text=clean((NATIVE/name).read_bytes())
        current_text=clean(dest.read_bytes())
        orig=keys(read(old_text),*cols)
        got=keys(read(final_text),*cols)
        if name=="assessments.tsv":
            expected=dict(orig)
            expected.update(keys(file_rows(OUT/"assessments-upserts.tsv"),*cols))
            role_aliases={"supporting":"supports","opposing":"opposes","contextual":"related"}
            projections={key:dict(r,role=role_aliases.get(r["role"],r["role"])) for key,r in expected.items()}
            if got!=projections:raise ValueError("Assessment merger content mismatch")
            # Retain the exact Round 2 roles, order unchanged studies as before, and append new studies per claim.
            header=list(next(iter(orig.values())))
            ordered=sorted(expected.values(),key=lambda row:row["id"])
            final_text="\t".join(header)+"\n"+"\n".join("\t".join(row[col] for col in header) for row in ordered)+"\n"
        elif name=="scorecards.tsv":
            if got!={**orig,**decisions}:raise ValueError("Decision merger content mismatch")
        elif name=="scorecard-sources.tsv":
            expected={k:v for k,v in orig.items() if k[0] not in changed}
            expected.update(families)
            if got!=expected:raise ValueError("Native family result differs from fully validated groups")
            # The batch tool places updated groups last. Restore the original claim-ID order without
            # changing the order or text of any claim's complete validated family set.
            head,*lines=final_text.splitlines()
            final_text="\n".join([head]+sorted(lines,key=lambda line:line.split("\t",1)[0]))+"\n"
        else:
            if set(orig)!=set(got):raise ValueError("Claim ID set changed")
            for key,v in got.items():
                if key[0] not in changed:
                    if v!=orig[key]:raise ValueError("Non-target verdict changed "+str(key))
                    continue
                if (v["verdict"],v["confidence"],v["rationale"])!=(receipt[key]["expected_verdict"],receipt[key]["score_anchor"],decisions[key]["rationale"]):
                    raise ValueError("Verdict, anchor or rationale mismatch "+str(key))
                if (v["search_record"],v["local_verdict"])!=(orig[key]["search_record"],orig[key]["local_verdict"]):raise ValueError(key)
        if current_text not in {old_text,final_text}:raise ValueError(f"Unexpected existing changes in {dest}")
        save[dest]=final_text.encode("utf-8")
    for file,data in save.items():
        if file.read_bytes()==data:continue
        if args.check_installed:raise ValueError("Installed table differs: "+str(file))
        if not args.apply:continue
        with NamedTemporaryFile(dir=file.parent,prefix=file.name+".",suffix=".review-tmp",delete=False) as stream:
            stream.write(data)
            temp=Path(stream.name)
        temp.replace(file)
    print(f"Verified {len(save)} canonical tables for {len(changed)} validated card changes; apply={args.apply}, check_installed={args.check_installed}")
if __name__=="__main__":main()
