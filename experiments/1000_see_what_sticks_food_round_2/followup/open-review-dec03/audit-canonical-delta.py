"""Read-only Round 2 canonical delta audit. Use --save to write its JSON receipt only."""
import argparse
import csv
import hashlib
import io
import json
import subprocess
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

PACKET = Path(__file__).resolve().parent
ROUND = PACKET.parent.parent
ROOT = ROUND.parent.parent
PREFIX = ROUND.relative_to(ROOT).as_posix() + "/"
BASE = "cfd091baea45e595f08a715b40ddd5591bdb0aac"
IDS = {f"{i:04d}" for i in range(1, 1001)}
TABLES = {
    "verdicts.tsv": ("id",),
    "followup/scorecards.tsv": ("id",),
    "followup/research-status.tsv": ("id",),
    "followup/assessments.tsv": ("id", "study"),
    "followup/scorecard-sources.tsv": ("id", "family"),
    "queries.tsv": ("query_id",),
}
FROZEN = ("freeze.tsv", "freeze.sha256", "input-hashes.sha256", "ingredients.tsv",
          "symptoms.tsv", "additional-ingredients.tsv", "assigned-pairs.tsv",
          "seed.txt", "series-pairs.tsv", "series-pairs.sha256")
PREFIX_FIELDS = (("ID","id"),("Category","category"),("Ingredient","ingredient"),
                 ("Preparation","preparation"),("Symptom","symptom"),("Direction","direction"),
                 ("Statement","statement"))
SUFFIX_FIELDS = (("Verdict","verdict"),("Confidence","confidence"),("Rationale","rationale"),
                 ("Local references","local_references"),("Search record","search_record"))

def git(*args, content=None):
    return subprocess.check_output(["git", *args],cwd=ROOT,input=content)

def batch_read(revision, paths):
    stream=io.BytesIO(git("cat-file","--batch",content="".join(f"{revision}:{k}\n" for k in paths).encode()))
    blobs={}
    for key in paths:
        fields=stream.readline().split()
        if len(fields)!=3 or fields[1]!=b"blob":
            raise ValueError(f"Missing {revision}:{key}")
        blobs[key]=stream.read(int(fields[2]))
        if stream.read(1)!=b"\n":
            raise ValueError(f"Invalid Git blob framing for {key}")
    return blobs

def sha(data):
    return hashlib.sha256(data).hexdigest()

def count(counter):
    return dict(sorted(counter.items()))

def ids(values):
    """Represent IDs compactly, without losing the identities of changed records."""
    runs=[]
    for n in sorted(int(k) for k in values):
        if runs and runs[-1][1]==n-1:
            runs[-1][1]=n
        else:
            runs.append([n,n])
    return ",".join(f"{a:04d}" if a==b else f"{a:04d}-{b:04d}" for a,b in runs)

def table(data):
    reader=csv.DictReader(io.StringIO(data.decode("utf-8-sig")),delimiter="\t",quoting=csv.QUOTE_NONE)
    rows=list(reader)
    if not reader.fieldnames or any(None in r or None in r.values() for r in rows):
        raise ValueError("Malformed canonical TSV")
    return reader.fieldnames,rows

def indexed(rows,keys):
    out={}
    for row in rows:
        k=tuple(row[v] for v in keys)
        if not all(k) or k in out:
            raise ValueError(f"Duplicate or empty key {k}")
        out[k]=row
    return out

def claim(key):
    return key[0].split("-",1)[0]

def fields_by_id(rows):
    return {r["id"]:r for r in rows}

def statement_snapshot(paths):
    def fetch(key):
        return key,(ROOT/key).read_bytes()
    with ThreadPoolExecutor(max_workers=12) as worker:
        return dict(worker.map(fetch,paths))

def sources_snapshot(revision,paths,expected=None,normalized=None):
    """Check linked archive blobs by object ID, without reproducing licensed text."""
    if revision:
        text=git("cat-file","--batch-check=%(objectname)",content="".join(f"{revision}:{k}\n" for k in paths).encode()).decode().splitlines()
        return {k:v if len(v)==40 else None for k,v in zip(paths,text,strict=True)}
    def fetch(key):
        path=ROOT/key
        if not path.is_file():
            return key,None
        data=path.read_bytes()
        digest=lambda value:hashlib.sha1(f"blob {len(value)}\0".encode()+value).hexdigest()
        raw=digest(data)
        if expected is not None and raw!=expected.get(key) and b"\r\n" in data:
            canonical=digest(data.replace(b"\r\n",b"\n"))
            if canonical==expected.get(key):
                if normalized is not None:normalized.add(key)
                return key,canonical
        return key,raw
    with ThreadPoolExecutor(max_workers=8) as worker:
        return dict(worker.map(fetch,paths))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision",help="Compare a committed Git revision; default compares installed physical files.")
    parser.add_argument("--self-test",action="store_true",help="Exercise comparisons with the archived baseline on both sides.")
    parser.add_argument("--save",action="store_true",help="Save the dedicated review receipt. Disallowed for self-tests.")
    args=parser.parse_args()
    if args.self_test and (args.revision or args.save):
        parser.error("--self-test cannot be combined with --revision or --save")
    revision=BASE if args.self_test else (git("rev-parse","--verify",args.revision+"^{commit}").decode().strip() if args.revision else None)
    statements=["statements/"+i+".txt" for i in sorted(IDS)]
    names=[*FROZEN,*TABLES,"results-summary.tsv",*statements]
    paths=[PREFIX+n for n in names]
    def review_metadata(name):
        path=PACKET/name
        if revision:
            key=path.relative_to(ROOT).as_posix()
            return batch_read(revision,[key])[key]
        return path.read_bytes()
    original=batch_read(BASE,paths)
    current=batch_read(revision,paths) if revision else statement_snapshot(paths)
    older=lambda n:original[PREFIX+n]
    newer=lambda n:current[PREFIX+n]
    out={"baseline_revision":BASE,"reviewed_input":revision or "installed working-tree bytes","head_at_read":git("rev-parse","HEAD").decode().strip(),
         "checked_utc":datetime.now(timezone.utc).isoformat(timespec="seconds"),"errors":[]}
    errors=out["errors"]
    old={n:table(older(n))[1] for n in TABLES}
    new={n:table(newer(n))[1] for n in TABLES}
    freeze=fields_by_id(table(older("freeze.tsv"))[1])
    base_ver=fields_by_id(old["verdicts.tsv"])
    eligible={i for i,r in base_ver.items() if r["verdict"]=="Unknown"}
    outside=IDS-eligible
    if set(freeze)!=IDS or len(eligible)!=886 or len(outside)!=114:
        raise ValueError("Unexpected frozen IDs or baseline cohort")
    out["cohort"]={"baseline_unknown":len(eligible),"baseline_other":len(outside),"all":len(IDS)}
    bad_freeze=[n for n in FROZEN if newer(n)!=older(n)]
    out["frozen_inputs"]={"byte_identical":len(FROZEN)-len(bad_freeze),"changed":bad_freeze,"freeze_sha256":sha(newer("freeze.tsv"))}
    if bad_freeze:errors.append("Frozen inputs changed")
    out["table_changes"]={}
    changed_any=set()
    changed_clinical=set()
    for n,keys in TABLES.items():
        if table(older(n))[0]!=table(newer(n))[0]:
            errors.append("Changed header in "+n)
        a,b=indexed(old[n],keys),indexed(new[n],keys)
        added,removed=b.keys()-a.keys(),a.keys()-b.keys()
        modified={k for k in a.keys()&b.keys() if a[k]!=b[k]}
        altered_ids={claim(k) for k in added|removed|modified}
        old_ids,new_ids={claim(k) for k in a},{claim(k) for k in b}
        if not new_ids<=IDS or not old_ids<=IDS:errors.append("Foreign ID in "+n)
        if n not in ("followup/assessments.tsv","followup/scorecard-sources.tsv") and new_ids!=IDS:
            errors.append("Incomplete ID coverage in "+n)
        if altered_ids & outside:errors.append("Out-of-cohort record changed in "+n)
        if n=="queries.tsv" and set(added|removed|modified):errors.append("Original research query rows changed")
        changed_any.update(altered_ids)
        if n not in ("followup/research-status.tsv","queries.tsv"):
            changed_clinical.update(altered_ids)
        out["table_changes"][n]={"baseline_rows":len(a),"reviewed_rows":len(b),"identical_rows":len(a.keys()&b.keys())-len(modified),
            "added_rows":len(added),"removed_rows":len(removed),"modified_rows":len(modified),
            "modified_fields":count(Counter(f for k in modified for f in a[k] if a[k][f]!=b[k][f])),
            "changed_claim_count":len(altered_ids),"identical_claim_count":len(IDS-altered_ids),
            "changed_claim_ids":ids(altered_ids),"outside_unchanged_rows":sum(claim(k) in outside and k in b and a[k]==b[k] for k in a),
            "outside_changed_ids":ids(altered_ids&outside),"sha256":sha(newer(n))}
    ver=fields_by_id(new["verdicts.tsv"])
    card=fields_by_id(new["followup/scorecards.tsv"])
    changed_statements=set()
    bad_prefix=set()
    bad_render=set()
    original_bad_render=set()
    for i in IDS:
        name="statements/"+i+".txt"
        if older(name)!=newer(name):changed_statements.add(i)
        prefix=[f"{label}: {freeze[i][field]}" for label,field in PREFIX_FIELDS]
        for blob,decision,problems in ((older(name),base_ver,original_bad_render),(newer(name),ver,bad_render)):
            lines=blob.decode("utf-8-sig").splitlines()
            if lines[:7]!=prefix:bad_prefix.add(i)
            expected=[f"{label}: {decision[i][field]}" for label,field in SUFFIX_FIELDS]
            if lines[7:]!=expected:problems.add(i)
    out["statements"]={"baseline_frozen_prefixes":len(IDS),"prefixes_matching_both_snapshots":len(IDS-bad_prefix),
        "changed_whole_files":len(changed_statements),"unchanged_whole_files":len(IDS-changed_statements),
        "changed_ids":ids(changed_statements),"outside_byte_identical":len(outside-changed_statements),
        "baseline_suffix_mismatch":ids(original_bad_render),"reviewed_suffix_mismatch":ids(bad_render)}
    if bad_prefix or changed_statements&outside or bad_render:errors.append("Rendered statement mismatch")
    out["claim_deltas"]={"any_canonical_data_or_statement":len(changed_any|changed_statements),
        "unchanged_all_data_and_statements":len(IDS-(changed_any|changed_statements)),
        "evidence_decision_or_families_or_assessments_changed":len(changed_clinical),
        "evidence_unchanged":len(IDS-changed_clinical),"outside_all_intact":len(outside-(changed_any|changed_statements))}
    allrefs=set()
    for t,col in (("verdicts.tsv","local_references"),("followup/assessments.tsv","local_reference"),("followup/scorecard-sources.tsv","local_reference")):
        for r in old[t]:
            if r["id"] in outside:
                allrefs.update(k for k in r[col].split("|") if k)
    unique_locators=len(allrefs)
    anchored_locators=sorted(k for k in allrefs if "#" in k)
    allrefs=sorted({k.split("#",1)[0] for k in allrefs})
    src0=sources_snapshot(BASE,allrefs)
    converted=set()
    src1=sources_snapshot(revision,allrefs,expected=src0,normalized=converted)
    missing=[s for s in allrefs if src1[s] is None]
    altered=[s for s in allrefs if src1[s] is not None and src0[s]!=src1[s]]
    tracked={}
    if altered:
        audit_name="source-provenance-audit.tsv"
        if revision and not args.self_test:
            key=(PACKET/audit_name).relative_to(ROOT).as_posix()
            audit_blob=batch_read(revision,[key])[key]
        else:
            audit_blob=(PACKET/audit_name).read_bytes()
        for row in table(audit_blob)[1]:
            if row["path_change_at_cfd091bae"]=="addendum to tracked file":
                tracked[row["local_reference"]]=row
    explained=[{"path":s,"baseline_blob":src0[s],"reviewed_blob":src1[s],
          "primary_identifier":tracked[s]["primary_identifier"],"documented_change":tracked[s]["issue_or_correction"]}
               for s in altered if s in tracked]
    unexplained=[s for s in altered if s not in tracked]
    out["outside_referenced_archive"]={"unique_locators":unique_locators,"anchored_locators":anchored_locators,
        "distinct_physical_paths":len(allrefs),"verified_identical_git_content":len(allrefs)-len(missing)-len(altered),
        "matching_exact_stored_bytes":len(allrefs)-len(missing)-len(altered)-len(converted),
        "matching_after_checkout_crlf_normalization":len(converted),
        "unavailable_in_reviewed_input":missing,"documented_shared_source_addenda":explained,"unexplained_changes":unexplained}
    if missing or unexplained:errors.append("Referenced archive content unavailable or includes unexplained changes")
    observed=defaultdict(list)
    for row in new["followup/scorecard-sources.tsv"]:
        observed[row["id"]].append(row["observed_effect"])
    out["direction_and_outcomes"]={}
    out["last_checked_and_status"]={}
    for group,subset in (("all",IDS),("baseline_unknown",eligible),("baseline_other",outside)):
        cross=Counter((freeze[i]["direction"],card[i]["symptom_effect"],ver[i]["verdict"]) for i in subset)
        unknown={i for i in subset if ver[i]["verdict"]=="Unknown"}
        signatures=Counter(tuple(sorted(set(observed[i]))) for i in unknown)
        signed={i for i in subset if ver[i]["verdict"]!="Unknown"}
        incompatible=[]
        for i in signed:
            ease,worse=card[i]["symptom_effect"]=="eases",card[i]["symptom_effect"]=="worsens"
            matches=(freeze[i]["direction"]=="reduces" and ease) or (freeze[i]["direction"]=="worsens" and worse)
            if not (ease or worse) or (ver[i]["verdict"] in ("True","Maybe True"))!=matches:
                incompatible.append(i)
        if incompatible:errors.append("Signed verdict and symptom direction inconsistent in "+group)
        out["direction_and_outcomes"][group]={"claims":len(subset),"signed":len(signed),"unknown":len(unknown),
            "frozen_direction__clinical_direction__published_verdict":count(Counter({" | ".join(k):v for k,v in cross.items()})),
            "counts_by_frozen_category":count(Counter(freeze[i]["category"] for i in subset)),
            "category__frozen_direction__verdict":count(Counter(" | ".join((freeze[i]["category"],freeze[i]["direction"],ver[i]["verdict"])) for i in subset)),
            "signed_incompatible":ids(incompatible),"unknown_families_by_raw_observed_effect":count(Counter(v for i in unknown for v in observed[i])),
            "unknown_claims_with_each_observed_effect_overlapping":count(Counter(v for i in unknown for v in set(observed[i]))),
            "unknown_claims_by_exact_observed_effect_set_disjoint":count(Counter({" + ".join(k) or "no_families":v for k,v in signatures.items()})),
            "unknown_with_both_easing_and_worsening_families":sum({"eases","worsens"}<=set(observed[i]) for i in unknown)}
        for tag,data in (("baseline",old),("reviewed",new)):
            status=[r for r in data["followup/research-status.tsv"] if r["id"] in subset]
            out["last_checked_and_status"][group+" "+tag]=count(Counter(" | ".join(r[f] for f in ("last_checked_utc","research_status","lab_clinical_checked","cultural_checked","scorecard_checked")) for r in status))
    if not args.self_test:
        provenance=table(review_metadata("source-provenance-audit.tsv"))[1]
        mapping=table(review_metadata("source-claim-map.tsv"))[1]
        notes={r["local_reference"]:r for r in provenance}
        branches={r["local_reference"]:r for r in mapping}
        if set(notes)!=set(branches) or len(notes)!=len(provenance) or len(branches)!=len(mapping):
            errors.append("Dated source note map and provenance disagree")
        keys=sorted(notes)
        older_notes=sources_snapshot(BASE,keys)
        input_notes=sources_snapshot(revision,keys,expected=older_notes)
        if revision:
            lengths={k:len(v) for k,v in batch_read(revision,keys).items()}
        else:
            lengths={k:(ROOT/k).stat().st_size if (ROOT/k).is_file() else 0 for k in keys}
        cited=defaultdict(set)
        family_cited=defaultdict(set)
        for name,dest in (("followup/assessments.tsv",cited),("followup/scorecard-sources.tsv",family_cited)):
            for row in new[name]:
                for ref in row["local_reference"].split("|"):
                    dest[ref.split("#",1)[0]].add(row["id"])
        problems=[]
        for key in keys:
            n=notes[key]
            join=branches.get(key,{})
            actual_new=older_notes[key] is None
            if input_notes[key] is None or not lengths[key] or not n["primary_identifier"] or not n["public_locator"] or not n["first_public_date_or_precision"] or actual_new!=(n["path_change_at_cfd091bae"]=="new file"):
                problems.append(key)
            if set(filter(None,join.get("eligible_claim_study_ids","").split("|")))!=cited[key]&eligible or set(filter(None,join.get("eligible_source_family_ids","").split("|")))!=family_cited[key]&eligible:
                problems.append(key)
            if not cited[key]&eligible and not family_cited[key]&eligible and not join.get("eligible_companion_only_ids"):
                problems.append(key)
        out["dated_source_notes"]={"paths":len(keys),"new_in_baseline_comparison":sum(v is None for v in older_notes.values()),
            "existing_updated":sum(older_notes[k] is not None and input_notes[k]!=older_notes[k] for k in keys),
            "nonempty_files":sum(bool(v) for v in lengths.values()),"notes_cited_by_eligible_assessments":sum(bool(cited[k]&eligible) for k in keys),
            "notes_cited_by_eligible_families":sum(bool(family_cited[k]&eligible) for k in keys),"companion_only":sum(not (cited[k]|family_cited[k])&eligible for k in keys),
            "verified_eligible_source_map_and_provenance":not problems,"problem_paths":sorted(set(problems))}
        if problems:errors.append("Dated source note identity, coverage, or comparison mismatch")
    bad_summary=[]
    for row in table(newer("results-summary.tsv"))[1]:
        if row["stage"]!="final":
            continue
        number=sum((row["category"]=="all" or fr["category"]==row["category"]) and
                   (row["direction"]=="all" or fr["direction"]==row["direction"]) and
                   ver[i]["verdict"]==row["verdict"] for i,fr in freeze.items())
        if number!=int(row["count"]):bad_summary.append([row["category"],row["direction"],row["verdict"],row["count"],number])
    out["final_results_summary_mismatches"]=bad_summary
    if bad_summary:errors.append("Published results-summary.tsv final rows disagree with per-claim verdicts")
    fingerprint=hashlib.sha256()
    for path in sorted(paths):
        fingerprint.update(path.encode()+b"\0"+hashlib.sha256(current[path]).digest())
    out["canonical_snapshot_sha256"]=fingerprint.hexdigest()
    out["pass"]=not errors
    if args.save:
        destination=PACKET/("canonical-delta-audit-committed.json" if revision else "canonical-delta-audit.json")
        destination.write_text(json.dumps(out,indent=2,ensure_ascii=False)+"\n",encoding="utf8",newline="\n")
    print(json.dumps({"pass":out["pass"],"errors":errors,"claims":out["cohort"],"diffs":out["claim_deltas"],"outside_archive":out["outside_referenced_archive"],"render":out["statements"]} if args.self_test else out,ensure_ascii=True,indent=2))
    return bool(errors)

if __name__=="__main__":
    raise SystemExit(main())
