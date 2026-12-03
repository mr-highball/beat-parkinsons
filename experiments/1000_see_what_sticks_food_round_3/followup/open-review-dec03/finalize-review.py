"""Publish individual review dispositions against the installed, stock-validated Round 3 decisions."""
import argparse
import csv
import datetime as dt
import io
import subprocess
from collections import Counter
from pathlib import Path

PACKET = Path(__file__).resolve().parent
ROUND = PACKET.parents[1]
ROOT = ROUND.parents[1]
BASE = "b5f30272582763c91365d45b4f356f9f53dd67b2"


def table(data):
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")), delimiter="\t", quoting=csv.QUOTE_NONE)
    rows = list(reader)
    if not reader.fieldnames or any(None in r or None in r.values() for r in rows):
        raise ValueError("Missing TSV header or cells")
    return reader.fieldnames, rows


def file_rows(path):
    return table(path.read_bytes())[1]


def by_id(rows):
    indexed = {r["id"]: r for r in rows}
    if len(indexed) != len(rows):
        raise ValueError("Duplicate identifier")
    return indexed


def render(fields, rows):
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fields, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, quotechar=None)
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


def save(path, data, check):
    if path.is_file() and path.read_bytes() == data:
        return
    if check:
        raise ValueError(f"Regenerated content differs at {path.name}")
    tmp = path.with_name(path.name + ".review-tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def origin(path):
    relative = path.relative_to(ROOT).as_posix()
    return subprocess.check_output(["git", "show", f"{BASE}:{relative}"], cwd=ROOT)


def review(args):
    eligible = by_id(file_rows(PACKET / "baseline.tsv"))
    old = by_id(file_rows(PACKET / "directional-controls.tsv"))
    current = by_id(file_rows(ROUND / "verdicts.tsv"))
    cards = by_id(file_rows(ROUND / "followup/scorecards.tsv"))
    if len(eligible) != 906 or len(old) != 94 or set(current) != eligible.keys() | old.keys() or set(current) != set(cards):
        raise ValueError("Unexpected claim population")
    status_path = ROUND / "followup/research-status.tsv"
    status_header, original_status = table(origin(status_path))
    statuses = by_id(original_status)
    installed_statuses = by_id(file_rows(status_path))
    search_rows = file_rows(PACKET / "europepmc-searches.tsv")
    responses = {r["key"]: r for r in search_rows}
    search_map = {}
    for item in file_rows(PACKET / "europepmc-plan.tsv"):
        search_map.setdefault(item["id"], []).append(item["key"])
    if len(responses) != len(search_rows) or set(search_map) != set(eligible):
        raise ValueError("Discovery receipts and cohort do not align")
    status_date = dt.date.fromisoformat(args.review_date).isoformat()
    all_rows = {}
    counts = Counter()
    for group in sorted({r["group"] for r in eligible.values()}):
        path = PACKET / "cohorts" / group / "dispositions.tsv"
        expected = {k for k, r in eligible.items() if r["group"] == group}
        group_rows = by_id(file_rows(path))
        if set(group_rows) != expected:
            raise ValueError(f"Incomplete or extraneous IDs in cohort {group}")
        for ident, row in group_rows.items():
            base = eligible[ident]
            for key, bcol in (("ingredient","ingredient"),("preparation","preparation"),("symptom","symptom"),("frozen_direction","direction")):
                if row[key] != base[bcol]:
                    raise ValueError(f"Frozen field {key} differs at {ident}")
            if not all(row[k].strip() for k in ("disposition","applicability","competing_evidence","search_refs","open_gaps")):
                raise ValueError(f"Missing review trail at {ident}")
            raw_state = row["disposition"].casefold()
            if any(token in raw_state for token in ("pending", "unreviewed", "checkpoint only", "not reviewed")):
                raise ValueError(f"Review remains pending at {ident}")
            keys = search_map[ident]
            if len(keys) != 2 or any(k not in responses for k in keys):
                raise ValueError(f"Missing planned search receipt at {ident}")
            v, c = current[ident], cards[ident]
            verdict, effect = v["verdict"], c["symptom_effect"]
            expected_verdict = "Unknown"
            if effect in ("eases","worsens"):
                aligned = (effect == "eases") == (base["direction"] == "reduces")
                expected_verdict = "Maybe True" if aligned else "Maybe False"
            if verdict != expected_verdict or (effect == "none") != (c["tier"] == "open"):
                raise ValueError(f"Clinical effect and frozen direction disagree at {ident}")
            if row["candidate_verdict"] not in ("Maybe True","Maybe False","Unknown") or row["candidate_effect"] not in ("eases","worsens","none"):
                raise ValueError(f"Unrecognized candidate at {ident}")
            if verdict != "Unknown" and (effect, verdict) != (row["candidate_effect"],row["candidate_verdict"]):
                raise ValueError(f"Published proposal and validated decision disagree at {ident}")
            provisional = verdict == "Unknown" and row["candidate_verdict"] != "Unknown"
            counts[(group, verdict, effect, row["candidate_verdict"] if provisional else "")] += 1
            all_rows[ident] = dict(id=ident, group=group, ingredient=base["ingredient"], preparation=base["preparation"], symptom=base["symptom"],
                frozen_direction=base["direction"], baseline_verdict="Unknown", reviewed_verdict=verdict, symptom_effect=effect, tier=c["tier"],
                confidence=v["confidence"], provisional_only=row["candidate_verdict"] if provisional else "none",
                cohort_disposition=row["disposition"], source_ids=row["source_ids"], assessed_comparison=row["applicability"],
                competing_evidence=row["competing_evidence"], cohort_searches=row["search_refs"], europepmc_keys="|".join(keys),
                europepmc_status="|".join(responses[k]["status"] for k in keys), open_gaps=row["open_gaps"])
            status = statuses[ident]
            status["last_checked_utc"] = status_date
            status["search_basis"] += " | December 2026 Round 3 follow-up: native Oracle archive, exact claim and cross-round lookups, independent literature and dated primary-source screening; see followup/open-review-dec03/dispositions.tsv ID " + ident + "."
            status["open_gaps"] = row["open_gaps"]
    if set(all_rows) != set(eligible):
        raise ValueError("Unreviewed baseline claim")
    for ident, ctrl in old.items():
        if current[ident]["verdict"] != ctrl["baseline_verdict"] or cards[ident]["symptom_effect"] != ctrl["baseline_effect"]:
            raise ValueError(f"Directional control changed at {ident}")
    if any(installed_statuses[k] != src and installed_statuses[k] != statuses[k] for k, src in by_id(table(origin(status_path))[1]).items()):
        raise ValueError("Another research-status edit would be overwritten")
    output = [all_rows[k] for k in sorted(all_rows)]
    check = args.check
    save(PACKET / "dispositions.tsv", render(list(output[0]), output), check)
    summary = [dict(group=g, reviewed_verdict=v, symptom_effect=e, provisional_only=p or "none", claims=n) for (g,v,e,p),n in sorted(counts.items())]
    save(PACKET / "summary.tsv", render(list(summary[0]), summary), check)
    save(status_path, render(status_header, [statuses[k] for k in sorted(statuses)]), check)
    print(f"{len(eligible)} reviewed and {len(old)} original directional controls verified")
    print(dict(Counter(r["reviewed_verdict"] for r in output)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review-date", required=True, help="UTC date the follow-up was completed, YYYY-MM-DD.")
    parser.add_argument("--check", action="store_true")
    review(parser.parse_args())
