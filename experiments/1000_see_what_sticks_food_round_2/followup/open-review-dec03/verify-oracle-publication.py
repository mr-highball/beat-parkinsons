"""Check the 886 eligible publications and 114 control publications against Git and MCP receipts."""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
import subprocess


BASELINE = "cfd091baea45e595f08a715b40ddd5591bdb0aac"
ROUND = "experiments/1000_see_what_sticks_food_round_2/"


def rows(text):
    return list(csv.DictReader(io.StringIO(text), delimiter="\t"))


def claim_payloads(text):
    head, *data = text.splitlines()
    by_claim = defaultdict(list)
    for line in data:
        by_claim[line.partition("\t")[0]].append(line)
    return {
        key: hashlib.sha256("\n".join([head, *lines]).encode()).hexdigest()
        for key, lines in by_claim.items()
    }, hashlib.sha256(head.encode()).hexdigest()


def check(root, revision, packet, label=""):
    def read_git(rev, path):
        return subprocess.check_output(
            ["git", "-C", str(root), "show", f"{rev}:{ROUND}{path}"]
        ).decode("utf-8-sig")

    def keyed(rev, path):
        values = rows(read_git(rev, path))
        mapped = {row["id"]: row for row in values}
        if len(values) != 1000 or len(mapped) != len(values):
            raise ValueError(f"{rev}:{path} does not contain 1000 unique IDs")
        return mapped

    canonical = keyed(revision, "verdicts.tsv")
    baseline = keyed(BASELINE, "verdicts.tsv")
    cards = keyed(revision, "followup/scorecards.tsv")
    statuses = keyed(revision, "followup/research-status.tsv")
    decisions, _ = claim_payloads(read_git(revision, "followup/scorecards.tsv"))
    families_text = read_git(revision, "followup/scorecard-sources.tsv")
    families, empty_families = claim_payloads(families_text)
    family_counts = Counter(row["id"] for row in rows(families_text))
    receipt_meta = {}
    outcomes = Counter()
    tiers = Counter()
    displays = Counter()
    client_effects = Counter()
    represented = set()
    for phase, expected_ids in (
        ("committed", {i for i, r in baseline.items() if r["verdict"] == "Unknown"}),
        ("controls", {i for i, r in baseline.items() if r["verdict"] != "Unknown"}),
    ):
        name = phase + ("-" + label if label else "")
        path = packet / f"oracle-{name}.tsv"
        contents = path.read_bytes()
        received = rows(contents.decode("utf-8-sig"))
        ids = {r["id"] for r in received}
        if ids != expected_ids or len(received) != len(ids) or represented & ids:
            raise ValueError(f"{phase} receipt does not exactly cover its frozen cohort")
        represented.update(ids)
        for r in received:
            i = r["id"]
            verdict = canonical[i]["verdict"]
            status = statuses[i]["research_status"]
            display = "Unknown (Researched)" if verdict == "Unknown" and status == "researched" else verdict
            if not (
                r["revision"] == revision and r["published_status"] == "recorded"
                and r["draft_status"] == "valid_draft" and r["rubric_version"] == cards[i]["rubric_version"]
                and r["canonical_verdict"] == r["published_verdict"] == r["expected_verdict"] == verdict
                and r["research_status"] == status and r["display_verdict"] == display
                and r["research_tier"] == cards[i]["tier"]
                and Decimal(r["score_anchor"]) == Decimal(r["confidence"]) == Decimal(canonical[i]["confidence"])
                and r["client_symptom_effect"] == cards[i]["symptom_effect"]
                and r["decision_tsv_sha256"] == decisions[i]
                and r["sources_tsv_sha256"] == families.get(i, empty_families)
                and sum(int(r[key]) for key in ("easing_families","worsening_families","context_families","uncertain_families")) == family_counts[i]
            ):
                raise ValueError(f"{phase} failed native/canonical comparison for {i}")
            outcomes[verdict] += 1
            tiers[cards[i]["tier"]] += 1
            displays[display] += 1
            client_effects[r["client_symptom_effect"]] += 1
        receipt_meta[phase] = {"rows": len(ids), "sha256": hashlib.sha256(contents).hexdigest()}
    if represented != set(canonical) or len(represented) != 1000:
        raise ValueError("Combined publication coverage is incomplete")
    result = dict(reviewed_commit=revision, baseline_commit=BASELINE, unique_round2_publications=len(represented),
                  scorecard_family_rows=sum(family_counts.values()), published_verdicts=outcomes,
                  native_displays=displays, native_tiers=tiers, client_symptom_effects=client_effects,
                  receipts=receipt_meta)
    path = packet / ("oracle-publication" + ("-" + label if label else "") + ".json")
    path.write_text(json.dumps(result, indent=2, sort_keys=True)+"\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("revision")
    parser.add_argument("packet", type=Path)
    parser.add_argument("--label", default="")
    args = parser.parse_args()
    print(json.dumps(check(args.root, args.revision, args.packet, args.label), indent=2))

