"""Compare two stock archive searches, including zero-result plans and within-query ranks."""
import argparse
import collections
import csv
import gzip
import hashlib
import json
import subprocess
from pathlib import Path

def rows(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream, delimiter="\t")

def write_rows(path, names, values):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=names, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(values)

def query_key(row):
    # A reviewed source title is itself editable. Its native locator remains the same path.
    return tuple(row[field] for field in ("scope", "source_kind", "route", "expected_path")) + (
        "" if row["expected_path"] else row["terms"],
    )

def indexed(packet):
    plans = {}
    ranked = collections.defaultdict(dict)
    scopes = {}
    for row in rows(packet / "oracle-refresh-searches.tsv"):
        key = query_key(row)
        if key in plans:
            raise ValueError("Duplicate native query identity: " + repr(key))
        plans[key] = row
    for row in rows(packet / "oracle-refresh-candidates.tsv.gz"):
        key, path = query_key(row), row["path"]
        if key not in plans or path in ranked[key]:
            raise ValueError("Unexpected ranked result for " + repr((key, path)))
        ranked[key][path] = (int(row["rank"]), row["git_blob"])
        if row["expected_path"]:
            continue
        scope = scopes.setdefault((row["scope"], path), {"blob": row["git_blob"], "routes": set(),
                                  "kinds": set(), "cited": row["cited_for_reviewed_claim"]})
        if scope["blob"] != row["git_blob"] or scope["cited"] != row["cited_for_reviewed_claim"]:
            raise ValueError("Inconsistent source identity or claim linkage: " + path)
        scope["routes"].add(row["route"])
        scope["kinds"].add(row["source_kind"])
    for key, plan in plans.items():
        if len(ranked[key]) != int(plan["retrieved_paths"]):
            raise ValueError("Rank count differs for " + repr(key))
    return plans, ranked, scopes

def query_changes(previous, current, dest):
    old_plans, old_ranked = previous[:2]
    new_plans, new_ranked = current[:2]
    totals = collections.Counter()
    differences = []
    queries = []
    for key in sorted(old_plans.keys() | new_plans.keys()):
        old, new = old_plans.get(key), new_plans.get(key)
        prev_results, new_results = old_ranked.get(key, {}), new_ranked.get(key, {})
        shared = prev_results.keys() & new_results.keys()
        added = new_results.keys() - prev_results.keys()
        lost = prev_results.keys() - new_results.keys()
        status = "new plan" if old is None else "retired plan" if new is None else "shared plan"
        totals[status] += 1
        moved = sum(prev_results[p][0] != new_results[p][0] for p in shared)
        bytechanges = sum(prev_results[p][1] != new_results[p][1] for p in shared)
        old_terms, new_terms = (old or {}).get("terms", ""), (new or {}).get("terms", "")
        totals["new rank entries"] += len(added)
        totals["retired rank entries"] += len(lost)
        totals["rank position changes within shared membership"] += moved
        totals["retained rank entries with changed bytes"] += bytechanges
        totals["shared plans with changed terms"] += bool(old and new and old_terms != new_terms)
        for path in sorted(added | lost):
            rank_before, blob_before = prev_results.get(path, ("", ""))
            rank_after, blob_after = new_results.get(path, ("", ""))
            differences.append(dict(scope=key[0], source_kind=key[1], route=key[2], expected_path=key[3],
                                    previous_terms=old_terms, current_terms=new_terms, path=path,
                                    difference="added" if path in added else "retired", previous_rank=rank_before,
                                    current_rank=rank_after, previous_blob=blob_before, current_blob=blob_after))
        queries.append(dict(scope=key[0], source_kind=key[1], route=key[2], expected_path=key[3],
                            previous_terms=old_terms, current_terms=new_terms, plan_membership=status,
                            previous_ranked=len(prev_results), current_ranked=len(new_results),
                            retained=len(shared), added=len(added), retired=len(lost), retained_rank_position_changes=moved,
                            retained_changed_source_bytes=bytechanges))
    write_rows(dest / "incremental-query-membership.tsv",
               ("scope","source_kind","route","expected_path","previous_terms","current_terms","plan_membership",
                "previous_ranked","current_ranked","retained","added","retired","retained_rank_position_changes",
                "retained_changed_source_bytes"), queries)
    write_rows(dest / "incremental-ranked-membership-differences.tsv",
               ("scope","source_kind","route","expected_path","previous_terms","current_terms","path","difference",
                "previous_rank","current_rank","previous_blob","current_blob"), differences)
    return dict(totals)

def git_tree(repo, rev):
    raw = subprocess.check_output(["git", "-C", str(repo), "ls-tree", "-rz", rev, "--", "research"])
    entries = {}
    for entry in raw.split(b"\0"):
        if entry:
            metadata, path = entry.split(b"\t", 1)
            entries[path.decode("utf-8")] = metadata.split()[2].decode("ascii")
    return entries

def main(packet, final, dest):
    dest.mkdir(exist_ok=True, parents=True)
    old_meta = json.loads((packet / "oracle-refresh-inventory.json").read_text(encoding="utf-8"))
    new_meta = json.loads((final / "oracle-refresh-inventory.json").read_text(encoding="utf-8"))
    old_revision, new_revision = old_meta["reviewed_commit"], new_meta["reviewed_commit"]
    repo = packet.parents[3]
    old_tree, new_tree = git_tree(repo, old_revision), git_tree(repo, new_revision)
    old_packet, new_packet = indexed(packet), indexed(final)
    rank_stats = query_changes(old_packet, new_packet, dest)
    old, new = old_packet[2], new_packet[2]
    eligible = {r["id"] for r in rows(packet / "oracle-baseline.tsv")}
    culture = {(r["ingredient"],r["path"]):r for r in rows(packet / "oracle-refresh-cultural-candidate-screen.tsv")}
    headers = {r["path"] for r in rows(packet / "source-header-corrections.tsv")}
    register = {r["local_reference"]:r for r in rows(packet / "source-provenance-audit.tsv")}
    pinned = {(r["id"],r["path"]) for r in rows(packet / "git-archive-candidates.tsv.gz")}
    scoped = {(r["id"],r["path"]) for r in rows(packet / "oracle-scoped_pairs-additional-source-text.tsv.gz")}
    group = {(r["id"],r["source_path"]):r for r in rows(packet / "full-fts-screen-index.tsv")}
    items, pending = [], []
    total = collections.Counter()
    fields = ("scope", "path", "source_category", "difference", "previous_blob", "current_blob", "tree_change",
              "current_claim_source_cited", "reviewed_note", "source_change_context", "covered_in_pinned_pairs",
              "covered_in_scoped_manual_screen", "first_full_group_disposition", "native_filters", "retrieval_routes")
    for key in sorted(old.keys() | new.keys()):
        scope, path = key
        previous, current = old.get(key), new.get(key)
        if previous and previous["blob"] != old_tree.get(path) or current and current["blob"] != new_tree.get(path):
            raise ValueError("Native ranked path has an incorrect Git identity: " + repr(key))
        if not current:
            change = "no longer returned"
        elif not previous:
            change = "newly returned"
        elif current["blob"] != previous["blob"]:
            change = "retained with changed source bytes"
        else:
            total["unchanged source pair"] += 1
            continue
        tree_change = ("new physical path" if path not in old_tree else "removed physical path" if path not in new_tree
                       else "changed physical source" if old_tree[path] != new_tree[path] else "same physical source")
        category = ("clinical source text" if scope in eligible and "/Source-Text/" in path and path.endswith(".txt")
                    else "clinical other collection" if scope in eligible else "food cultural lookup")
        context = ("specific primary citation header added, body reconstruction independently proven" if path in headers
                   else "first-revision food and source already screened" if key in culture else "")
        candidate = current or previous
        record = dict(zip(fields, (
            scope, path, category, change, previous["blob"] if previous else "", current["blob"] if current else "",
            tree_change, current["cited"] if current else "", "yes" if path in register else "no", context,
            "yes" if key in pinned else "no", "yes" if key in scoped else "no", group.get(key,{}).get("reviewer_disposition",""),
            "|".join(sorted(candidate["kinds"])), "|".join(sorted(candidate["routes"])),
        )))
        items.append(record)
        total[change] += 1
        if change == "newly returned" and category == "clinical source text" and current["cited"] != "yes":
            pending.append(record)
    write_rows(dest/"incremental-discovery-differences.tsv", fields, items)
    write_rows(dest/"incremental-new-uncited-source-text.tsv", fields, pending)
    summary = dict(previous_sha=old_revision, reviewed_sha=new_revision,
                   previous_catalog_revision=old_meta["catalog_revision"], reviewed_catalog_revision=new_meta["catalog_revision"],
                   previous_unique_pairs=len(old), reviewed_unique_pairs=len(new), changes=dict(total), query_changes=rank_stats,
                   new_uncited_source_text_pairs=len(pending), new_uncited_source_text_paths=len({r["path"] for r in pending}),
                   new_uncited_source_text_pairs_by_tree_change=dict(collections.Counter(r["tree_change"] for r in pending)),
                   excluded_from_scientific_membership="explicit changed-source title/category lookups verified separately; included in query comparison")
    for label,pre in (("previous",packet),("reviewed",final)):
        for stem in ("candidates.tsv.gz","searches.tsv"):
            summary[label+"_"+stem.split(".")[0]+"_sha256"] = hashlib.sha256((pre/("oracle-refresh-"+stem)).read_bytes()).hexdigest()
    (dest/"incremental-discovery.json").write_text(json.dumps(summary,indent=2)+"\n", encoding="utf-8")
    print(json.dumps(summary))
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path)
    parser.add_argument("final", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    main(args.first, args.final, args.out or args.final)