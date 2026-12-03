"""Reconstruct the Round 3 eligibility queue and reproducible searches from its public Git baseline."""
import argparse
import csv
import hashlib
import io
import subprocess
from collections import Counter
from pathlib import Path

BASE = "b5f30272582763c91365d45b4f356f9f53dd67b2"
ROUND = "experiments/1000_see_what_sticks_food_round_3"
HERE = Path(__file__).resolve().parent
CHECKS = ("lab_clinical_checked", "cultural_checked", "scorecard_checked")
OUTCOMES = {
    "attention impairment": ["attention", "sustained attention", "selective attention"],
    "executive function impairment": ["executive control", "cognitive flexibility", "Stroop"],
    "swallowing difficulty severity": ["swallowing", "deglutition", "aspiration"],
    "orthostatic lightheadedness severity": ["orthostatic intolerance", "orthostatic symptoms", "presyncope"],
    "olfactory impairment severity": ["olfaction", "odor identification", "smell identification"],
    "daily off time": ["wearing off", "motor fluctuations", "off periods"],
    "insomnia severity": ["insomnia", "sleep latency", "sleep maintenance", "sleep onset"],
    "postural instability severity": ["postural control", "postural sway", "standing balance"],
    "depressive symptom severity": ["depressive symptoms", "depression score"],
    "pain severity": ["pain severity", "pain score"],
    "daytime sleepiness severity": ["Epworth", "somnolence"],
    "dream enactment frequency": ["REM sleep behaviour disorder", "REM sleep behavior disorder"],
}
STUDY = '(TITLE_ABS:random* OR TITLE_ABS:placebo OR TITLE_ABS:crossover OR TITLE_ABS:"cross-over" OR TITLE_ABS:"controlled trial" OR PUB_TYPE:"Clinical Trial")'
PD = '(TITLE_ABS:parkinson* OR MESH:"Parkinson Disease")'

def blob(repo, path):
    return subprocess.check_output(["git", "-C", str(repo), "show", f"{BASE}:{ROUND}/{path}"])

def columns(data):
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig")), delimiter="\t"))

def write_tsv(name, header, rows):
    with (HERE / name).open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, delimiter="\t", lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)

def terms(words):
    return list(dict.fromkeys(x.strip() for x in words if x.strip()))

def fields(values):
    return "(" + " OR ".join(f'TITLE_ABS:"{x}"' for x in terms(values)) + ")"

def build(repo):
    freeze_bytes = blob(repo, "freeze.tsv")
    if hashlib.sha256(freeze_bytes).hexdigest() != blob(repo, "freeze.sha256").decode().strip():
        raise ValueError("Frozen claim hash mismatch")
    freeze = columns(freeze_bytes)
    def keyed(path):
        source = columns(blob(repo, path))
        indexed = {row["id"]: row for row in source}
        if len(indexed) != len(source) or set(indexed) != {f["id"] for f in freeze}:
            raise ValueError(f"Misaligned claim ledger {path}")
        return indexed
    verdict, status, card = (keyed(x) for x in ("verdicts.tsv", "followup/research-status.tsv", "followup/scorecards.tsv"))
    assess = Counter(r["id"] for r in columns(blob(repo, "followup/assessments.tsv")))
    families = Counter(r["id"] for r in columns(blob(repo, "followup/scorecard-sources.tsv")))
    vocab = {r["symptom"]: r["aliases"].split("|") for r in columns(blob(repo, "symptoms.tsv"))}
    foods = {r["ingredient"]: r for r in columns((HERE/"exposure-terms.tsv").read_bytes())}
    eligible, controls, plans = [], [], []
    counts = Counter()
    for f in freeze:
        ident, food, symptom = f["id"], f["ingredient"], f["symptom"]
        v, s, c = verdict[ident], status[ident], card[ident]
        if c["rubric_version"] != "1" or s["research_status"] != "researched" or any(s[k] != "yes" for k in CHECKS):
            raise ValueError(f"Unaccounted review state at {ident}")
        if (v["verdict"] == "Unknown") != (c["tier"] == "open" and c["symptom_effect"] == "none" and v["confidence"] == "50"):
            raise ValueError(f"Verdict/scorecard conflict at {ident}")
        group = foods[food]["group"]
        parts = [ident, group, food, f["preparation"], symptom, f["direction"], v["verdict"], v["confidence"], c["tier"], c["symptom_effect"], s["research_status"], assess[ident], families[ident], v["search_record"], s["open_gaps"]]
        if v["verdict"] != "Unknown":
            controls.append(parts)
            continue
        counts[group] += 1
        eligible.append(parts)
        named = foods[food]["named_food_terms"].split("|")
        related = foods[food]["related_discovery_terms"].split("|")
        symptom_words = [symptom, *vocab[symptom], *OUTCOMES.get(symptom, [])]
        symptom_query = fields(symptom_words)
        for mode, query in [
            ("pd", f"{fields(named + related)} AND {PD} AND {symptom_query}"),
            ("comparison", f"{fields(named)} AND {symptom_query} AND {STUDY}"),
        ]:
            plans.append([f"R3-{ident}-{mode}", ident, group, food, f["preparation"], symptom, mode, query])
    if len(freeze) != 1000 or len(controls) != 94 or counts != Counter(a=184,b=174,c=180,d=193,e=175):
        raise ValueError(f"Baseline identity or coverage changed: {counts}")
    header = ["id","group","ingredient","preparation","symptom","direction","baseline_verdict","baseline_confidence","baseline_tier","baseline_effect","research_status","prior_assessments","prior_families","baseline_search_record","baseline_gap"]
    write_tsv("baseline.tsv",header,eligible)
    write_tsv("directional-controls.tsv",header,controls)
    write_tsv("europepmc-plan.tsv",["key","id","group","ingredient","preparation","symptom","search","query"],plans)
    print(f"{len(eligible)} eligible, {len(controls)} controls, {len(plans)} planned searches, {sorted(counts.items())}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    build(parser.parse_args().repo)
