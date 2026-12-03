"""Compare the stock research catalog to the complete reviewed Git tree."""
import csv
import gzip
import hashlib
import io
from collections import Counter, defaultdict
from datetime import datetime
import json
import sqlite3
import subprocess
import sys
from pathlib import Path


def tsv(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source, delimiter="\t"))


def retain_ranked_results(packet, inputs, root, git_paths, changed, searches, target_ids):
    key_fields=("scope","source_kind","route","terms","expected_path")
    key=lambda r: tuple(r[k] for k in key_fields)
    totals={key(r):int(r["total_paths"]) for r in searches}
    with gzip.open(inputs/"git-archive-candidates.tsv.gz","rt",encoding="utf-8",newline="") as stream:
        baseline={(r["id"],r["path"]) for r in csv.DictReader(stream,delimiter="\t")}
    round_dir=inputs.parent.parent
    assessed=defaultdict(set)
    for file,column in [("verdicts.tsv","local_references"),("followup/assessments.tsv","local_reference"),
                        ("followup/scorecard-sources.tsv","local_reference")]:
        for row in tsv(round_dir/file):
            assessed[row["id"]].update(p.partition("#")[0].strip() for p in row[column].split("|"))
    count=Counter()
    leads=defaultdict(set)
    scratch=root/"build"/"round2-open-review"
    if packet != inputs:
        scratch=scratch/packet.relative_to(inputs)
    raw=scratch/"refresh-candidate-paths.tsv"
    outpath=packet/"oracle-refresh-candidates.tsv.gz"
    with raw.open(encoding="utf-8-sig",newline="") as src, outpath.open("wb") as storage, \
            gzip.GzipFile(filename="",mode="wb",fileobj=storage,mtime=0) as z:
        with io.TextIOWrapper(z,encoding="utf-8",newline="") as out:
            read=csv.DictReader(src,delimiter="\t")
            w=csv.writer(out,delimiter="\t",lineterminator="\n")
            w.writerow([*read.fieldnames,"pinned_pair_match","cited_for_reviewed_claim","git_change","git_blob"])
            for row in read:
                k=key(row)
                path=row["path"]
                count[k]+=1
                if k not in totals or int(row["rank"])!=count[k] or path not in git_paths:
                    raise ValueError("An archived ranked result has the wrong snapshot, query or rank")
                ident=row["scope"]
                paired=ident in target_ids
                was=(ident,path) in baseline
                cited=path in assessed.get(ident,set())
                w.writerow([*(row[col] for col in read.fieldnames),
                            ("yes" if was else "no") if paired else "",
                            ("yes" if cited else "no") if paired else "",
                            changed.get(path,""),git_paths[path]])
                if paired and not was and not cited and "/Source-Text/" in path and path.lower().endswith(".txt"):
                    leads[ident,path].add(row["route"])
    if any(count[k]!=n for k,n in totals.items()):
        raise ValueError("Native ranked-result count differs from its completed query")
    with (packet/"oracle-refresh-additional-clinical-leads.tsv").open("w",encoding="utf-8",newline="") as out:
        w=csv.writer(out,delimiter="\t",lineterminator="\n")
        w.writerow(["id","path","git_blob","git_change","retrieval_routes"])
        w.writerows((i,p,git_paths[p],changed.get(p,""),"|".join(sorted(routes)))
                    for (i,p),routes in sorted(leads.items()))
    return {"ranked_candidate_rows":sum(count.values()),"additional_uncited_source_text_pairs":len(leads),
            "ranked_gzip_sha256":hashlib.sha256(outpath.read_bytes()).hexdigest()}


def verify_retrieval(packet, inputs, status, root, git_paths):
    records=tsv(packet/"oracle-refresh-source-reads.tsv")
    exact=tsv(packet/"oracle-refresh-exact-ids.tsv")
    searches=tsv(packet/"oracle-refresh-searches.tsv")
    planned=tsv(packet/"oracle-refresh-query-plan.tsv")
    id_plan=tsv(packet/"oracle-refresh-identifier-plan.tsv")
    fields=("scope","source_kind","terms","expected_path","route")
    search_plan_matches=([tuple(r[k] for k in fields) for r in searches]==[tuple(r[k] for k in fields) for r in planned])
    identifiers_match=({(r["identifier"],r["linked_claims"]) for r in exact}==
        {(r["identifier"],r["linked_claims"]) for r in id_plan} and len(exact)==len(id_plan))
    baseline=tsv(inputs/"oracle-baseline.tsv")
    target_ids={r["id"] for r in baseline}
    foods={r["ingredient"] for r in baseline}
    hits={}
    for entry in exact:
        for path in entry["paths"].split("|"):
            if path:
                hits.setdefault(path,[]).append(entry["identifier"])
    expected={}
    for row in searches:
        if row["expected_path"]:
            expected.setdefault(row["expected_path"],[]).append(row)
    new_sources=[]
    for source in records:
        if not source["change"]:
            continue
        path=source["path"]
        kinds=expected.get(path,[])
        is_cultural="/Cultural-and-Experiential/" in path
        expected_collection="conversations" if "/Conversations/" in path else "cultural"
        valid_role=(source["native_evidence_role"]=="cultural_context"
                    and source["native_cultural_collection"]==expected_collection) if is_cultural else True
        new_sources.append((path,source["change"],source["linked_claims"],source["git_equivalence"],
                            source["matches_physical_bytes"],source["native_cultural_collection"],
                            source["native_evidence_role"],"|".join(sorted(hits.get(path,[]))),
                            "|".join(r["source_kind"] for r in kinds),len(kinds)>0 and
                            all(r["expected_path_found"]=="True" for r in kinds),valid_role))
    with (packet/"oracle-refresh-changed-sources.tsv").open("w",encoding="utf-8",newline="") as out:
        w=csv.writer(out,delimiter="\t",lineterminator="\n")
        w.writerow(["path","git_change","linked_claims","git_equivalence","matches_physical_bytes",
                    "native_cultural_collection","native_evidence_role","matched_exact_identifiers",
                    "native_title_search_categories","matched_all_expected_categories","native_role_matches_path"])
        w.writerows(new_sources)
    all_claims={r["scope"] for r in searches if r["source_kind"]=="all"}
    alias_claims={r["scope"] for r in searches if r["source_kind"]=="source_text" and r["scope"] in target_ids}
    culture={r["scope"] for r in searches if r["source_kind"]=="cultural" and r["scope"] in foods}
    conversations={r["scope"] for r in searches if r["source_kind"]=="conversations" and r["scope"] in foods}
    bad_reads=[r["path"] for r in records if r["error"] or r["matches_physical_bytes"]!="True"
               or r["git_equivalence"] not in ("exact","CRLF-to-LF")]
    bad_searches=sum(r["total_paths"]!=r["retrieved_paths"] or int(r["catalog_revision"])!=status["catalog"]["revision"] for r in searches)
    result={"source_reads":len(records),"source_pages":sum(int(r["pages"]) for r in records),
            "source_bytes":sum(int(r["bytes_read"]) for r in records),"unverified_source_paths":bad_reads,
            "exact_byte_matches":sum(r["git_equivalence"]=="exact" for r in records),
            "verified_CRLF_conversions":sum(r["git_equivalence"]=="CRLF-to-LF" for r in records),
            "distinct_source_identifiers":len(exact),"identifier_plan_matches":identifiers_match,
            "catalog_searches":len(searches),"planned_catalog_searches":len(planned),"ordered_search_plan_matches":search_plan_matches,
            "incomplete_searches":bad_searches,
            "changed_dated_notes":len(new_sources),"added_dated_notes":sum(r[1]=="A" for r in new_sources),
            "modified_dated_notes":sum(r[1]=="M" for r in new_sources),
            "changed_cultural_notes":sum(bool(r[5]) for r in new_sources),
            "changed_notes_with_exact_id_match":sum(bool(r[7]) for r in new_sources),
            "changed_notes_with_failed_category_or_role":[r[0] for r in new_sources if not r[9] or not r[10]],
            "canonical_pair_queries":len(all_claims),"alternate_pair_queries_complete":alias_claims==target_ids,
            "culinary_cultural_queries":len(culture),"culinary_conversation_queries":len(conversations)}
    source_by_path={r["path"]:r for r in records}
    source_controls=[]
    for control in tsv(inputs/"oracle-final-source-controls.tsv"):
        check=source_by_path.get(control["path"],{})
        ok=(check.get("expected_git_blob")==control["expected_git_blob"] and check.get("bytes_read")==control["expected_repaired_bytes"]
            and check.get("physical_sha256")==control["expected_repaired_sha256"] and check.get("returned_text_sha256")==control["expected_repaired_sha256"])
        source_controls.append(dict(path=control["path"],expected_git_blob=control["expected_git_blob"],
                                    native_bytes=check.get("bytes_read"),native_sha256=check.get("returned_text_sha256"),verified=ok))
    result["repaired_source_controls"]=source_controls
    result.update(retain_ranked_results(packet,inputs,root,git_paths,{r[0]:r[1] for r in new_sources},searches,target_ids))
    result["retrieval_verified"]=(all(r["verified"] for r in source_controls) and not bad_reads and not bad_searches and search_plan_matches and identifiers_match and all_claims==target_ids and alias_claims==target_ids
                                  and culture==foods and conversations==foods and
                                  not result["changed_notes_with_failed_category_or_role"])
    (packet/"oracle-refresh-verification.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result))
    return result["retrieval_verified"]


def run(root, revision, packet, inputs=None):
    if inputs is None:
        inputs = packet
    if packet != inputs and packet.parent != inputs:
        raise ValueError("The receipt directory must be an immediate child of the input packet")
    command = ["git","-C",str(root)]
    head = subprocess.check_output([*command,"rev-parse","HEAD"]).decode().strip()
    if head != revision:
        raise ValueError("Checkout revision changed")
    raw = subprocess.check_output([*command,"ls-tree","-rz","--format=%(objectmode)%x09%(objectname)%x09%(path)",
                                   revision,"--","research"])
    tree = [r.decode("utf-8").split("\t",2) for r in raw.split(b"\0") if r]
    git_paths = {p:oid for mode,oid,p in tree if mode in ("100644","100755") and p.lower().endswith((".txt",".md",".tsv"))}
    paths = set(git_paths)
    status = json.loads((packet / "oracle-refresh-status.json").read_text(encoding="utf-8-sig"))
    if status["claims"]["revision"] != revision or not status["catalog"]["ready"]:
        raise ValueError("The stock client did not report this reviewed revision and a ready catalog")
    database = root / "build" / "parkinsons-oracle" / "catalog.sqlite3"
    with sqlite3.connect(database.resolve().as_uri()+"?mode=ro", uri=True) as db:
        db.execute("pragma query_only=on")
        db.execute("begin")
        cat_rev, refreshed, bound = db.execute("select revision,refreshed_at,repo_root from catalog_state").fetchone()
        if Path(bound).resolve()!=root:
            raise ValueError("The SQLite catalog is bound to a different physical checkout")
        docs = {p:(n,error) for p,n,error in db.execute("select path,bytes,read_error from documents")}
    cat = status["catalog"]
    catalog_time=datetime.fromisoformat(refreshed.replace("Z","+00:00"))
    reported_time=datetime.fromisoformat(cat["refreshed_at_utc"].replace("Z","+00:00"))
    if cat_rev != cat["revision"] or catalog_time != reported_time:
        raise ValueError("The catalog changed after the native status response")
    no_source = sorted(paths-docs.keys())
    untracked = sorted(docs.keys()-paths)
    errors = sorted(p for p,(n,error) in docs.items() if error)
    with (packet/"oracle-refresh-inventory-differences.tsv").open("w", newline="", encoding="utf-8") as out:
        writer=csv.writer(out,delimiter="\t",lineterminator="\n")
        writer.writerow(["reason","path"])
        for note,items in [("committed path missing from catalog",no_source),
                           ("catalog path missing from commit",untracked),("native file read error",errors)]:
            writer.writerows((note,p) for p in items)
    value={"reviewed_commit":revision,"research_tree":subprocess.check_output([*command,"rev-parse",revision+":research"]).decode().strip(),
           "catalog_revision":cat_rev,"refreshed_at_utc":refreshed,"bound_to_review_worktree":True,"git_research_entries":len(tree),
           "git_utf8_candidate_paths":len(paths),"catalog_inventoried":len(docs),
           "catalog_indexed":sum(not e for n,e in docs.values()),"catalog_source_bytes":sum(n for n,e in docs.values() if not e),
           "missing_committed_paths":len(no_source),"additional_catalog_paths":len(untracked),
           "read_errors":len(errors),"skipped_reparse_points":cat["skipped_reparse_points"]}
    value["mcp_status_counts_match"]=(len(docs)==cat["inventoried"] and value["catalog_indexed"]==cat["indexed"]
        and value["catalog_source_bytes"]==cat["indexed_source_bytes"] and len(errors)==cat["read_errors"])
    value["matches_full_reviewed_tree"]=(not no_source and not untracked and not errors and
                                         not cat["skipped_reparse_points"] and value["mcp_status_counts_match"])
    (packet/"oracle-refresh-inventory.json").write_text(json.dumps(value,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(value))
    retrieval=verify_retrieval(packet,inputs,status,root,git_paths)
    return value["matches_full_reviewed_tree"] and retrieval


if __name__=="__main__":
    sys.exit(0 if run(Path(sys.argv[1]).resolve(),sys.argv[2],Path(sys.argv[3]).resolve(),
                      Path(sys.argv[4]).resolve() if len(sys.argv) == 5 else None) else 1)
