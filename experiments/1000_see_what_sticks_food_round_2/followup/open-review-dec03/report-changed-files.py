"""Enumerate the exact branch delta by repository area, from the pinned baseline to a revision."""
import argparse
from collections import Counter
import os
from pathlib import Path
import subprocess

BASE="cfd091baea45e595f08a715b40ddd5591bdb0aac"
PACKET=Path(__file__).resolve().parent
ROOT=PACKET.parents[3]
ROUND=PACKET.parents[1].relative_to(ROOT).as_posix()
def area(path):
    if path.startswith(ROUND+"/statements/"):return "Round 2 statement verdict sections"
    if path.startswith(ROUND+"/followup/open-review-dec03/"):return "December review and verification packet"
    if path.startswith(ROUND+"/followup/") or path==ROUND+"/verdicts.tsv":return "Round 2 canonical ledgers"
    if path.startswith(ROUND+"/"):return "Round 2 round-level reports"
    if path.startswith("research/"):
        return "Chronological research indexes" if path.endswith("/README.md") else "Dated research source records"
    if path.startswith("experiments/oracle-coverage/"):return "Oracle coverage ledgers"
    if path=="experiments/.gitattributes":return "Evidence and receipt byte preservation"
    if path.endswith("/cultural-graph-topics.tsv"):return "Cultural graph source mapping"
    return "Other reviewed path"
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--revision")
    group.add_argument("--staged",action="store_true")
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    if args.staged:
        ref=["--cached",BASE]
    else:
        rev=subprocess.check_output(["git","rev-parse","--verify",args.revision+"^{commit}"],cwd=ROOT).decode().strip()
        ref=[BASE,rev]
    data=subprocess.check_output(["git","diff","--name-status","--no-renames","-z",*ref],cwd=ROOT)
    values=data.split(b"\0")
    if values[-1] or (len(values)-1)%2:raise ValueError("Malformed Git name-status")
    changes=[(values[i].decode(),os.fsdecode(values[i+1])) for i in range(0,len(values)-1,2)]
    found=Counter(area(name) for _,name in changes)
    lines=["status\tarea\tpath",*(f"{op}\t{area(name)}\t{name}" for op,name in changes)]
    result="\n".join(lines)+"\n"
    if args.output:args.output.write_bytes(result.encode("utf-8"))
    else:print(result,end="")
    if args.output:
        for key, n in sorted(found.items()):print(key,n)
        print("Total",len(changes))
if __name__=="__main__":
    main()
