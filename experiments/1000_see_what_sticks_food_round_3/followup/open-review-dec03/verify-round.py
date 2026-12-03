"""Audit the reviewed Git revision, the unchanged controls and the frozen fields of all Round 3 statements."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess

PACKET = Path(__file__).resolve().parent
ROUND = PACKET.parents[1]
ROOT = ROUND.parents[1]
R = ROUND.relative_to(ROOT).as_posix()
BASE = "b5f30272582763c91365d45b4f356f9f53dd67b2"
SCOPE = re.compile(r"^(?:" + re.escape(R) + r"/(?:README\.md|findings\.md|manifest\.md|results-summary\.tsv|verdicts\.tsv|statements/\d{4}\.txt|followup/(?:research-status\.tsv|scorecards\.tsv|scorecard-sources\.tsv|assessments\.tsv|open-review-dec03/.+))|experiments/oracle-coverage/(?:batches|lookups)\.tsv|research/\d{4}-\d{4}/(?:README\.md|(?:Source-Text|Observations|Cultural-and-Experiential)/.+\.(?:md|txt)))$")

def git(*args, data=None):
    return subprocess.check_output(["git",*args],cwd=ROOT,input=data)

def blobs(ref,paths):
    stream=io.BytesIO(git("cat-file","--batch",data=("\n".join(ref+":"+p for p in paths)+"\n").encode()))
    output={}
    for p in paths:
        parts=stream.readline().split()
        if len(parts)!=3 or parts[1]!=b"blob":
            raise ValueError(f"Git blob missing in {ref[:12]} at {p}")
        output[p]=stream.read(int(parts[2]))
        if stream.read(1)!=b"\n":
            raise ValueError("Invalid Git framing")
    if stream.read():
        raise ValueError("Unexpected Git batch output")
    return output

def rows(raw):
    source=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")),delimiter="\t",quoting=csv.QUOTE_NONE)
    result=list(source)
    if not source.fieldnames or any(None in r or None in r.values() for r in result):
        raise ValueError("Invalid scientific table")
    return result

def run(ref):
    ref=git("rev-parse","--verify",ref+"^{commit}").decode().strip()
    changed=git("-c","core.quotepath=false","diff","--name-only",BASE,ref).decode().splitlines()
    unexpected=[p for p in changed if not SCOPE.fullmatch(p)]
    if unexpected:
        raise ValueError("Out-of-scope changes: "+", ".join(unexpected[:10]))
    freeze_path=R+"/freeze.tsv"
    frozen={r["id"]:r for r in rows(blobs(BASE,[freeze_path])[freeze_path])}
    stmts={i:R+"/statements/"+i+".txt" for i in frozen}
    tables=("verdicts.tsv","followup/research-status.tsv","followup/scorecards.tsv","followup/scorecard-sources.tsv","followup/assessments.tsv")
    material=[R+"/"+k for k in tables]
    cover=["experiments/oracle-coverage/batches.tsv","experiments/oracle-coverage/lookups.tsv"]
    paths=list(stmts.values())+material+cover+[freeze_path,R+"/queries.tsv"]
    original, reviewed=blobs(BASE,paths),blobs(ref,paths)
    if len(frozen)!=1000 or original[freeze_path]!=reviewed[freeze_path] or original[R+"/queries.tsv"]!=reviewed[R+"/queries.tsv"]:
        raise ValueError("Frozen inputs or historical queries changed")
    for path in cover:
        if not reviewed[path].startswith(original[path]):
            raise ValueError("Earlier coverage rows were changed")
    before={v["id"]:v for v in rows(original[R+"/verdicts.tsv"])}
    controls={i for i,r in before.items() if r["verdict"]!="Unknown"}
    eligible=set(frozen)-controls
    if len(controls)!=94 or len(eligible)!=906:
        raise ValueError("Unexpected pinned cohort")
    expected_labels=[("ID","id"),("Category","category"),("Ingredient","ingredient"),("Preparation","preparation"),
                     ("Symptom","symptom"),("Direction","direction"),("Statement","statement")]
    for i,p in stmts.items():
        git_prefix=reviewed[p].splitlines(keepends=True)[:7]
        if git_prefix!=original[p].splitlines(keepends=True)[:7]:
            raise ValueError("Frozen statement fields changed at "+i)
        expected=[a+": "+frozen[i][b] for a,b in expected_labels]
        if (ROOT/p).read_text(encoding="utf-8-sig").splitlines()[:7]!=expected:
            raise ValueError("Physical checkout statement mismatch at "+i)
        if i in controls and reviewed[p]!=original[p]:
            raise ValueError("A directional control statement was edited at "+i)
    for p in material:
        filtered=lambda b:sorted(tuple(r.items()) for r in rows(b) if r["id"] in controls)
        if filtered(original[p])!=filtered(reviewed[p]):
            raise ValueError("Directional control data changed in "+p)
    for name in ("freeze.tsv","freeze.sha256","ingredients.tsv","symptoms.tsv","additional-ingredients.tsv","assigned-pairs.tsv","input-hashes.sha256","seed.txt"):
        p=R+"/"+name
        base=blobs(BASE,[p])[p]
        physical=(ROOT/p).read_bytes()
        if physical!=base:
            if physical.replace(b"\r\n",b"\n")!=base:
                raise ValueError("Physical frozen input changed: "+name)
    print(json.dumps(dict(revision=ref,public_baseline=BASE,changed_paths=len(changed),frozen_round3=len(frozen),
        untouched_directional_controls=len(controls),baseline_unknown=len(eligible),original_queries=len(rows(original[R+"/queries.tsv"])),
        freeze_sha256=hashlib.sha256(reviewed[freeze_path]).hexdigest(),scope="verified"),indent=2))

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision",nargs="?",default="HEAD")
    run(parser.parse_args().revision)
