"""Reconcile stock native draft output to the published baseline and validated complete source families."""
import argparse
import csv
import hashlib
import subprocess
from pathlib import Path

PACKET = Path(__file__).resolve().parent
ROUND = PACKET.parents[1]
ROOT = ROUND.parents[1]
OUT = ROOT / "build/round3-merged-dec03"
BASE = "b5f30272582763c91365d45b4f356f9f53dd67b2"

def lines(data):
    return data.decode("utf-8-sig").replace("\r\n","\n").splitlines()

def rows(data, fields):
    reader=csv.DictReader(lines(data),delimiter="\t",quoting=csv.QUOTE_NONE)
    result={}
    for row in reader:
        key=tuple(row[n] for n in fields)
        if key in result or not all(key) or None in row or None in row.values():
            raise ValueError(f"Invalid scientific row {key}")
        result[key]=row
    return list(reader.fieldnames),result

def git_data(path):
    return subprocess.check_output(["git","show",f"{BASE}:{path.relative_to(ROOT).as_posix()}"],cwd=ROOT)

def serialize(header, indexed):
    result=["\t".join(header)]
    for row in indexed.values():
        result.append("\t".join(row[k] for k in header))
    return ("\n".join(result)+"\n").encode("utf-8")

def per_claim_hash(path):
    header,*records=lines(path.read_bytes())
    groups={}
    for line in records:
        ident=line.split("\t",1)[0]
        groups.setdefault(ident,[header]).append(line)
    return {k:hashlib.sha256("\n".join(v).encode()).hexdigest() for k,v in groups.items()}

def verify(args):
    key1=("id",)
    decision_file=OUT/"proposed-scorecards.tsv"
    family_file=OUT/"proposed-scorecard-sources.tsv"
    _,decisions=rows(decision_file.read_bytes(),key1)
    _,families=rows(family_file.read_bytes(),("id","family"))
    _,studies=rows((OUT/"proposed-assessments.tsv").read_bytes(),("id","study"))
    _,receipt=rows(args.receipt.read_bytes(),key1)
    if set(receipt)!=set(decisions):
        raise ValueError("Validator receipt and decision IDs differ")
    dh,fh=per_claim_hash(decision_file),per_claim_hash(family_file)
    for (i,),entry in receipt.items():
        if (entry["draft_status"],entry["rubric_version"],entry["decision_tsv_sha256"],entry["sources_tsv_sha256"]) != ("valid_draft","1",dh[i],fh[i]):
            raise ValueError(f"Draft payload or validity mismatch at {i}")
    outputs={}
    for name,sub,fields in [("scorecards.tsv","followup",key1),("scorecard-sources.tsv","followup",("id","family")),("verdicts.tsv","",key1),("assessments.tsv","followup",("id","study"))]:
        path=ROUND/sub/name
        original=git_data(path)
        header,old=rows(original,fields)
        if name=="assessments.tsv":
            # The legacy native assessment merger has a smaller role vocabulary than the historical
            # Round 3 ledger. Validate proposed records through it and preserve the published roles.
            _,validated=rows((OUT/"native"/"assessment-proposals-validated.tsv").read_bytes(),fields)
            _,projection=rows((OUT/"native-assessment-proposals.tsv").read_bytes(),fields)
            if validated!=projection:
                raise ValueError("Native assessment output differs from the exact submitted validation rows")
            if set(validated)!=set(studies):
                raise ValueError("Native assessment batch and proposed keys differ")
            for key,study in studies.items():
                candidate=dict(validated[key])
                candidate["role"]=study["role"]
                if candidate!=study:
                    raise ValueError(f"Native assessment differs beyond the role at {key}")
            merged=dict(old)
            merged.update(studies)
            order=sorted(merged,key=lambda k:k[0])
            final=serialize(header,{k:merged[k] for k in order})
        else:
            nhead,native=rows((OUT/"native"/name).read_bytes(),fields)
            if nhead!=header:
                raise ValueError("Native header changed in "+name)
            if name=="scorecards.tsv" and native!={**old,**decisions}:
                raise ValueError("Native decisions diverged from validated proposals")
            if name=="scorecard-sources.tsv":
                expected={key:val for key,val in old.items() if (key[0],) not in decisions}
                expected.update(families)
                if native!=expected:
                    raise ValueError("Native source-family membership differs")
                native={k:native[k] for k in sorted(native,key=lambda k:k[0])}
            if name=="verdicts.tsv":
                if set(native)!=set(old):
                    raise ValueError("Frozen verdict identifiers changed")
                for key,val in native.items():
                    if key not in receipt:
                        if val!=old[key]:
                            raise ValueError(f"Untouched verdict changed at {key}")
                        continue
                    e=receipt[key]
                    if (val["verdict"],val["confidence"],val["rationale"])!=(e["expected_verdict"],e["score_anchor"],decisions[key]["rationale"]):
                        raise ValueError(f"Native verdict disagrees with stock validation at {key}")
                    if any(val[k]!=old[key][k] for k in ("local_verdict","search_record")):
                        raise ValueError(f"Original search record changed at {key}")
            final=serialize(header,native)
        if lines(path.read_bytes()) not in (lines(original),lines(final)):
            raise ValueError(f"Existing scientific edits would be overwritten in {name}")
        outputs[path]=final
    if args.apply and subprocess.check_output(["git","branch","--show-current"],cwd=ROOT,text=True).strip()!="review/round3-evidence-dec03":
        raise ValueError("Apply requires the isolated local Round 3 evidence branch")
    for path,data in outputs.items():
        if path.read_bytes()==data:
            continue
        if args.check_installed:
            raise ValueError(f"Installed bytes differ in {path.name}")
        if args.apply:
            temp=path.with_name(path.name+".review-tmp")
            with temp.open("xb") as file:
                file.write(data)
            temp.replace(path)
    print(f"Verified {len(decisions)} decisions, {len(families)} complete changed-claim family rows and {len(studies)} assessments")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--receipt",required=True,type=Path)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--apply",action="store_true")
    mode.add_argument("--check-installed",action="store_true")
    verify(p.parse_args())
