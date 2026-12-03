"""Verify installed paper headers and account for every intentionally excluded native lookup."""
import argparse
import csv
import json
from pathlib import Path

def records(file):
    with file.open(encoding="utf-8-sig",newline="") as stream:
        return list(csv.DictReader(stream,delimiter="\t"))

def write(file,values):
    with file.open("w",encoding="utf-8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(values[0]),delimiter="\t",lineterminator="\n")
        writer.writeheader()
        writer.writerows(values)

def main(inputs,receipts):
    plan=records(inputs/"source-header-corrections.tsv")
    excluded=records(inputs/"source-header-exclusions.tsv")
    prior=records(inputs/"source-header-staged-native.tsv")
    native={r["identifier"].casefold():r for r in records(receipts/"oracle-refresh-exact-ids.tsv")}
    publications={r["local_reference"]:r for r in records(receipts/"oracle-refresh-source-crosswalk.tsv")}
    reads={r["path"]:r for r in records(receipts/"oracle-refresh-source-reads.tsv")}
    state=json.loads((receipts/"oracle-refresh-status.json").read_text(encoding="utf-8-sig"))
    checked=[]
    for note in plan:
        path=note["path"]
        returned=reads[path]
        if (returned["physical_sha256"]!=note["staged_physical_sha256"] or
                returned["returned_text_sha256"]!=note["staged_physical_sha256"] or
                returned["expected_git_blob"]!=note["staged_git_blob_lf"] or
                publications[path]["raw_source_bytes_verified"]!="True"):
            raise ValueError("Installed source bytes differ from the checked header: "+path)
        for ident in note["identifiers"].split("|"):
            hit=native[ident.casefold()]
            if hit["error"] or path not in hit["paths"].split("|"):
                raise ValueError("Published lookup omitted its own proven accession: "+path+" "+ident)
            checked.append(dict(path=path,identifier=ident,git_blob=returned["expected_git_blob"],
                        returned_sha256=returned["returned_text_sha256"],own_file_found=True,
                        scientific_revision=state["claims"]["revision"],catalog_revision=state["catalog"]["revision"]))
    if {(r["path"],r["identifier"].casefold()) for r in checked}!={(r["path"],r["verified_identifier"].casefold()) for r in prior}:
        raise ValueError("Staged and published header IDs differ")
    remaining=[]
    for note in excluded:
        path=note["path"];provenance=publications[path]
        if provenance["raw_source_bytes_verified"]!="True":raise ValueError("Excluded source did not resolve by path "+path)
        for ident in provenance["requested_identifiers"].split("|"):
            if not ident:continue
            entry=native[ident.casefold()]
            hits=sorted(set(p for p in entry["paths"].split("|") if p))
            if entry["error"]:outcome="unsupported native namespace; documented lexical fallback"
            elif path in hits:outcome="identifier returned this path"
            elif hits:outcome="typed accession resolves other relevant primary or companion paths"
            else:outcome="supported typed accession has no native exact path; note recovered by verified path and category"
            remaining.append(dict(path=path,identifier=ident,reason_header_not_assigned=note["reason"],
                            native_exact_outcome=outcome,exact_candidate_paths="|".join(hits),
                            lexical_fallback_query=entry["lexical_query"],lexical_fallback_total=entry["lexical_total"],
                            raw_source_bytes_verified=True,scientific_revision=state["claims"]["revision"],catalog_revision=state["catalog"]["revision"]))
    if {r["path"] for r in remaining}!={r["path"] for r in excluded}:raise ValueError("An exclusion has no native lookup")
    write(receipts/"source-header-installed-native.tsv",checked)
    write(receipts/"source-header-exclusions-native.tsv",remaining)
    summary={"scientific_revision":state["claims"]["revision"],"catalog_revision":state["catalog"]["revision"],
          "verified_header_files":len(plan),"confirmed_exact_file_identifiers":len(checked),
          "excluded_source_files":len(excluded),"documented_excluded_identifier_outcomes":len(remaining)}
    (receipts/"source-header-installed-native.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(summary))
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs",type=Path)
    parser.add_argument("receipts",type=Path)
    args=parser.parse_args()
    main(args.inputs,args.receipts)

