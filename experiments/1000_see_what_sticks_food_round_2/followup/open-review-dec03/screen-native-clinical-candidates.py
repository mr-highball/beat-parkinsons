"""Prioritize newly retrieved clinical source texts, keeping comparator and mixed-diet studies visible."""
import argparse
import collections
import csv
import gzip
import io
import json
from pathlib import Path
import re
import subprocess

PACKET=Path(__file__).resolve().parent
ROOT=PACKET.parent.parent.parent.parent
ROUND=PACKET.parent.parent


def rows(path):
    opener=gzip.open if path.suffix==".gz" else open
    with opener(path,"rt",encoding="utf-8-sig",newline="") as f:
        yield from csv.DictReader(f,delimiter="\t")


def words(names):
    parts=(re.findall("[a-z0-9]+",v.casefold()) for v in names if v)
    terms=(r"[^a-z0-9]+".join(map(re.escape,p)) for p in parts if p)
    return re.compile(r"(?<![a-z0-9])(?:"+"|".join(terms)+r")(?![a-z0-9])",re.I)


FOOD_BROAD={
    "beef":["beef","ground meat","red meat","meat"],"canola oil":["rapeseed","canola"],
    "almond oil":["almond","almonds"],"avocado oil":["avocado","avocados"],"button mushroom":["button mushrooms","mushroom","mushrooms"],
    "buckwheat groats":["buckwheat"],"barley":["barley grain"],"black beans":["black bean","black beans","black turtle bean"],
    "black-eyed peas":["cowpea","blackeye cowpea"],"black tea":["black tea","brewed tea"],
    "brazil nut":["brazil nuts"],"brussels sprouts":["brussels sprouts","brussel sprouts"]}
ENDPOINT={
    "attention impairment":["attention","attention memory","digit span","attention network task","sustained attention"],
    "executive function impairment":["executive function","Stroop","trail making test","task switching"],
    "depressive symptom severity":["depression rating","Hamilton depression","depressive","PHQ 9","Montgomery Asberg","HAM D"],
    "constipation severity":["constipation","bowel movement","stool frequency","Bristol stool","spontaneous bowel movements","laxation"],
    "daily off time":["wearing off","end of dose","off periods","off state","off duration","off hours","levodopa diary"],
    "swallowing difficulty severity":["dysphagia","swallowing","aspiration","penetration aspiration","videofluoroscopic"],
    "fall frequency":["falls","fall rate","fall incidence"],"freezing of gait frequency":["gait freezing","freezers","FOG Q"],
    "orthostatic lightheadedness severity":["orthostasis","orthostatic symptoms","orthostatic hypotension"],
    "bradykinesia severity":["bradykinesia","akinesia"],"walking slowness":["gait speed","gait velocity","walking speed","ten meter walk"],
    "small handwriting severity":["micrographia","handwriting size"],"anxiety severity":["anxiety","anxiolytic","anxiogenic","elevated plus maze"],
    "pain severity":["analgesia","analgesic","antinociceptive","nociception","writhing","pain score"],
    "fatigue severity":["fatigue severity scale","physical fatigue","fatigability"],"reduced facial expressiveness":["hypomimia","facial masking"],
    "rest tremor severity":["rest tremor","resting tremor","tremor amplitude"],"postural instability severity":["postural stability","postural sway","balance test"],
    "hand dexterity impairment":["pegboard","peg test","manual dexterity"],"shortened stride severity":["stride length","step length"],
    "insomnia severity":["insomnia","Pittsburgh Sleep Quality","sleep onset latency"],"urinary urgency frequency":["overactive bladder","urgency episodes"],
    "daytime sleepiness severity":["somnolence","Epworth"],"olfactory impairment severity":["olfactory identification","olfaction","smell test"],
    "visual hallucination frequency":["visual hallucination","visual hallucinations"]}
PD=re.compile(r"\b(?:parkinson(?:s|ian|ism)?|levodopa|MDS-UPDRS|UPDRS)\b",re.I)
DESIGN=re.compile(r"\b(?:randomi[sz]ed|crossover|cross-over|controlled|trial|cohort|case.control|questionnaire|patients|mice|rats|volunteers|participants)\b",re.I)
EXPOSURE=re.compile(r"\b(?:compar(?:ator|ed|ison)|placebo|control|versus|replaced|substitut\w*|supplement\w*|dietary|intake|consum\w*|servings?|administered|fed|dosed?|meals?|per day|g/d|mg/kg)\b",re.I)
MEASURE=re.compile(r"\b(?:scores?|measur\w*|assess\w*|frequen\w*|reported|ratings?|effect\w*|differ\w*|significan\w*|outcome\w*|compared|unchanged|increased|decreased|subscale|domain|index|baseline)\b",re.I)
REFERENCE=re.compile(r"(?im)^\s*(?:references|bibliography|literature cited)\s*$")


def nearest(matches,indicator,body,window):
    for match in matches:
        if indicator.search(body,max(0,match.start()-window),min(len(body),match.end()+window)):
            return match.start()
    return -1


def main(phase, preview_label=None):
    scoped=phase=="scoped_pairs"
    raw=PACKET/("oracle-scoped_pairs-additional-source-text.tsv.gz" if scoped else "oracle-refresh-additional-clinical-leads.tsv")
    cache=ROOT/"build/round2-open-review"
    outdir=cache if scoped or preview_label else PACKET
    if preview_label:
        if scoped or not re.fullmatch(r"[a-z0-9-]+",preview_label):raise ValueError("Invalid preview label")
        raw=cache/f"{preview_label}-clinical-leads.tsv"
    output_phase=preview_label or phase
    upsert=collections.defaultdict(set)
    prior_pairs=set()
    if not scoped:
        for row in rows(PACKET/"oracle-scoped_pairs-manual-source-screen.tsv"):
            prior_pairs.update((i,row["path"]) for i in row["eligible_claim_ids"].split("|"))
    for r in rows(raw):
        i,p=r["id"],r["path"]
        if (i,p) not in prior_pairs:upsert[p,r["git_blob"]].add(i)
    targets={r["id"]:r for r in rows(PACKET/"oracle-baseline.tsv")}
    foods=collections.defaultdict(set)
    for file,col in ((PACKET/"exposure-terms.tsv","discovery_terms"),(ROUND/"ingredients.tsv","aliases")):
        for r in rows(file):foods[r["ingredient"].casefold()].update([r["ingredient"],*(r.get(col) or "").split("|")])
    food_patterns={f:words(v|set(FOOD_BROAD.get(f,[]))) for f,v in foods.items()}
    symptoms={}
    for r in rows(ROUND/"symptoms.tsv"):
        s=r["symptom"];terms=[s,*(r.get("aliases") or "").split("|"),*ENDPOINT.get(s,[])]
        if s=="daily off time":terms=ENDPOINT[s]
        symptoms[s]=words(terms)
    proc=subprocess.Popen(["git","-C",str(ROOT),"cat-file","--batch"],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    keys=["group","id","ingredient","symptom","path","git_blob","route","exposure_offset","endpoint_offset",
          "disease_in_bibliographic_metadata","food_in_bibliographic_metadata","endpoint_in_bibliographic_metadata","pmid","doi","title"]
    counts=collections.Counter();copy_count=0
    with (outdir/f"oracle-{output_phase}-secondary-triage.tsv.gz").open("wb") as raw_out, gzip.GzipFile(filename="",fileobj=raw_out,mode="wb",mtime=0) as gz, (outdir/f"oracle-{output_phase}-primary-screen-queue.tsv").open("w",encoding="utf-8",newline="") as lead:
        with io.TextIOWrapper(gz,encoding="utf-8",newline="") as all_out:
            w=csv.writer(all_out,delimiter="\t",lineterminator="\n");priority=csv.writer(lead,delimiter="\t",lineterminator="\n");w.writerow(keys);priority.writerow(keys)
            for (path,oid),ids in sorted(upsert.items()):
                proc.stdin.write((oid+"\n").encode());proc.stdin.flush()
                h=proc.stdout.readline().decode().split()
                if len(h)!=3 or h[:2]!=[oid,"blob"]:raise ValueError("Source changed")
                n=int(h[2]);data=proc.stdout.read(n)
                if len(data)!=n or proc.stdout.read(1)!=b"\n":raise ValueError("Incomplete source")
                body=data.decode("utf-8-sig");head=body[:16384]
                metadata={k.lower():" ".join(v.split()) for k,v in re.findall(r"(?im)^(Title|PMID|DOI)\s*:\s*([^\r\n]+)",head)}
                title=metadata.get("title","")
                bibliographic=title+" "+Path(path).stem
                boundary=REFERENCE.search(body,400)
                if boundary:body=body[:boundary.start()]
                pd_title=bool(PD.search(bibliographic));design=bool(DESIGN.search(body))
                for i in sorted(ids):
                    c=targets[i];food=food_patterns[c["ingredient"].casefold()];end=symptoms[c["symptom"]]
                    f_title=bool(food.search(bibliographic));e_title=bool(end.search(bibliographic))
                    f=list(food.finditer(body));s=list(end.finditer(body))
                    if not f or not s:
                        reason="no defined food or clinical endpoint in the body"
                        fx=f[0].start() if f else -1;ex=s[0].start() if s else -1
                    else:
                        fx=nearest(f,EXPOSURE,body,180);ex=nearest(s,MEASURE,body,180);near=nearest(f,end,body,550)
                        if f_title and e_title:reason="food and endpoint named in bibliographic metadata"
                        elif design and fx>=0 and ex>=0 and (pd_title or e_title or f_title):
                            reason="study reports a food exposure or control and a measured endpoint"
                        elif design and fx>=0 and ex>=0 and near>=0:
                            reason="nearby specified exposure or control and measured endpoint"
                        else:
                            reason="no study-specific intervention or outcome connection identified"
                    top=reason.startswith(("food and","study reports","nearby"))
                    group="A" if int(i)<=193 else "B" if int(i)<=399 else "C" if int(i)<=612 else "D" if int(i)<=828 else "E"
                    item=[group,i,c["ingredient"],c["symptom"],path,oid,reason,fx,ex,int(pd_title),int(f_title),int(e_title),metadata.get("pmid",""),metadata.get("doi",""),title]
                    w.writerow(item);counts[reason]+=1
                    if top:priority.writerow(item);copy_count+=1
    proc.stdin.close()
    if proc.wait():raise ValueError("Git source review failed")
    summary={"phase":phase,"new_source_paths_checked":len(upsert),"new_source_claim_pairs":sum(counts.values()),"priority_source_claim_pairs":copy_count,"screening_routes":counts,"previously_scoped_pairs_available_to_exclude":len(prior_pairs)}
    (outdir/f"oracle-{output_phase}-secondary-triage.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(summary))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("phase",choices=["scoped_pairs","refresh"])
    p.add_argument("--preview-label");a=p.parse_args();main(a.phase,a.preview_label)
