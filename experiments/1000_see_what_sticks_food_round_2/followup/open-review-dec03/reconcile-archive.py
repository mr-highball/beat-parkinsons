"""Reconcile streamed corpus receipts to Git, including buffered Windows pipe tails."""
import csv
import gzip
import shutil
import io
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

BASE = "cfd091baea45e595f08a715b40ddd5591bdb0aac"
PACKET = Path(__file__).resolve().parent
ROUND = PACKET.parent.parent
SCRATCH = ROUND.parent.parent / "build" / "round2-open-review"
OUT = SCRATCH / "reconciled"


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def read_rows(path, partial=False):
    data = path.read_bytes()
    if partial and data and not data.endswith(b"\n"):
        data = data.rpartition(b"\n")[0] + b"\n"
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig")), delimiter="\t"))


def write(path, header, records):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, delimiter="\t", lineterminator="\n")
        writer.writerow(header)
        writer.writerows(records)


def tokens(value):
    return b" " + re.sub(rb"[^a-z0-9]+", b" ", value.lower()).strip() + b" "


def vocabulary(records, name, aliases):
    return {r[name]: {tokens(w.encode("utf-8")) for w in [r[name], *r[aliases].split("|")] if w}
            for r in records}


def kind(path):
    if "/Cultural-and-Experiential/Conversations/" in path:
        return "conversation"
    if "/Cultural-and-Experiential/" in path:
        return "cultural"
    if "/Source-Text/" in path:
        return "source_text"
    return "other"


def run(repo):
    raw = git(repo,"ls-tree","-rz","--format=%(objectmode)%x09%(objectname)%x09%(path)",BASE,"--","research")
    inventory = [entry.decode("utf-8").split("\t") for entry in raw.split(b"\0") if entry]
    paths = {p:o for mode,o,p in inventory if mode in ("100644","100755")
             and p.lower().endswith((".txt",".md",".tsv"))}
    docs = {r["path"]:r for r in read_rows(SCRATCH/"git-archive-documents.tsv", partial=True)}
    hits = defaultdict(set)
    for row in read_rows(SCRATCH/"git-archive-candidate-paths.tsv", partial=True):
        path = row["path"]
        if paths.get(path) != row["blob"] or kind(path) != row["kind"] or row["id"] in hits[path]:
            raise ValueError(f"Inconsistent native candidate row for {path}")
        hits[path].add(row["id"])
    if not docs.keys() <= paths.keys():
        raise ValueError("Native document path outside committed inventory")
    for path,r in docs.items():
        if r["blob"] != paths[path] or int(r["bytes"]) < 0:
            raise ValueError(f"Native document blob differs for {path}")

    baseline = {r["id"]:r for r in read_rows(PACKET/"oracle-baseline.tsv")}
    if len(baseline)!=886 or any(ids-baseline.keys() for ids in hits.values()):
        raise ValueError("Unexpected claim cohort")
    foods = vocabulary(read_rows(PACKET/"exposure-terms.tsv"),"ingredient","discovery_terms")
    raw = git(repo,"show",f"{BASE}:experiments/1000_see_what_sticks_food_round_2/symptoms.tsv")
    sym = vocabulary(csv.DictReader(io.StringIO(raw.decode("utf-8-sig")),delimiter="\t"),"symptom","aliases")
    tally = defaultdict(Counter)
    first = defaultdict(dict)
    errors = []
    repaired = []
    OUT.mkdir(parents=True, exist_ok=True)
    byte_total = 0
    doc_total = 0
    with (OUT/"git-archive-candidate-paths.tsv").open("w",encoding="utf-8",newline="") as hf, \
         (OUT/"git-archive-documents.tsv").open("w",encoding="utf-8",newline="") as df:
        h = csv.writer(hf,delimiter="\t",lineterminator="\n")
        d = csv.writer(df,delimiter="\t",lineterminator="\n")
        h.writerow(["id","blob","kind","path"])
        d.writerow(["blob","bytes","matched_targets","path"])
        for path, oid in paths.items():
            record = docs.get(path)
            ids = hits.get(path,set())
            if record is None or int(record["matched_targets"]) != len(ids):
                reason = "unflushed document row" if record is None else "incomplete hit group"
                raw = git(repo,"cat-file","blob",oid)
                size = len(raw)
                if record is not None and size != int(record["bytes"]):
                    raise ValueError(f"Direct blob size differs for {path}")
                repaired.append((path,oid,reason,size))
                if b"\0" in raw:
                    errors.append((path,"NUL in text extension"))
                    byte_total += size
                    continue
                text = tokens(raw)
                matched_foods = {k for k, terms in foods.items() if any(t in text for t in terms)}
                matched_sym = {k for k, terms in sym.items() if any(t in text for t in terms)}
                checked_ids = {k for k,r in baseline.items() if r["ingredient"] in matched_foods and r["symptom"] in matched_sym}
                if not ids <= checked_ids or (record and len(checked_ids)!=int(record["matched_targets"])):
                    raise ValueError(f"Direct lexical scan differs from native receipts for {path}")
                ids = checked_ids
            else:
                size = int(record["bytes"])
            byte_total += size
            doc_total += 1
            category = kind(path)
            d.writerow((oid,size,len(ids),path))
            for ident in sorted(ids):
                h.writerow((ident,oid,category,path))
                tally[ident][category] += 1
                first[ident].setdefault(category,path)
                if category in ("conversation","cultural"):
                    first[ident].setdefault("all_cultural",path)
    if doc_total + len(errors) != len(paths):
        raise ValueError("Incomplete reconciliation")
    write(PACKET/"git-archive-cooccurrence.tsv",
          ["id","ingredient","symptom","matched_files","source_text_files","cultural_files","conversation_files","first_source_text","first_cultural_source"],
          [(i,r["ingredient"],r["symptom"],sum(tally[i].values()),tally[i]["source_text"],
            tally[i]["cultural"]+tally[i]["conversation"],tally[i]["conversation"],
            first[i].get("source_text",""),first[i].get("all_cultural","")) for i,r in baseline.items()])
    tree=git(repo,"rev-parse",f"{BASE}:research").decode().strip()
    write(PACKET/"git-archive-inventory.tsv",["git_revision","research_tree","tracked_entries","text_files_read",
          "bytes_in_text_extensions","nontext_extensions_or_modes","skipped_nul","claims","ingredients","symptoms"],
          [(BASE,tree,len(inventory),doc_total,byte_total,len(inventory)-len(paths),len(errors),len(baseline),len(foods),len(sym))])
    write(PACKET/"git-archive-rereads.tsv",["path","git_blob","reason","bytes"],repaired)
    write(OUT/"git-archive-errors.tsv",["path","error"],errors)
    with (PACKET/"git-archive-candidates.tsv.gz").open("wb") as target, \
            gzip.GzipFile(filename="",mode="wb",fileobj=target,mtime=0) as gz, \
            (OUT/"git-archive-candidate-paths.tsv").open("rb") as source:
        shutil.copyfileobj(source,gz)
    print(f"{len(paths)} Git paths reconciled, {doc_total} text files, {byte_total} bytes, "
          f"{sum(sum(v.values()) for v in tally.values())} claim-file pairs, {len(repaired)} direct rereads, {len(errors)} NUL files.")


if __name__=="__main__":
    run(Path(sys.argv[1]).resolve())
