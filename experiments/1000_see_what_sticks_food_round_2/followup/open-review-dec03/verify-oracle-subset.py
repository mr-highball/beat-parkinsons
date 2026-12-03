"""Validate the native baseline subset against its explicit 2,118-path scope."""
import collections
import csv
import gzip
import hashlib
import json
import pathlib
import sqlite3
import sys


def tsv(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source, delimiter="\t"))


def main(root, packet):
    snapshot = root / "build/round2-open-review/cited-archive-snapshot-v2"
    status = json.loads((packet/"oracle-subset-status.json").read_text(encoding="utf-8-sig"))
    baseline = "cfd091baea45e595f08a715b40ddd5591bdb0aac"
    if status["claims"]["revision"] != baseline or not status["catalog"]["ready"]:
        raise ValueError("Native baseline subset is not ready at the pinned claims revision")
    members = {r["path"]:r for r in tsv(packet/"oracle-subset-members.tsv")}
    db_path = snapshot/"build/parkinsons-oracle/catalog.sqlite3"
    with sqlite3.connect(db_path.resolve().as_uri()+"?mode=ro", uri=True) as db:
        db.execute("pragma query_only=on")
        db.execute("begin")
        docs = {p:(n,err) for p,n,err in db.execute("select path, bytes,read_error from documents")}
        bound,version = db.execute("select repo_root,revision from catalog_state").fetchone()
        consistency = [r[0] for r in db.execute("pragma quick_check")]
        if pathlib.Path(bound).resolve() != snapshot.resolve() or version!=status["catalog"]["revision"]:
            raise ValueError("Native subset publication changed")
    expected_reads = {p for p,r in members.items() if r["target_cited"] == "1"}
    reads = tsv(packet/"oracle-subset-source-reads.tsv")
    failed_reads = [r["path"] for r in reads if r["error"] or r["matches_physical_bytes"]!="True"
                    or r["git_equivalence"] not in ("exact","CRLF-to-LF")
                    or members[r["path"]]["git_blob"] != r["expected_git_blob"]]
    searches = tsv(packet/"oracle-subset-searches.tsv")
    plans = tsv(packet/"oracle-subset-query-plan.tsv")
    search_key = lambda r: tuple(r[k] for k in ("scope","source_kind","route","terms","expected_path"))
    planned = [search_key(r) for r in plans]
    finished = [search_key(r) for r in searches]
    totals = {search_key(r):int(r["total_paths"]) for r in searches}
    ranked = pathlib.Path(root)/"build/round2-open-review/subset-candidate-paths.tsv"
    packed = packet/"oracle-subset-candidates.tsv.gz"
    counts=collections.Counter()
    with ranked.open(encoding="utf-8-sig",newline="") as inp:
        for r in csv.DictReader(inp,delimiter="\t"):
            k=search_key(r)
            counts[k]+=1
            if r["path"] not in members or k not in totals or int(r["rank"])!=counts[k]:
                raise ValueError("Invalid native source-path result")
    with ranked.open("rb") as inp, packed.open("wb") as out, gzip.GzipFile(filename="",fileobj=out,mode="wb",mtime=0) as z:
        for block in iter(lambda:inp.read(1<<20),b""):
            z.write(block)
    identifiers = tsv(packet/"oracle-subset-exact-ids.tsv")
    idplans = tsv(packet/"oracle-subset-identifier-plan.tsv")
    as_ids=lambda r: [(e["identifier"],e["linked_claims"]) for e in r]
    foods={r["ingredient"] for r in tsv(packet/"oracle-baseline.tsv")}
    coverage={kind:{r["scope"] for r in searches if r["source_kind"]==kind} for kind in ("cultural","conversations")}
    result=dict(scope="Pinned baseline cited documents and complete cultural subset",pinned_revision=baseline,
                inventory=len(docs),manifest_paths=len(members),same_paths=set(docs)==set(members),
                indexed=status["catalog"]["indexed"],catalog_revision=version,
                source_bytes=sum(n for n,err in docs.values() if not err),
                native_read_errors=sum(bool(err) for n,err in docs.values()),sqlite_quick_check=consistency,
                target_cited_paths=len(expected_reads),source_reads=len(reads),native_source_pages=sum(int(r["pages"]) for r in reads),
                raw_matches=sum(r["git_equivalence"]=="exact" for r in reads),
                verified_CRLF_normalizations=sum(r["git_equivalence"]=="CRLF-to-LF" for r in reads),
                unverified_reads=failed_reads,identifiers=len(identifiers),
                identifiers_with_exact_matches=sum(bool(r["paths"]) for r in identifiers),
                unsupported_identifier_namespaces=sum(bool(r["error"]) for r in identifiers),
                total_queries=len(searches),canonical_foods=len(foods),cultural_foods=len(coverage["cultural"]),
                conversation_foods=len(coverage["conversations"]),ranked_rows=sum(counts.values()),
                ranked_gzip_sha256=hashlib.sha256(packed.read_bytes()).hexdigest())
    result["scoped_verification_passed"]=(len(members)==2118 and set(docs)==set(members) and not result["native_read_errors"]
        and result["indexed"]==len(members) and consistency==["ok"] and len(expected_reads)==558
        and expected_reads=={r["path"] for r in reads} and len(reads)==len(expected_reads) and not failed_reads
        and not any(int(r["catalog_revision"])!=version or r["total_paths"]!=r["retrieved_paths"] for r in searches)
        and planned==finished and len(set(planned))==len(planned) and as_ids(idplans)==as_ids(identifiers)
        and all(counts[k]==n for k,n in totals.items()) and all(scope==foods for scope in coverage.values()))
    (packet/"oracle-subset-verification.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result))
    return result["scoped_verification_passed"]


if __name__=="__main__":
    sys.exit(0 if main(pathlib.Path(sys.argv[1]).resolve(),pathlib.Path(sys.argv[2]).resolve()) else 1)
