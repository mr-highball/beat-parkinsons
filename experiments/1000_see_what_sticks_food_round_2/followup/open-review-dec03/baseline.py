"""Replay the December 3 target from a pinned Git snapshot. Run from the repository root."""
import csv
import hashlib
import io
import subprocess
from collections import Counter
from pathlib import Path

REVISION = "cfd091baea45e595f08a715b40ddd5591bdb0aac"
ROUND = "experiments/1000_see_what_sticks_food_round_2/"
PACKET = Path(__file__).resolve().parent

def blob(name):
    return subprocess.check_output(["git", "show", f"{REVISION}:{ROUND}{name}"])

def table(name):
    return list(csv.DictReader(io.StringIO(blob(name).decode("utf-8-sig")), delimiter="\t"))

def keyed(name):
    rows = table(name)
    result = {r["id"]: r for r in rows}
    if len(result) != len(rows):
        raise ValueError(f"Duplicate claim ID in {name}")
    return result

def build():
    fields = ["id", "ingredient", "preparation", "symptom", "direction", "baseline_verdict",
              "baseline_confidence", "baseline_tier", "baseline_status", "prior_studies",
              "prior_families", "prior_query_ids", "baseline_gap"]
    freeze, verdicts, cards, status = (keyed(n) for n in
        ["freeze.tsv", "verdicts.tsv", "followup/scorecards.tsv", "followup/research-status.tsv"])
    expected_hash = blob("freeze.sha256").decode().strip().split()[0]
    if hashlib.sha256(blob("freeze.tsv")).hexdigest() != expected_hash:
        raise ValueError("Frozen claim hash mismatch")
    if not (len(freeze) == 1000 and freeze.keys() == verdicts.keys() == cards.keys() == status.keys()):
        raise ValueError("Round 2 ledger identity mismatch")
    families = Counter(r["id"] for r in table("followup/scorecard-sources.tsv"))
    studies = Counter(r["id"] for r in table("followup/assessments.tsv"))
    total = 0
    with (PACKET / "baseline.tsv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, quotechar=None)
        writer.writerow(fields)
        for ident, f in freeze.items():
            v, c, s = verdicts[ident], cards[ident], status[ident]
            if v["verdict"] != "Unknown":
                if c["tier"] == "open" or s["research_status"] != "researched":
                    raise ValueError(f"Additional unresolved condition at {ident}")
                continue
            if not (c["tier"] == "open" and c["symptom_effect"] == "none" and v["confidence"] == "50"
                    and s["research_status"] == "researched" and c["rubric_version"] == "1"
                    and all(s[k] == "yes" for k in ["lab_clinical_checked","cultural_checked","scorecard_checked"])):
                raise ValueError(f"Baseline open/status discrepancy at {ident}")
            writer.writerow([ident, f["ingredient"], f["preparation"], f["symptom"], f["direction"],
                             v["verdict"], v["confidence"], c["tier"], s["research_status"], studies[ident],
                             families[ident], v["search_record"], s["open_gaps"]])
            total += 1
    print(f"{len(freeze)} frozen; {total} eligible; {Counter(v['verdict'] for v in verdicts.values())}")

if __name__ == "__main__":
    build()
