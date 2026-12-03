"""Compare the inspected local research notes to the Git objects in the reviewed revision."""
import argparse
import csv
import hashlib
import io
from pathlib import Path
import subprocess

PACKET=Path(__file__).resolve().parent
ROOT=PACKET.parents[3]
def h(data):
    return hashlib.sha256(data).hexdigest()
def git(*args, data=None):
    return subprocess.check_output(["git",*args],cwd=ROOT,input=data)
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision")
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    rev=git("rev-parse","--verify",args.revision+"^{commit}").decode().strip()
    name=(PACKET/"source-provenance-audit.tsv").relative_to(ROOT).as_posix()
    metadata=git("show",rev+":"+name).decode("utf-8-sig")
    rows=list(csv.DictReader(io.StringIO(metadata),delimiter="\t",quoting=csv.QUOTE_NONE))
    if not rows or len({r["local_reference"] for r in rows})!=len(rows):raise ValueError("Expected unique inspected source records")
    ordered=sorted(rows,key=lambda row:row["local_reference"])
    paths=[r["local_reference"] for r in ordered]
    raw=git("cat-file","--batch",data=b"".join((rev+":"+p+"\n").encode() for p in paths))
    position=0
    output=["local_reference\tgit_blob\tcommitted_sha256\tcaptured_worktree_sha256\tmatched_by\treviewed_revision"]
    for row in ordered:
        n=raw.index(b"\n",position)
        oid,kind,size=raw[position:n].decode().split()
        data=raw[n+1:n+1+int(size)]
        position=n+2+int(size)
        if kind!="blob" or raw[position-1:position]!=b"\n":raise ValueError(row["local_reference"])
        recorded=row["local_file_sha256"].lower()
        if h(data)==recorded:
            relation="identical bytes"
        elif h(data.replace(b"\r\n",b"\n").replace(b"\n",b"\r\n"))==recorded:
            relation="captured Windows CRLF, canonical LF"
        elif h(data.replace(b"\r\n",b"\n"))==recorded:
            relation="captured LF, canonical CRLF"
        else:
            raise ValueError("Published bytes differ from the captured source: "+row["local_reference"])
        output.append("\t".join((row["local_reference"],oid,h(data),recorded,relation,rev)))
    if position!=len(raw):raise ValueError("Unconsumed git object output")
    text="\n".join(output)+"\n"
    if args.output:args.output.write_bytes(text.encode("utf-8"))
    else:print(text,end="")
if __name__=="__main__":
    main()
