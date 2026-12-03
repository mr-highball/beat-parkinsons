"""Verify the two public evidence bundles and reconstruct the inputs for the stock FTS replay."""
from hashlib import sha256
from pathlib import Path,PurePosixPath
import argparse,csv,gzip,io,json,tarfile

def unpack_verified(bundle,manifest,target,wanted):
    with manifest.open(encoding="utf-8-sig",newline="") as stream:
        expected={r["member"]:r["sha256"] for r in csv.DictReader(stream,delimiter="\t")}
    seen=set();saved=0
    with tarfile.open(bundle,"r:gz") as files:
        for member in files:
            name=member.name;relative=PurePosixPath(name)
            if not member.isfile() or name not in expected or name in seen or relative.is_absolute() or ".." in relative.parts or "\\" in name or ":" in name:raise ValueError("Unsafe or unregistered archive member")
            seen.add(name);raw=files.extractfile(member).read()
            if sha256(raw).hexdigest()!=expected[name]:raise ValueError("Archive member hash mismatch "+name)
            if wanted(name):
                output=target.joinpath(*relative.parts);output.parent.mkdir(parents=True,exist_ok=True)
                if output.exists() and output.read_bytes()!=raw:raise ValueError("Existing extracted input differs "+name)
                if not output.exists():output.write_bytes(raw)
                saved+=1
    if seen!=set(expected):raise ValueError("Missing archive members")
    return {"verified_members":len(seen),"saved_inputs":saved,"bundle_sha256":sha256(bundle.read_bytes()).hexdigest()}
def run(packet,output):
    base=unpack_verified(packet/"baseline-evidence.tar.gz",packet/"baseline-members.tsv",output,lambda n:n.startswith("supplemental/") and n.endswith(("-queries.tsv","-ranks.tsv.gz")) or n=="assessment-source-crosswalk/native-cited-source-reads.tsv")
    prior=unpack_verified(packet/"historical-sqlite/historical-ranks.tar.gz",packet/"historical-sqlite/members.tsv",output,lambda n:n.startswith("membership/") and (n.endswith(("-queries.tsv","-ranks.tsv.gz")) or n=="membership/state.json"))
    summary={"baseline":base,"historical_tails":prior}
    (output/"extraction.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf8")
    print(json.dumps(summary))
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("packet",type=Path);p.add_argument("output",type=Path)
    a=p.parse_args();run(a.packet,a.output)
