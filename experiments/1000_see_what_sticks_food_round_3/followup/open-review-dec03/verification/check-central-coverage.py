"""Verify the completed Round 3 Europe PMC search-to-screen chain, without network access."""
import argparse
import csv
import hashlib
import io
import json
import subprocess
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import parse_qs, urlsplit


PACKET = Path(__file__).resolve().parents[1]
ROUND = PACKET.parents[1]
ROOT = ROUND.parents[1]
BASE = "b5f30272582763c91365d45b4f356f9f53dd67b2"
RECEIPT = Path(__file__).with_name("central-coverage.json")
SCREENS = {
    "a": ("central-discovery-screen.tsv", "disposition"),
    "b": ("central-primary-screen.tsv", "comparative_scope"),
    "c": ("central-europepmc-screen.tsv", "screen"),
    "d": ("central-europepmc-screen.tsv", "applicability"),
    "e": ("central-title-screen.tsv", "source_disposition"),
}


def check(test, message):
    if not test:
        raise ValueError(message)


def records(data):
    with io.StringIO(data.decode("utf-8-sig"), newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t", strict=True))
    check(all(None not in row and all(v is not None for v in row.values()) for row in rows),
          "Malformed TSV row")
    return rows


def keyed(rows, make_key, table):
    result = {}
    for row in rows:
        key = make_key(row)
        check(key and key not in result, f"{table}: duplicate or blank key {key!r}")
        result[key] = row
    return result


def same(actual, expected, name):
    if actual != expected:
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        raise ValueError(f"{name}: {len(missing)} missing, {len(extra)} extra; "
                         f"examples {missing[:3]} and {extra[:3]}")


def verify():
    hashes = {}

    def tracked(path):
        content = path.read_bytes()
        hashes[path.relative_to(ROOT).as_posix()] = hashlib.sha256(
            content.replace(b"\r\n", b"\n")).hexdigest()
        return records(content)

    frozen = keyed(tracked(ROUND / "freeze.tsv"), lambda r: r["id"], "freeze")
    rel = (ROUND / "verdicts.tsv").relative_to(ROOT).as_posix()
    original = subprocess.check_output(["git", "-C", str(ROOT), "show", BASE + ":" + rel])
    verdicts = keyed(records(original), lambda r: r["id"], "pinned verdicts")
    same(set(frozen), set(verdicts), "frozen versus pinned verdict IDs")
    eligible = keyed(tracked(PACKET / "baseline.tsv"), lambda r: r["id"], "eligible")
    controls = keyed(tracked(PACKET / "directional-controls.tsv"), lambda r: r["id"], "controls")
    same(set(eligible), {i for i, r in verdicts.items() if r["verdict"] == "Unknown"},
         "eligible IDs against original verdicts")
    same(set(controls), set(frozen) - set(eligible), "directional control IDs")
    check(len(frozen) == 1000 and len(eligible) == 906, "Unexpected frozen scope")
    for claim, row in {**eligible, **controls}.items():
        check(row["group"] in SCREENS and row["baseline_verdict"] == verdicts[claim]["verdict"],
              f"{claim}: baseline disposition or group mismatch")
        check(all(row[field] == frozen[claim][field]
                  for field in ("ingredient", "preparation", "symptom", "direction")),
              f"{claim}: frozen exposure, symptom or direction mismatch")

    plan = keyed(tracked(PACKET / "europepmc-plan.tsv"), lambda r: r["key"], "plan")
    receipts = keyed(tracked(PACKET / "europepmc-searches.tsv"), lambda r: r["key"], "receipts")
    expected_queries = {f"R3-{claim}-{route}" for claim in eligible for route in ("pd", "comparison")}
    same(set(plan), expected_queries, "query plan")
    same(set(receipts), expected_queries, "provider receipts")
    hits = tracked(PACKET / "europepmc-hit-map.tsv")
    by_query = defaultdict(set)
    by_claim_record = defaultdict(set)
    record_groups = defaultdict(set)
    for hit in hits:
        key, claim, record = hit["key"], hit["id"], hit["provider_record"]
        check(key in plan and claim == plan[key]["id"], f"Invalid provider hit {key} / {claim}")
        check(record and record not in by_query[key], f"Duplicate or blank provider hit {key} / {record}")
        by_query[key].add(record)
        by_claim_record[claim, record].add(key)
        record_groups[record].add(eligible[claim]["group"])

    for key, query in plan.items():
        claim, receipt = query["id"], receipts[key]
        check(claim in eligible and key == f"R3-{claim}-{query['search']}", f"{key}: plan identity")
        check(all(query[field] == eligible[claim][field] for field in
                  ("group", "ingredient", "preparation", "symptom")), f"{key}: plan scope")
        check(receipt["id"] == claim and receipt["group"] == query["group"], f"{key}: receipt scope")
        url = urlsplit(receipt["url"])
        check(url.hostname == "www.ebi.ac.uk" and url.path == "/europepmc/webservices/rest/search"
              and parse_qs(url.query).get("query") == [query["query"]], f"{key}: provider query URL")
        check(receipt["status"] == "retrieved" and receipt["searched_utc"].strip()
              and int(receipt["pages"]) > 0, f"{key}: incomplete provider receipt")
        check(int(receipt["reported"]) == int(receipt["retrieved"]) == len(by_query[key]),
              f"{key}: provider total/retrieved/unique hit-map count disagree")

    bibliography = keyed(tracked(PACKET / "europepmc-records.tsv"),
                         lambda r: f"{r['source']}:{r['record']}", "bibliography")
    same(set(bibliography), set(record_groups), "bibliographic IDs versus hit map")
    check(len(plan) == 1812 and len(bibliography) == 767, "Unexpected final provider inventory")
    check(all(r["source"].strip() and r["record"].strip() and r["title"].strip()
              for r in bibliography.values()), "Blank bibliographic identity or title")

    seen = set()
    groups = {}
    for group, (file_name, text_field) in SCREENS.items():
        path = PACKET / "cohorts" / group / file_name
        rows = tracked(path)
        expected = {pair for pair in by_claim_record if eligible[pair[0]]["group"] == group}
        screened = set()
        for row in rows:
            record = row["record_key"]
            check(record in bibliography, f"{group}: unknown record {record}")
            check(row[text_field].strip(), f"{group}/{record}: blank reviewer disposition")
            raw_claim_ids = row["claim_ids"] if group == "e" else row["id"]
            claim_ids = raw_claim_ids.split("|")
            check(all(claim_ids) and len(claim_ids) == len(set(claim_ids)),
                  f"{group}/{record}: invalid claim IDs")
            for field in ("title", "pmid", "pmcid", "doi"):
                if field in row:
                    check(row[field] == bibliography[record][field],
                          f"{group}/{record}: {field} differs from provider record")
            search_keys = set(row["search_keys"].split("|"))
            check(all(k in plan and record in by_query[k] for k in search_keys),
                  f"{group}/{record}: reviewer cites an unrelated query")
            for claim in claim_ids:
                pair = (claim, record)
                check(claim in eligible and eligible[claim]["group"] == group,
                      f"{group}/{record}: wrong frozen claim or group {claim}")
                check(pair not in screened and pair not in seen, f"{group}: duplicate screen {pair}")
                claim_queries = {k for k in search_keys if plan[k]["id"] == claim}
                same(claim_queries, by_claim_record.get(pair, set()), f"{group}/{claim}/{record}: query links")
                screened.add(pair)
        same(screened, expected, f"{group}: screened claim-record pairs")
        seen.update(screened)
        group_queries = [key for key in plan if plan[key]["group"] == group]
        groups[group] = {
            "eligible_claims": sum(r["group"] == group for r in eligible.values()),
            "provider_queries": len(group_queries),
            "query_hit_rows": sum(len(by_query[k]) for k in group_queries),
            "distinct_bibliographic_ids": len({record for _, record in expected}),
            "reviewer_table_rows": len(rows),
            "screened_claim_record_pairs": len(screened),
            "missing_pairs": 0,
            "extra_pairs": 0,
            "reviewer_file": path.relative_to(PACKET).as_posix(),
            "reviewer_disposition_column": text_field,
        }
    same(seen, set(by_claim_record), "all reviewer screens versus provider routing")
    return {
        "status": "verified",
        "scope": "Offline identity, query, count and presence checks. Reviewer interpretations and provider indexing completeness are outside this test.",
        "frozen_verdict_baseline": BASE,
        "frozen_claims": len(frozen),
        "eligible_claims": len(eligible),
        "directional_controls": len(controls),
        "provider_queries": len(plan),
        "provider_reported_total": sum(int(r["reported"]) for r in receipts.values()),
        "provider_retrieved_total": sum(int(r["retrieved"]) for r in receipts.values()),
        "query_hit_rows": len(hits),
        "zero_hit_queries": sum(not by_query[k] for k in plan),
        "distinct_bibliographic_ids": len(bibliography),
        "distinct_claim_record_pairs": len(by_claim_record),
        "screened_claim_record_pairs": len(seen),
        "missing_pairs": 0,
        "extra_pairs": 0,
        "groups": groups,
        "input_hash_basis": "SHA-256, UTF-8 bytes with CRLF normalized to LF, preserving remaining content.",
        "input_sha256": hashes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="save the verified receipt next to this script")
    mode.add_argument("--check-receipt", action="store_true", help="recompute and compare the saved receipt")
    args = parser.parse_args()
    report = verify()
    if args.check_receipt:
        check(json.loads(RECEIPT.read_text(encoding="utf-8")) == report, "Saved receipt differs")
    encoded = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.write:
        RECEIPT.write_bytes(encoded.encode("utf-8"))
    print(encoded, end="")


if __name__ == "__main__":
    main()
