"""Verify precise native decision/family payloads and checkpoint the complete consolidated draft."""
import argparse
import csv
import hashlib
import io
import json
import subprocess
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

def run(root,packet,ncards,nfamilies,revision='cfd091baea45e595f08a715b40ddd5591bdb0aac',prior_name='before-cultural-transfer'):
    merged=root/"build/round2-merged-dec03"
    family_file=merged/"proposed-scorecard-sources.tsv"
    card_file=merged/"proposed-scorecards.tsv"
    receipts=merged/"oracle-draft-checks.tsv"
    decisions=payload(card_file);families=payload(family_file);raw=parse(receipts)
    card_rows={r["id"]:r for r in parse(card_file)};family_rows=parse(family_file)
    counts=Counter(r["id"] for r in family_rows);verdicts=Counter()
    native_out={}
    eligible={r["id"] for r in parse(packet/"oracle-baseline.tsv")}
    base=revision
    first_scientific="859988c5aadad4ac0098873316cb9141b0255011"
    check_live_head=prior_name=="before-full-corpus"
    git=lambda *args:subprocess.check_output(["git","-C",str(root),*args])
    if check_live_head:
        if git("rev-parse","--verify","HEAD^{commit}").decode().strip()!=revision:
            raise ValueError("The review checkout no longer has the requested launch revision")
        launcher=json.loads((packet/"oracle-draft-post-full-corpus-launcher.json").read_text(encoding="utf-8-sig"))
        if not (launcher["claims"]["revision"]==revision and launcher["entry"]=="experiments/tools/parkinsons-oracle/serve.ps1"):
            raise ValueError("No matching normal stock launch for the definitive draft")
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
    prior_file=packet/("oracle-integrated-draft-"+prior_name+".tsv")
    prior_meta=json.loads((packet/("oracle-integrated-draft-"+prior_name+".json")).read_text(encoding="utf-8-sig"))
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
        corrected_comparison_counts=checks,allspice_0048=prior_meta["allspice_0048"],prior_checkpoint=prior_name,changed_or_added_vs_prior=len(changes),
        superseded_receipt_sha256=prior_meta["receipt_sha256"],receipt_sha256=sha(receipts.read_bytes()))
    if check_live_head:
        first_published={r["id"]:r for r in parse(packet/"oracle-committed.tsv")}
        if len(first_published)!=886 or any(r["revision"]!=first_scientific for r in first_published.values()):
            raise ValueError("First scientific committed replay is incomplete")
        prior_wire={}
        new_wire={}
        for file,field,newfile in (("scorecards.tsv","decision_tsv_sha256",card_file),
                                   ("scorecard-sources.tsv","sources_tsv_sha256",family_file)):
            first=git("show",first_scientific+":experiments/1000_see_what_sticks_food_round_2/followup/"+file)
            def split_wire(contents):
                lines=contents.decode("utf-8-sig").replace("\r\n","\n").splitlines()
                grouped=defaultdict(list)
                for line in lines[1:]:
                    if line:grouped[line.split("\t",1)[0]].append(line)
                return {i:("\n".join([lines[0],*g]).encode("utf-8"),len(g)) for i,g in grouped.items()}
            before=split_wire(first);after=split_wire(newfile.read_bytes())
            if any(sha(before[i][0])!=prior[i][field] for i in prior):
                raise ValueError("First scientific Git wire bytes do not match its saved draft "+file)
            if any(sha(after[i][0])!=native_out[i][field] for i in native_out):
                raise ValueError("New wire bytes differ from definitive native draft "+file)
            if any(sha(before[i][0])!=first_published[i][field] for i in native_out):
                raise ValueError("Prior published native payloads differ for "+file)
            prior_wire[file]=before;new_wire[file]=after
        cmp=[]
        for i in sorted(set(prior)|set(native_out)):
            old={k:(v[i] if i in prior else (b"",0)) for k,v in prior_wire.items()}
            new={k:(v[i] if i in native_out else (b"",0)) for k,v in new_wire.items()}
            a_dec,a_n=old["scorecards.tsv"];a_fam,a_nf=old["scorecard-sources.tsv"]
            b_dec,b_n=new["scorecards.tsv"];b_fam,b_nf=new["scorecard-sources.tsv"]
            state="added" if not a_n else ("removed" if not b_n else ("unchanged" if (a_dec,a_fam)==(b_dec,b_fam) else "changed"))
            pub_dec,unused=prior_wire["scorecards.tsv"][i]
            pub_fam,pub_nf=prior_wire["scorecard-sources.tsv"][i]
            cmp.append([i,state,a_nf,b_nf,len(a_dec),len(b_dec),len(a_fam),len(b_fam),
                        sha(a_dec) if a_n else "",sha(b_dec) if b_n else "",sha(a_fam) if a_nf else "",sha(b_fam) if b_nf else "",
                        pub_nf,len(pub_dec),len(pub_fam),sha(pub_dec),sha(pub_fam),(pub_dec,pub_fam)!=(b_dec,b_fam)])
        cp=packet/"oracle-integrated-draft-full-corpus-comparison.tsv"
        with cp.open("w",encoding="utf-8",newline="") as out:
            writer=csv.writer(out,delimiter="\t",lineterminator="\n")
            writer.writerow(["id","status","prior_families","current_families","prior_decision_bytes","current_decision_bytes",
                "prior_family_bytes","current_family_bytes","prior_decision_sha256","current_decision_sha256","prior_families_sha256","current_families_sha256",
                "first_published_family_count","first_published_decision_bytes","first_published_family_bytes","first_published_decision_sha256",
                "first_published_families_sha256","changed_vs_first_published"])
            writer.writerows(cmp)
        if git("rev-parse","--verify","HEAD^{commit}").decode().strip()!=revision:
            raise ValueError("Scientific branch changed during native payload comparison")
        result.update(prior_scientific_commit=first_scientific,live_branch_object_verified=revision,
            stock_entry_point=launcher["entry"],stock_launch_utc=launcher["checked_utc"],
            raw_proposed_cards_sha256=sha(card_file.read_bytes()),raw_proposed_families_sha256=sha(family_file.read_bytes()),
            all_payload_pairs_status=dict(Counter(r[1] for r in cmp)),first_published_payload_pairs_verified=len(cmp),
            payload_pairs_changed_vs_first_published=sum(r[-1] for r in cmp),comparison_sha256=sha(cp.read_bytes()))
    (packet/"oracle-integrated-draft.tsv").write_bytes(receipts.read_bytes())
    (packet/"oracle-integrated-draft.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("root",type=Path);p.add_argument("packet",type=Path)
    p.add_argument("--cards",type=int,required=True);p.add_argument("--families",type=int,required=True)
    p.add_argument("--revision",default="cfd091baea45e595f08a715b40ddd5591bdb0aac")
    p.add_argument("--prior",choices=["before-cultural-transfer","before-full-corpus"],default="before-cultural-transfer")
    a=p.parse_args();run(a.root,a.packet,a.cards,a.families,a.revision,a.prior)
