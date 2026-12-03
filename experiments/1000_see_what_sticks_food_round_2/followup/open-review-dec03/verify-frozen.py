"""Verify the original and follow-on immutable Git objects, wordings, pair reservations and input hashes."""
import csv
import hashlib
import io
from pathlib import Path
import subprocess
import sys

PACKET = Path(__file__).resolve().parent
ROUND = PACKET.parent.parent
ROOT = ROUND.parent.parent
BASE = "cfd091baea45e595f08a715b40ddd5591bdb0aac"
FILES = {"freeze.tsv","freeze.sha256","ingredients.tsv","symptoms.tsv","additional-ingredients.tsv",
         "assigned-pairs.tsv","input-hashes.sha256","series-pairs.tsv","series-pairs.sha256","seed.txt"}
def git(*cmd):
    return subprocess.check_output(["git",*cmd],cwd=ROOT)
def h(b):
    return hashlib.sha256(b).hexdigest()
def table(b):
    return list(csv.DictReader(io.StringIO(b.decode("utf-8-sig")),delimiter="\t",quoting=csv.QUOTE_NONE))
def blobs(revision, keys):
    queries = [revision+":"+k for k in keys]
    command = ["git","cat-file","--batch"]
    data = subprocess.check_output(command,cwd=ROOT,input=("\n".join(queries)+"\n").encode())
    stream = io.BytesIO(data)
    out = {}
    for k in keys:
        oid,kind,size=stream.readline().split()
        if kind!=b"blob":raise ValueError(k)
        out[k]=stream.read(int(size))
        if stream.read(1)!=b"\n":raise ValueError(k)
    if stream.read():raise ValueError("Unexpected trailing Git data")
    return out
def main():
    rev=git("rev-parse",sys.argv[1] if len(sys.argv)>1 else "HEAD").decode().strip()
    periods=["experiments/1000_see_what_sticks_food"+(f"_round_{i}" if i>1 else "") for i in range(1,8)]
    files=git("ls-tree","-r","--name-only",BASE,"--",*periods).decode().splitlines()
    paths=[p for p in files if p.rpartition("/")[0] in periods and p.rpartition("/")[2] in FILES]
    original=blobs(BASE,paths)
    reviewed=blobs(rev,paths)
    if original!=reviewed:raise ValueError("Frozen Git objects differ between commits")
    seen=set()
    reserved=set()
    lines=["round\tclaims\treduces\tworsens\tunique_pairs\timmutable_files\tsha256\tinput_hashes_verified"]
    for num,dirpath in enumerate(periods,1):
        get=lambda fn:reviewed[dirpath+"/"+fn]
        freeze=get("freeze.tsv")
        digest=h(freeze)
        if digest!=get("freeze.sha256").decode().strip():raise ValueError(dirpath+" freeze proof")
        frozen=table(freeze)
        pairs={(r["ingredient"],r["symptom"]) for r in frozen}
        expected=930 if num==7 else 1000
        if (len(frozen),len(pairs))!=(expected,expected) or seen & pairs:raise ValueError(dirpath+" pair collision")
        reduce=sum(r["direction"]=="reduces" for r in frozen)
        worsen=sum(r["direction"]=="worsens" for r in frozen)
        if reduce!=expected//2 or worsen!=expected//2:raise ValueError(dirpath+" direction count")
        checks=0
        if num>1:
            for line in get("input-hashes.sha256").decode().splitlines():
                expected_hash,fn=line.split()
                if h(get(fn))!=expected_hash:raise ValueError(dirpath+"/"+fn)
                checks+=1
            assignment=table(get("assigned-pairs.tsv"))
            local_ids=[f"{i:04d}" for i in range(1,expected+1)]
            global_ids=[f"{i+1000*(num-2):04d}" for i in range(1,expected+1)]
            if [r["id"] for r in frozen]!=local_ids or [r["pair_id"] for r in assignment]!=global_ids:
                raise ValueError(dirpath+" local claim or series reservation numbering differs")
            if [(r["category"],r["ingredient"],r["symptom"]) for r in frozen]!=[
                (r["category"],r["ingredient"],r["symptom"]) for r in assignment]:
                raise ValueError(dirpath+" frozen order or assignment differs")
            reserved.update(pairs)
        if num==2 and "--git-only" not in sys.argv[2:]:
            for r in frozen:
                item = ROOT/dirpath/"statements"/(r["id"]+".txt")
                head=item.read_text(encoding="utf-8-sig").splitlines()[:7]
                expected_fields=[("ID","id"),("Category","category"),("Ingredient","ingredient"),("Preparation","preparation"),
                                 ("Symptom","symptom"),("Direction","direction"),("Statement","statement")]
                if head!=[label+": "+r[field] for label,field in expected_fields]:
                    raise ValueError("Physical statement prefix changed: "+str(item))
            for filename in ("freeze.tsv","ingredients.tsv","symptoms.tsv","additional-ingredients.tsv"):
                if (ROOT/dirpath/filename).read_bytes()!=get(filename):raise ValueError("Physical file changed: "+filename)
        seen.update(pairs)
        lines.append("\t".join(map(str,[num,expected,reduce,worsen,len(pairs),sum(k.startswith(dirpath+"/") for k in paths),digest,checks])))
    plan=reviewed[periods[1]+"/series-pairs.tsv"]
    if h(plan)!=reviewed[periods[1]+"/series-pairs.sha256"].decode().strip():raise ValueError("Reservation hash differs")
    planned=table(plan)
    if len(planned)!=5930 or {(r["ingredient"],r["symptom"]) for r in planned}!=reserved or len(seen)!=6930:
        raise ValueError("Reserved or total pair union differs")
    print("\n".join(lines))
if __name__=="__main__":main()
