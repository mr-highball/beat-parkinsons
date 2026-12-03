"""Validate complete Round 3 scorecard-family payloads through the repository's stock stdio MCP."""
import argparse
import csv
import hashlib
import io
import json
import os
import shutil
import subprocess
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

SCHEMA = "experiments/1000_see_what_sticks_food_round_3/"
ENTRY = "experiments/tools/parkinsons-oracle/serve.ps1"

def utc():
    return datetime.now(timezone.utc).isoformat()

def digest(b):
    return hashlib.sha256(b).hexdigest()

def table(data):
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig")), delimiter="\t"))

def payloads(data):
    lines = data.decode("utf-8-sig").replace("\r\n","\n").splitlines()
    groups = defaultdict(list)
    for line in lines[1:]:
        if line:
            groups[line.split("\t",1)[0]].append(line)
    return lines[0],groups

def atomic_write(path, data):
    pending = path.with_suffix(path.suffix+".pending")
    pending.write_bytes(data)
    os.replace(pending,path)

class Client:
    def __init__(self, root, out):
        self.calls = 0
        self.log = (out/"validator-stderr.log").open("ab")
        self.proc = subprocess.Popen([shutil.which("pwsh"), "-NoLogo","-NoProfile","-NonInteractive","-File",str(root/ENTRY)],
                                     cwd=root,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=self.log)
        self.initialize = self.rpc("initialize", dict(protocolVersion="2025-03-26",capabilities={},clientInfo={"name":"round3-scorecard-verification","version":"1"}))
        self.proc.stdin.write(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
        self.proc.stdin.flush()
        self.tools = {x["name"] for x in self.rpc("tools/list",{})["tools"]}

    def rpc(self,method,params):
        self.calls += 1
        request = dict(jsonrpc="2.0",id=self.calls,method=method,params=params)
        self.proc.stdin.write((json.dumps(request,ensure_ascii=False)+"\n").encode())
        self.proc.stdin.flush()
        raw = self.proc.stdout.readline()
        if not raw:
            raise RuntimeError("Stock MCP ended before response "+str(self.calls))
        response = json.loads(raw)
        if response.get("id") != self.calls or "error" in response:
            raise ValueError(response)
        return response["result"]

    def call(self,name,args):
        if name not in self.tools:
            raise ValueError("Required stock tool unavailable "+name)
        value = self.rpc("tools/call",{"name":name,"arguments":args})
        if value.get("isError"):
            raise ValueError(name+" "+str(value)[:1300])
        return json.loads(value["content"][0]["text"])

    def close(self):
        self.proc.stdin.close()
        code = self.proc.wait()
        self.log.close()
        if code:
            raise RuntimeError("Stock MCP exit "+str(code))

def run(root, revision, phase, out, proposals=None):
    root,out = root.resolve(),out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    def git(*args):
        return subprocess.check_output(["git","-C",str(root),*args])
    def pinned(path):
        return git("show",revision+":"+path)
    def readtable(path):
        return {r["id"]:r for r in table(pinned(SCHEMA+path))}
    def guard():
        if git("rev-parse","HEAD").decode().strip()!=revision:
            raise RuntimeError("Requested revision differs from the physical checkout")
    guard()
    begin = utc()
    cards = readtable("followup/scorecards.tsv")
    verdicts = readtable("verdicts.tsv")
    statuses = readtable("followup/research-status.tsv")
    frozen = readtable("freeze.tsv")
    eligible = set(readtable("followup/open-review-dec03/baseline.tsv"))
    controls = set(readtable("followup/open-review-dec03/directional-controls.tsv"))
    if (len(eligible),len(controls),len(frozen))!=(906,94,1000) or eligible & controls or eligible|controls!=set(frozen):
        raise ValueError("Frozen or baseline scope changed")
    if phase=="draft":
        if proposals is None:raise ValueError("Supply complete-family proposed decision and family files.")
        decision_bytes = (proposals/"proposed-scorecards.tsv").read_bytes()
        family_bytes = (proposals/"proposed-scorecard-sources.tsv").read_bytes()
    else:
        decision_bytes = pinned(SCHEMA+"followup/scorecards.tsv")
        family_bytes = pinned(SCHEMA+"followup/scorecard-sources.tsv")
    dh,decs = payloads(decision_bytes)
    fh,fams = payloads(family_bytes)
    if any(len(rs)!=1 for rs in decs.values()) or set(fams)-set(decs):
        raise ValueError("Orphan or duplicate proposed decisions/families")
    if phase=="draft" and not set(decs)<=eligible:
        raise ValueError("Draft outside the baseline review cohort")
    if phase=="committed" and set(decs)!=set(frozen):
        raise ValueError("Committed native replay must include all 1,000 cards")
    complete_by_id = {r["id"]:r for r in table(decision_bytes)}
    client = Client(root,out)
    rows = []
    footprint = []
    try:
        overall = client.call("oracle_evidence_rubric",{})
        if overall.get("revision")!=revision:
            raise ValueError("Stock server claims revision differs")
        effects = {}
        if phase=="committed":
            backlog = client.call("oracle_backlog",{})
            rn = next(x for x in backlog["rounds"] if x["round"]==3)
            if rn["frozen"]!=1000 or rn["v1_scorecards"]!=1000:
                raise ValueError("Native Round 3 backlog has unexpected counts")
            filt = client.call("oracle_filter_options",{})
            ingredients = {x["value"]:x["preparations"] for x in filt["ingredients"]}
            known_symptoms = {x["value"] for x in filt["symptoms"]}
            for symptom in sorted({r["symptom"] for r in frozen.values()}):
                if symptom not in known_symptoms:
                    raise ValueError("Missing selectable symptom "+symptom)
                reply = client.call("oracle_ingredient_effects",{"symptoms":[symptom]})
                if reply["revision"]!=revision or reply["ingredient_count"]!=len(ingredients):
                    raise ValueError("Ingredient effects snapshot mismatch")
                reported = {}
                present = set(reply["unresolved"])
                for bucket in ("may_ease","may_worsen","mixed"):
                    for food in reply[bucket]:
                        present.add(food["ingredient"])
                        for finding in food["findings"]:
                            if finding["round"]==3:
                                reported[finding["claim_id"]] = finding
                for i,f in frozen.items():
                    if f["symptom"]!=symptom:continue
                    if f["ingredient"] not in present or f["preparation"] not in ingredients[f["ingredient"]]:
                        raise ValueError("Ingredient/preparation missing for "+i)
                    finding = reported.get(i)
                    if finding and (finding["preparation"]!=f["preparation"] or finding["symptom"]!=symptom or not finding["local_reference"]):
                        raise ValueError("Incomplete directional client finding for "+i)
                    effects[i] = finding["trend"] if finding else "none"
        for i in sorted(decs):
            rub = client.call("oracle_evidence_rubric",{"round":3,"id":i})
            if rub["revision"]!=revision or rub["review_status"]!="recorded":
                raise ValueError("Missing stored native rubric for "+i)
            decision = "\n".join([dh,*decs[i]])
            families = "\n".join([fh,*fams[i]])
            checked = client.call("oracle_check_scorecard",{"round":3,"id":i,"revision":revision,"decision_tsv":decision,"sources_tsv":families})
            if checked["revision"]!=revision or checked["review_status"]!="valid_draft":
                raise ValueError("Invalid native scorecard "+i+" "+str(checked)[:1500])
            score = checked["scorecard"]
            counts = checked["family_counts"]
            if score["tier"]!=complete_by_id[i]["tier"] or score["symptom_effect"]!=complete_by_id[i]["symptom_effect"] or sum(counts[x] for x in ("eases","worsens","context","uncertain"))!=len(fams[i]):
                raise ValueError("Native family count, effect or tier differs for "+i)
            rec = dict(id=i,revision=revision,rubric_version=rub["rubric_version"],published_status=rub["review_status"],published_verdict=rub["published_verdict"],draft_status=checked["review_status"],expected_verdict=score["expected_verdict"],client_symptom_effect=effects.get(i,""),score_anchor=score["score_anchor"],easing_families=counts["eases"],worsening_families=counts["worsens"],context_families=counts["context"],uncertain_families=counts["uncertain"],decision_tsv_sha256=digest(decision.encode()),sources_tsv_sha256=digest(families.encode()))
            if phase=="committed":
                claim = client.call("oracle_claim",{"round":3,"id":i,"assessment_limit":1,"include_culture":False})
                canonical = verdicts[i]
                expected_display = "Unknown (Researched)" if canonical["verdict"]=="Unknown" and statuses[i]["research_status"]=="researched" else canonical["verdict"]
                if not (claim["revision"]==revision and claim["claim_id"]==i and claim["statement"]==frozen[i]["statement"] and claim["verdict"]==canonical["verdict"]==score["expected_verdict"]==rub["published_verdict"] and claim["display_verdict"]==expected_display and claim["research_status"]==statuses[i]["research_status"] and Decimal(str(claim["confidence"]))==Decimal(canonical["confidence"])==Decimal(str(score["score_anchor"])) and score["symptom_effect"]==effects[i]==cards[i]["symptom_effect"] and rub["scorecard"]["tier"]==cards[i]["tier"]):
                    raise ValueError("Stock publication or frozen display mismatch for "+i)
                rec.update(review_group="baseline Unknown review cohort" if i in eligible else "outside eligible review cohort",canonical_verdict=canonical["verdict"],display_verdict=expected_display,research_status=statuses[i]["research_status"],confidence=claim["confidence"],research_tier=score["tier"])
            rows.append(rec)
            if len(rows)%100==0:
                atomic_write(out/"progress.json",json.dumps(dict(utc=utc(),count=len(rows),total=len(decs),phase=phase)).encode())
        guard()
        if phase=="draft" and ((proposals/"proposed-scorecards.tsv").read_bytes()!=decision_bytes or (proposals/"proposed-scorecard-sources.tsv").read_bytes()!=family_bytes):
            raise ValueError("Proposal bytes changed during stock replay")
        for r in rows:
            i=r["id"]
            for title,header,group in (("decision_tsv_sha256",dh,decs),("sources_tsv_sha256",fh,fams)):
                replay=(header+"\n"+"\n".join(group[i]) if group[i] else header).encode()
                if digest(replay)!=r[title]:
                    raise ValueError("Independent payload digest mismatch for "+i)
        def save_table(filename,values):
            buf = io.StringIO(newline="")
            wr = csv.DictWriter(buf,fieldnames=list(values[0]),delimiter="\t",lineterminator="\n")
            wr.writeheader()
            wr.writerows(values)
            data = buf.getvalue().encode()
            atomic_write(out/filename,data)
            footprint.append({"file":filename,"rows":len(values),"sha256":digest(data)})
        if phase=="draft":
            save_table("oracle-draft-checks.tsv",rows)
        else:
            save_table("oracle-committed.tsv",[r for r in rows if r["id"] in eligible])
            save_table("oracle-controls.tsv",[r for r in rows if r["id"] in controls])
        meta=dict(phase=phase,revision=revision,stock_entry=ENTRY,stock_protocol=client.initialize["protocolVersion"],started=begin,finished=utc(),native_requests=client.calls,reviewed_cards=len(rows),submitted_family_rows=sum(len(x) for x in fams.values()),native_valid_drafts=len(rows),file_sha256={"decisions":digest(decision_bytes),"complete_families":digest(family_bytes)},expected_verdicts=dict(Counter(r["expected_verdict"] for r in rows)),outputs=footprint)
        atomic_write(out/"verification.json",(json.dumps(meta,indent=2)+"\n").encode())
    finally:
        client.close()

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",type=Path,required=True)
    p.add_argument("--revision",required=True)
    p.add_argument("--phase",choices=["draft","committed"],required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--proposals",type=Path)
    a=p.parse_args()
    run(a.repo,a.revision,a.phase,a.out,a.proposals)
