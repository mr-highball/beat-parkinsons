"""Build complete changed-claim drafts from the pinned baseline and the five cohort packets."""
import csv
import io
import subprocess
from pathlib import Path

PACKET = Path(__file__).resolve().parent
ROUND = PACKET.parents[1]
ROOT = ROUND.parents[1]
OUT = ROOT / "build/round3-merged-dec03"
BASE = "b5f30272582763c91365d45b4f356f9f53dd67b2"
KINDS = {"scorecards": ("id",), "scorecard-sources": ("id", "family"), "assessments": ("id", "study")}

def read(data):
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")), delimiter="\t", quoting=csv.QUOTE_NONE)
    fields = reader.fieldnames
    items = list(reader)
    if not fields or len(set(fields)) != len(fields) or any(None in row or None in row.values() for row in items):
        raise ValueError("Incomplete or misaligned TSV")
    return fields, items

def keyed(items, fields):
    result = {}
    for row in items:
        key = tuple(row[field] for field in fields)
        if key in result or not all(key):
            raise ValueError(f"Duplicate or empty key {key}")
        result[key] = row
    return result

def origin(file):
    path = file.relative_to(ROOT).as_posix()
    return subprocess.check_output(["git", "show", f"{BASE}:{path}"], cwd=ROOT)

def save(path, fields, rows):
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w",encoding="utf-8",newline="") as out:
        writer = csv.DictWriter(out, fieldnames=fields, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, quotechar=None)
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def assessment_role(role):
    allowed = {"supports","opposes","inconclusive","related","pending"}
    if role in allowed:
        return role
    if role in {"supporting","opposing"}:
        return {"supporting":"supports","opposing":"opposes"}[role]
    if role in {"primary","key","competing","context","contextual","contrary","excluded","neutral","safety"}:
        return "related"
    raise ValueError("Unknown Round 3 assessment role "+role)

def merge():
    OUT.mkdir(parents=True, exist_ok=True)
    _, baseline = read((PACKET/"baseline.tsv").read_bytes())
    owner = {row["id"]:row["group"] for row in baseline}
    if len(owner) != 906:
        raise ValueError("Unexpected review cohort")
    drafts, previous, schemas = {}, {}, {}
    for table, keys in KINDS.items():
        fields, old = read(origin(ROUND/"followup"/(table+".tsv")))
        schemas[table] = fields
        previous[table] = keyed(old,keys)
        updates = []
        for group in sorted(set(owner.values())):
            file = PACKET/"cohorts"/group/("proposed-"+table+".tsv")
            columns, group_updates = read(file.read_bytes())
            if columns != fields or any(owner.get(row["id"]) != group for row in group_updates):
                raise ValueError(f"Unexpected schema or claim owner in {file.name} in {group}")
            updates.extend(group_updates)
        drafts[table] = keyed(updates, keys)

    changed_ids = {key[0] for key in drafts["scorecards"]}
    if not {key[0] for key in drafts["scorecard-sources"]}.issubset(changed_ids):
        raise ValueError("Family change missing its claim decision")
    full_families = dict(previous["scorecard-sources"])
    full_families.update(drafts["scorecard-sources"])
    material = sorted((r for k,r in full_families.items() if k[0] in changed_ids),key=lambda r:(r["id"],r["family"]))
    for table in ("scorecards","assessments"):
        save(OUT/("proposed-"+table+".tsv"),schemas[table],(v for k,v in sorted(drafts[table].items())))
    save(OUT/"proposed-scorecard-sources.tsv",schemas["scorecard-sources"],material)
    save(OUT/"empty-assessments.tsv",schemas["assessments"],[])
    projected = [dict(r,role=assessment_role(r["role"])) for _,r in sorted(drafts["assessments"].items())]
    save(OUT/"native-assessment-proposals.tsv",schemas["assessments"],projected)
    audit = []
    for name, updates in drafts.items():
        for key,row in sorted(updates.items()):
            old = previous[name].get(key)
            if old == row:
                operation = "existing row included in draft"
            else:
                operation = "added" if old is None else "updated"
            audit.append({"table":name,"id":key[0],"study_or_family":key[1] if len(key)>1 else "","operation":operation,"local_reference":row.get("local_reference","")})
    save(OUT/"proposal-audit.tsv",["table","id","study_or_family","operation","local_reference"],audit)
    print(f"{len(changed_ids)} decisions, {len(material)} complete family rows, {len(drafts['assessments'])} assessment proposals")

if __name__ == "__main__":
    merge()
