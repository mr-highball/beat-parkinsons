"""Reconcile each reviewed source note to native accession, category and source-path receipts."""
import argparse
import csv
import json
from pathlib import Path


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as data:
        return list(csv.DictReader(data,delimiter="\t"))


def tokens(text):
    return [value for value in text.split("|") if value]


def verify(packet, phase, inputs=None):
    if inputs is None:
        inputs=packet
    prefix = "oracle-" + phase + "-"
    plans = rows(packet/(prefix+"source-identifier-plan.tsv"))
    identifiers = {r["identifier"].casefold():r for r in rows(packet/(prefix+"exact-ids.tsv"))}
    audit = {r["local_reference"]:r for r in rows(inputs/"source-provenance-audit.tsv")}
    catalog = json.loads((packet/(prefix+"status.json")).read_text(encoding="utf-8-sig"))
    if len(plans)!=len(audit) or {r["local_reference"] for r in plans}!=set(audit):
        raise ValueError("Source plan differs from the complete provenance audit")
    baseline = phase=="provenance"
    if baseline:
        known = {r["path"] for r in rows(packet/"oracle-subset-members.tsv")}
        reads = {r["path"]:r for r in rows(packet/"oracle-subset-source-reads.tsv")}
        bibliographic = rows(packet/(prefix+"bibliographic-locators.tsv"))
    else:
        reads = {r["path"]:r for r in rows(packet/(prefix+"source-reads.tsv"))}
        known = set(reads)
        bibliographic = rows(packet/(prefix+"searches.tsv"))
    out=[]
    searched_ids=set()
    for entry in plans:
        path=entry["local_reference"]
        primary=entry["primary_identifier"]
        if primary!=audit[path]["primary_identifier"] or entry["public_locator"]!=audit[path]["public_locator"]:
            raise ValueError("Reviewed source identifier changed: "+path)
        ids=tokens(entry["requested_identifiers"])
        exact=[]
        for ident in ids:
            item=identifiers[ident.casefold()]
            exact.append(item)
            searched_ids.add(ident.casefold())
        own=[r["identifier"] for r in exact if path in tokens(r["paths"])]
        elsewhere=sorted({p for r in exact for p in tokens(r["paths"]) if p!=path})
        alternate=sorted({p for r in exact for p in tokens(r["lexical_first_five"])})
        probes = [r for r in bibliographic if (r["local_reference"] if baseline else r["expected_path"]) == path]
        if not ids and not probes:
            raise ValueError("No accession or bibliographic search for "+path)
        if not baseline:
            if (path not in reads or reads[path]["matches_physical_bytes"]!="True"
                or reads[path]["git_equivalence"] not in ("exact","CRLF-to-LF")
                or not probes or not any(r["expected_path_found"]=="True" for r in probes)):
                raise ValueError("Reviewed note did not verify by source path and category search: "+path)
        out.append(dict(local_reference=path,path_change=entry["path_change"],primary_identifier=primary,
                        public_locator=entry["public_locator"],claim_ids=entry["claim_ids"],requested_identifiers="|".join(ids),
                        exact_identifiers_resolving_this_note="|".join(own),other_paths_under_same_identifiers="|".join(elsewhere),
                        alternate_accession_search_paths_first_five_per_id="|".join(alternate),
                        bibliographic_or_category_query_count=len(probes),
                        native_lexical_queries=" || ".join(r["terms"] for r in probes),
                        native_source_path_in_scope=path in known,
                        raw_source_bytes_verified=path in reads and reads[path]["matches_physical_bytes"]=="True",
                        reviewed_claims_revision=catalog["claims"]["revision"],catalog_revision=catalog["catalog"]["revision"]))
    with (packet/(prefix+"source-crosswalk.tsv")).open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(out[0]),delimiter="\t",lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    result=dict(reviewed_claims_revision=catalog["claims"]["revision"],catalog_revision=catalog["catalog"]["revision"],
                audited_source_notes=len(out),distinct_requested_identifiers=len(searched_ids),
                notes_with_typed_or_namespace_lookup=sum(bool(r["requested_identifiers"]) for r in out),
                bibliographic_only_notes=sum(not r["requested_identifiers"] for r in out),
                notes_with_this_exact_identifier_path=sum(bool(r["exact_identifiers_resolving_this_note"]) for r in out),
                notes_with_other_exact_paths=sum(bool(r["other_paths_under_same_identifiers"]) for r in out),
                notes_with_raw_read_verified=sum(r["raw_source_bytes_verified"] for r in out),
                notes_with_category_or_bibliographic_search=sum(bool(r["bibliographic_or_category_query_count"]) for r in out))
    (packet/(prefix+"source-crosswalk.json")).write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("packet",type=Path)
    p.add_argument("phase",choices=["provenance","refresh"])
    p.add_argument("--inputs",type=Path)
    a=p.parse_args()
    verify(a.packet,a.phase,a.inputs)
