"""Join the pinned native Oracle cultural queue to its five scientific review tables.

Run with Python from any directory. Passing --check verifies the existing output.
No source bodies, participant details or quotations are retrieved.
"""

import argparse
import csv
import hashlib
import io
import json
import os
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

PACKET = Path(__file__).resolve().parent
QUEUE = "oracle-subset-cultural-candidate-queue.tsv"
OUTPUT = "native-cultural-screen-index.tsv"

# Reviewer table, scope, previous lexical IDs, reviewed eligible IDs, disposition.
SCREENS = {
    "A": ("a/native-cultural-pair-screen.tsv", "prior_route", "prior_lexical_ids",
          "related_eligible_ids_checked", "disposition"),
    "B": ("b/native-cultural-candidate-screen.tsv", "native_scope_for_review",
          "pinned_pair_candidate_ids", "eligible_among_those_claims", "role"),
    "C": ("c/native-cultural-pair-screen.tsv", "discovery_status",
          "pinned_pair_candidate_ids", "related_eligible_ids", "disposition"),
    "D": ("d/native-cultural-screen.tsv", "native_scope_for_review",
          "native_pair_candidate_ids", "potentially_related_eligible_ids", "screen_disposition"),
    "E": ("e/cultural-native-screen.tsv", "native_scope_for_review",
          "pinned_pair_candidate_ids", "closest_eligible_ids", "reported_direction_and_transfer"),
}

NATIVE_FIELDS = (
    "group", "ingredient", "path", "git_blob", "source_git_revision", "catalog_revision",
    "native_scope_for_review", "native_collection", "native_filters", "matched_native_terms",
    "ranked_native_appearances", "best_native_rank", "pinned_pair_candidate_ids",
    "previously_cited_eligible_ids", "other_assessed_claims", "reviewed_reference_ids",
)
OUTPUT_FIELDS = (*NATIVE_FIELDS, "reviewer_file", "reviewer_line", "reviewer_file_sha256",
                 "reviewer_disposition", "related_eligible_claim_ids", "frozen_claim_endpoints",
                 "formal_claim_id", "formal_new_family")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_table(filename, required_fields):
    data = (PACKET / filename).read_bytes()
    with io.StringIO(data.decode("utf-8-sig"), newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        if not reader.fieldnames or set(required_fields) - set(reader.fieldnames):
            raise ValueError(f"{filename}: missing required columns")
        rows = []
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"{filename}:{reader.line_num}: malformed TSV row")
            rows.append((reader.line_num, row))
    return rows, sha256(data)


def check_git_paths(rows, revision):
    expected = {}
    for _, row in rows:
        path = row["path"]
        if not path.startswith("research/") or any(c in path for c in "\r\n\0"):
            raise ValueError(f"Unexpected archive path: {path!r}")
        if expected.setdefault(path, row["git_blob"]) != row["git_blob"]:
            raise ValueError(f"Conflicting blob IDs for {path}")
    queries = "".join(f"{revision}:{path}\n" for path in expected)
    result = subprocess.run(
        ["git", "-C", str(PACKET), "cat-file", "--batch-check=%(objectname) %(objecttype)"],
        input=queries.encode("utf-8"), stdout=subprocess.PIPE, check=True,
    )
    resolved = result.stdout.decode("ascii").splitlines()
    if resolved != [f"{blob} blob" for blob in expected.values()]:
        raise ValueError("One or more native paths do not resolve to the pinned Git blob")
    return expected


def key(row):
    return row["ingredient"], row["path"], row["git_blob"]


def build():
    queue, queue_hash = read_table(QUEUE, NATIVE_FIELDS)
    if not queue:
        raise ValueError("Empty native candidate queue")
    revisions = {(r["source_git_revision"], r["catalog_revision"]) for _, r in queue}
    if len(revisions) != 1:
        raise ValueError("Mixed native catalog/Git snapshots in candidate queue")
    revision, catalog_revision = revisions.pop()
    expected_paths = check_git_paths(queue, revision)
    queue_keys = [key(r) for _, r in queue]
    if len(queue_keys) != len(set(queue_keys)):
        raise ValueError("Duplicate ingredient/path/blob in native queue")

    baseline, _ = read_table("oracle-baseline.tsv", ("id", "ingredient", "preparation", "symptom"))
    claims = {r["id"]: r for _, r in baseline}
    if len(claims) != len(baseline):
        raise ValueError("Duplicate eligible claim ID in pinned Oracle baseline")

    additions_path = "d/scorecard-sources-add.tsv"
    d_additions, additions_hash = read_table(additions_path, ("id", "family", "local_reference"))
    reviews = {}
    reviewer_hashes = {}
    for group, (filename, scope_col, lexical_col, ids_col, disposition_col) in SCREENS.items():
        required = ["ingredient", "path", "git_blob", scope_col, lexical_col, ids_col, disposition_col]
        if group == "C":
            required.extend(("formal_claim_id", "formal_new_family"))
        report, digest = read_table(filename, required)
        reviewer_hashes[filename] = digest
        for line, row in report:
            pair = key(row)
            if pair in reviews or row.get("group", group) != group:
                raise ValueError(f"{filename}:{line}: duplicated pair or wrong reviewer group")
            reviews[pair] = group, filename, line, row

    if set(queue_keys) != reviews.keys():
        missing = set(queue_keys) - reviews.keys()
        extra = reviews.keys() - set(queue_keys)
        raise ValueError(f"Candidate/review key mismatch: missing={sorted(missing)} extra={sorted(extra)}")

    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=OUTPUT_FIELDS, delimiter="\t", lineterminator="\n")
    writer.writeheader()
    families = set()
    formal_source_rows = 0
    for _, native in queue:
        group, filename, line, row = reviews[key(native)]
        _, scope_col, lexical_col, ids_col, disposition_col = SCREENS[group]
        if (native["group"] != group or row[scope_col] != native["native_scope_for_review"]
                or row[lexical_col] != native["pinned_pair_candidate_ids"]
                or row.get("source_git_revision", revision) != revision
                or row.get("catalog_revision", catalog_revision) != catalog_revision):
            raise ValueError(f"{filename}:{line}: reviewer routing differs from native queue")
        if not row[disposition_col].strip():
            raise ValueError(f"{filename}:{line}: missing reviewer disposition")
        ids = row[ids_col].split("|") if row[ids_col] else []
        if len(ids) != len(set(ids)) or any(i not in claims or claims[i]["ingredient"] != native["ingredient"] for i in ids):
            raise ValueError(f"{filename}:{line}: invalid related eligible claim IDs")
        formal_id = row.get("formal_claim_id", "")
        family = row.get("formal_new_family", "")
        if group == "D" and row[disposition_col].casefold().startswith("formal "):
            matches = [(addition["id"], addition["family"]) for _, addition in d_additions
                       if addition["local_reference"] == native["path"] and addition["id"] in ids]
            if len(matches) != 1:
                raise ValueError(f"{filename}:{line}: formal D transfer has {len(matches)} matching family additions")
            formal_id, family = matches[0]
        if bool(formal_id) != bool(family) or (formal_id and formal_id not in ids):
            raise ValueError(f"{filename}:{line}: unmatched formal family and claim")
        if family:
            families.add((formal_id, family))
            formal_source_rows += 1
        endpoints = [f"{i} {claims[i]['preparation']} {claims[i]['symptom']}" for i in ids]
        writer.writerow({
            **{field: native[field] for field in NATIVE_FIELDS},
            "reviewer_file": filename, "reviewer_line": line,
            "reviewer_file_sha256": reviewer_hashes[filename],
            "reviewer_disposition": row[disposition_col], "related_eligible_claim_ids": row[ids_col],
            "frozen_claim_endpoints": "|".join(endpoints), "formal_claim_id": formal_id,
            "formal_new_family": family,
        })

    data = stream.getvalue().encode("utf-8")
    receipt = {
        "source_git_revision": revision, "catalog_revision": catalog_revision,
        "native_queue_sha256": queue_hash, "reviewer_file_sha256": reviewer_hashes,
        "group_pairs": dict(sorted(Counter(r["group"] for _, r in queue).items())),
        "native_scope_counts": dict(sorted(Counter(r["native_scope_for_review"] for _, r in queue).items())),
        "pairs": len(queue), "paths": len(expected_paths), "blobs": len(set(expected_paths.values())),
        "formal_source_rows": formal_source_rows, "formal_claim_families": sorted(families),
        "family_additions_sha256": {additions_path: additions_hash}, "index_sha256": sha256(data),
    }
    return data, receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare the saved index without writing")
    args = parser.parse_args()
    data, receipt = build()
    output = PACKET / OUTPUT
    if args.check:
        if not output.is_file() or output.read_bytes() != data:
            raise SystemExit(f"Missing or stale cultural index: {output}")
    elif not output.is_file() or output.read_bytes() != data:
        handle, name = tempfile.mkstemp(dir=PACKET)
        temp = Path(name)
        try:
            with os.fdopen(handle, "wb") as stream:
                stream.write(data)
            os.replace(temp, output)
        finally:
            temp.unlink(missing_ok=True)
    print(json.dumps(receipt, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
