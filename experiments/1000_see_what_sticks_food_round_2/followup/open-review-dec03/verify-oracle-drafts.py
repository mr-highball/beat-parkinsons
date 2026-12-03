"""Verify precise native decision/family payloads and checkpoint the complete consolidated draft."""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

def sha(data):return hashlib.sha256(data).hexdigest()

def parse(path):
    with path.open(encoding="utf-8-sig",newline="") as stream:
        return list(csv.DictReader(stream,delimiter="\t"))

def payload(path):
    lines=path.read_bytes().decode("utf-8-sig").replace("\r\n","\n").split("\n")
    head=lines[0];groups=defaultdict(list)
    for line in lines[1:]:
        if line: groups[line.split("\t",1)[0]].append(line)
    return {key:sha("\n".join([head,*group]).encode("utf-8")) for key,group in groups.items()}

def run(root,packet,ncards,nfamilies):
    merged=root/"build/round2-merged-dec03"
    family_file=merged/"proposed-scorecard-sources.tsv"
    card_file=merged/"proposed-scorecards.tsv"
    receipts=merged/"oracle-draft-checks.tsv"
    decisions=payload(card_file);families=payload(family_file);raw=parse(receipts)
    card_rows={r["id"]:r for r in parse(card_file)};family_rows=parse(family_file)
    counts=Counter(r["id"] for r in family_rows);verdicts=Counter()
    native_out={}
    eligible={r["id"] for r in parse(packet/"oracle-baseline.tsv")}
    base="cfd091baea45e595f08a715b40ddd5591bdb0aac"
    if len(raw)!=ncards or len(family_rows)!=nfamilies or set(decisions)!=set(families) or not set(decisions)<=eligible:
        raise ValueError("Consolidated draft counts do not match supplied merge expectations")
    for r in raw:
        i=r["id"]
        if (i in native_out or r["revision"]!=base or r["draft_status"]!="valid_draft"
            or r["decision_tsv_sha256"]!=decisions[i] or r["sources_tsv_sha256"]!=families[i]
            or sum(int(r[k]) for k in ("easing_families","worsening_families","context_families","uncertain_families"))!=counts[i]):
            raise ValueError("Native payload mismatch for "+i)
        native_out[i]=r
        verdicts[r["expected_verdict"]]+=1
    if set(native_out)!=set(decisions):raise ValueError("Native decision IDs differ from proposed IDs")
    prior_file=packet/"oracle-integrated-draft-before-cultural-transfer.tsv"
    prior_meta=json.loads((packet/"oracle-integrated-draft-before-cultural-transfer.json").read_text(encoding="utf-8-sig"))
    prior={r["id"]:r for r in parse(prior_file)}
    if sha(prior_file.read_bytes())!=prior_meta["receipt_sha256"]:raise ValueError("Prior accepted draft was overwritten")
    checks={}
    for i,old in prior_meta["corrected_comparison_counts"].items():
        targets=[r for r in family_rows if r["id"]==i and r["family"]==old["family"] and r["claim_effect"] in ("eases","worsens")]
        if len(targets)!=1 or int(targets[0]["n"])!=old["n"] or targets[0]["unit"]!=old["unit"]:raise ValueError("Signed comparison count changed for "+i)
        checks[i]=old
    if (decisions["0048"]!=prior_meta["allspice_0048"]["decision_sha256"] or families["0048"]!=prior_meta["allspice_0048"]["family_payload_sha256"]):
        raise ValueError("Individually verify changed allspice mouse route/source before accepting")
    changes=[]
    for i in sorted(set(prior)|set(native_out)):
        old=prior.get(i,{});new=native_out.get(i,{})
        if any(old.get(k)!=new.get(k) for k in ("decision_tsv_sha256","sources_tsv_sha256","expected_verdict")):
            changes.append([i,old.get("expected_verdict",""),new.get("expected_verdict",""),old.get("decision_tsv_sha256",""),new.get("decision_tsv_sha256",""),old.get("sources_tsv_sha256",""),new.get("sources_tsv_sha256","")])
    with (packet/"oracle-integrated-draft-delta.tsv").open("w",encoding="utf-8",newline="") as out:
        w=csv.writer(out,delimiter="\t",lineterminator="\n")
        w.writerow(["id","prior_expected_verdict","expected_verdict","prior_decision_sha256","decision_sha256","prior_families_sha256","families_sha256"]);w.writerows(changes)
    result=dict(verified_utc=datetime.now(timezone.utc).isoformat(),pinned_revision=base,checked_cards=ncards,
        submitted_family_rows=nfamilies,valid_drafts=len(native_out),independently_matching_card_and_family_hashes=len(native_out),
        expected_verdicts=dict(verdicts),directional_ids={i:r["expected_verdict"] for i,r in native_out.items() if r["expected_verdict"]!="Unknown"},
        corrected_comparison_counts=checks,allspice_0048=prior_meta["allspice_0048"],changed_or_added_vs_pre_cultural=len(changes),
        superseded_receipt_sha256=prior_meta["receipt_sha256"],receipt_sha256=sha(receipts.read_bytes()))
    (packet/"oracle-integrated-draft.tsv").write_bytes(receipts.read_bytes())
    (packet/"oracle-integrated-draft.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("root",type=Path);p.add_argument("packet",type=Path)
    p.add_argument("--cards",type=int,required=True);p.add_argument("--families",type=int,required=True)
    a=p.parse_args();run(a.root,a.packet,a.cards,a.families)
