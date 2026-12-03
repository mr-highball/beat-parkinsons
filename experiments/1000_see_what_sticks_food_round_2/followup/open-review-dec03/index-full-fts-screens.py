"""Join the full native candidate queue to the claim-specific judgments of all five reviewers."""
import argparse
import csv
import hashlib
import io
from pathlib import Path
import subprocess
from tempfile import NamedTemporaryFile

PACKET = Path(__file__).resolve().parent
ROOT = PACKET.parents[3]
DISCOVERY = "859988c5aadad4ac0098873316cb9141b0255011"
QUEUE_SHA256 = "87025a33b383a86637ce40c93577993b2261673920722fdd3733130c92898784"

def read_table(path):
    data = path.read_bytes()
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")), delimiter="\t", quoting=csv.QUOTE_NONE)
    rows = list(reader)
    if not rows or len(set(reader.fieldnames)) != len(reader.fieldnames) or any(None in row or None in row.values() for row in rows):
        raise ValueError(f"Malformed table: {path}")
    return rows, hashlib.sha256(data).hexdigest()

def identity(row):
    return row["id"], row["path"], row["git_blob"]

def verify_blobs(queue):
    expected = {r["path"]: r["git_blob"] for r in queue}
    queries = "".join(f"{DISCOVERY}:{path}\n" for path in expected)
    response = subprocess.check_output(["git", "cat-file", "--batch-check"], cwd=ROOT, input=queries.encode()).decode().splitlines()
    if len(response) != len(expected):
        raise ValueError("Git did not supply every source identity")
    for (path, oid), line in zip(expected.items(), response):
        parts = line.split()
        if len(parts) != 3 or parts[:2] != [oid, "blob"] or int(parts[2]) <= 0:
            raise ValueError(f"Unverified source: {path}")

def first(row, choices):
    return next((row[k] for k in choices if row.get(k)), "")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    queue, digest = read_table(PACKET / "oracle-full-fts-group-queue.tsv")
    if digest != QUEUE_SHA256 or len({identity(r) for r in queue}) != len(queue):
        raise ValueError("The pinned full-corpus discovery queue changed")
    frozen = {r["id"]: r for r in read_table(PACKET / "baseline.tsv")[0]}
    verify_blobs(queue)
    screens = {}
    for group in "abcde":
        relative = f"{group}/full-native-primary-screen.tsv"
        rows, screen_digest = read_table(PACKET / relative)
        expected_group = {identity(r) for r in queue if r["group"].lower() == group}
        if {identity(r) for r in rows} != expected_group or len(rows) != len(expected_group):
            raise ValueError(f"{group.upper()} reviewer keys differ from the routed queue")
        for line, row in enumerate(rows, 2):
            key = identity(row)
            if key in screens:
                raise ValueError(f"Duplicate reviewed claim/source: {key}")
            screens[key] = relative, line, screen_digest, row
    output = io.StringIO(newline="")
    fields = ["id","ingredient","preparation","symptom","reviewer_group","source_path","git_blob","discovery_revision",
              "full_catalog_revision","queue_line","priority_reason","reviewer_file","reviewer_line","reviewer_file_sha256","reviewer_disposition"]
    writer = csv.DictWriter(output, fieldnames=fields, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, quotechar=None)
    writer.writeheader()
    for line, routed in enumerate(queue, 2):
        claim = frozen[routed["id"]]
        if (claim["ingredient"], claim["preparation"], claim["symptom"]) != (routed["ingredient"], routed["frozen_preparation"], routed["frozen_symptom"]):
            raise ValueError(f"Routed frozen claim differs: {claim['id']}")
        file, row_number, screen_digest, reviewed = screens[identity(routed)]
        disposition = first(reviewed, ["disposition","screen_disposition","decision","canonical_action","assessment","judgment","conclusion","source_disposition","source_role","role"])
        if not disposition.strip():
            raise ValueError(f"Missing source-specific disposition in {file} line {row_number}")
        writer.writerow(dict(id=claim["id"], ingredient=claim["ingredient"], preparation=claim["preparation"], symptom=claim["symptom"],
            reviewer_group=routed["group"], source_path=routed["path"], git_blob=routed["git_blob"], discovery_revision=DISCOVERY,
            full_catalog_revision="2", queue_line=line, priority_reason=routed["priority_reason"], reviewer_file=file,
            reviewer_line=row_number, reviewer_file_sha256=screen_digest, reviewer_disposition=disposition))
    data = output.getvalue().encode("utf-8")
    target = PACKET / "full-fts-screen-index.tsv"
    if args.check:
        if target.read_bytes() != data:
            raise ValueError("Full-corpus screening index is stale")
    elif not target.exists() or target.read_bytes() != data:
        with NamedTemporaryFile(dir=PACKET, delete=False, suffix=".stage") as stream:
            stream.write(data)
            staged = Path(stream.name)
        staged.replace(target)
    print(f"{len(queue)} claim/source pairs, {len({r['id'] for r in queue})} claims, {len({r['path'] for r in queue})} source paths",
          hashlib.sha256(data).hexdigest())

if __name__ == "__main__":
    main()
