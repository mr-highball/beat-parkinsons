"""Reproduce the December search and gap audit without writing files or using the network."""
import argparse
import collections
import csv
import gzip
import hashlib
import io
import json
import pathlib
import subprocess
from urllib.parse import parse_qs, urlsplit

PACKET = pathlib.Path(__file__).resolve().parents[1]
ROUND = PACKET.parents[1]
ROOT = ROUND.parents[1]
RECEIPT_HASHES = {}


def check(test, message):
    if not test:
        raise ValueError(message)


def rows(data):
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig")), delimiter="\t", quoting=csv.QUOTE_NONE))


def packet_bytes(name):
    data = (PACKET / name).read_bytes()
    RECEIPT_HASHES[name] = hashlib.sha256(data).hexdigest()
    return data


def table(name):
    return rows(packet_bytes(name))


def unique(records, key):
    out = {r[key]: r for r in records}
    check(len(out) == len(records), f"Repeated {key} in table")
    return out


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args])


def canonical(revision, relative):
    path = (ROUND / relative).relative_to(ROOT).as_posix()
    return rows(git("cat-file", "blob", f"{revision}:{path}"))


def provider_audit(name, query_column, metadata_files, screen_file, screen_key, queue):
    initial = unique(table(name + "-queries.tsv"), "key")
    queries = {k: r.copy() for k, r in initial.items()}
    retries = table("epmc-retries.tsv") if name == "epmc" else []
    failed = {k for k, r in initial.items() if r["status"] != "retrieved"}
    check(failed == set(unique(retries, "key")), f"{name} retry coverage")
    for row in retries:
        queries[row["key"]].update(row)
    coverage, returned = {}, []
    for key, r in queries.items():
        ids = r["eligible_ids"].split("|")
        params = parse_qs(urlsplit(r["url"]).query)
        param = {"pubmed": "term", "registry": "query.intr", "epmc": "query"}[name]
        check(params.get(param) == [r["query"]], f"{key} executable URL")
        if name == "registry":
            check(params.get("query.cond") == ["Parkinson Disease"], f"{key} registry condition")
        check(r["status"] == "retrieved" and r["date_utc"], f"{key} retrieval")
        hits = r["ids"].split("|") if r["ids"] else []
        check(len(set(hits)) == len(hits) == int(r["retrieved"]) == int(r["returned"]), f"{key} result count")
        returned.extend(hits)
        for cid in ids:
            check(cid not in coverage and queue[cid][query_column] == key, f"{key} claim pointer {cid}")
            check(queue[cid]["ingredient"] == r["ingredient"], f"{key} ingredient")
            if name == "epmc":
                check(len(ids) == 1 and queue[cid]["symptom"] == r["symptom"], f"{key} symptom")
            coverage[cid] = len(hits)
    check(coverage.keys() == queue.keys(), f"{name} missing claim")
    metadata = set().union(*[set(unique(table(f), "id")) for f in metadata_files])
    screened = set(unique(table(screen_file), screen_key))
    check(set(returned) == metadata == screened, f"{name} missing or extra result, metadata or screen")
    return (name, len(initial), len(coverage), len(retries), sum(bool(r["ids"]) for r in queries.values()),
            len(returned), len(metadata)), coverage


def native_audit(stem, eligible):
    status = json.loads(packet_bytes(stem + "-status.json"))
    catalog = status["catalog"]
    check(catalog["ready"] and not catalog["read_errors"] and catalog["inventoried"] == catalog["indexed"], stem)
    searches = table(stem + "-searches.tsv")
    columns = ("scope", "source_kind", "route", "terms", "expected_path")
    key = lambda r: tuple(r[c] for c in columns)
    expected = {key(r): int(r["total_paths"]) for r in searches}
    check(len(expected) == len(searches), f"{stem} duplicate query")
    count = collections.Counter()
    ranked_pairs = set()
    for r in rows(gzip.decompress(packet_bytes(stem + "-candidates.tsv.gz"))):
        k = key(r)
        check(k in expected and r["path"] and (k, r["path"]) not in ranked_pairs, f"{stem} repeated path")
        ranked_pairs.add((k, r["path"]))
        count[k] += 1
        check(int(r["rank"]) == count[k], f"{stem} rank discontinuity")
    for r in searches:
        check(count[key(r)] == int(r["retrieved_paths"]) == expected[key(r)], f"{stem} incomplete ranks")
        check(int(r["catalog_revision"]) == catalog["revision"], f"{stem} catalog revision")
    claim_searches = [r for r in searches if r["scope"].isdigit()]
    check({r["scope"] for r in claim_searches} == eligible, f"{stem} claim coverage")
    return (stem, status["claims"]["revision"][:12], catalog["indexed"], len(searches), len(claim_searches),
            sum(count.values()), sum(v == 0 for v in expected.values()))


def render(revision):
    sha = git("rev-parse", "--verify", revision + "^{commit}").decode().strip()
    baseline = unique(table("baseline.tsv"), "id")
    queue = unique(table("dispositions.tsv"), "id")
    oracle_base = unique(table("oracle-baseline.tsv"), "id")
    eligible = set(baseline)
    check(len(eligible) == 886 and eligible == queue.keys() == oracle_base.keys(), "Baseline cohort mismatch")
    group_rows, originals = {}, {}
    for group in "abcde":
        path = group + "/dispositions.tsv"
        originals[path] = unique(table(path), "id")
        for cid in originals[path]:
            check(cid not in group_rows, f"{cid} duplicate reviewer ownership")
            group_rows[cid] = group
    check(group_rows.keys() == eligible, "Reviewer coverage")
    resolved = {}
    for cid, group in group_rows.items():
        path, separator, row_id = queue[cid]["per_claim_record"].rpartition(" row ")
        check(separator and row_id == cid, f"{cid} reviewer pointer")
        permitted = {group + "/dispositions.tsv", group + "/full-native-addendum/dispositions-replace.tsv"}
        check(path in permitted, f"{cid} reviewer path {path}")
        if path not in originals:
            originals[path] = unique(table(path), "id")
        resolved[cid] = originals[path][cid]
    for path, indexed in originals.items():
        if "/full-native-addendum/" in path:
            check(set(indexed) == {c for c, r in queue.items() if r["per_claim_record"] == f"{path} row {c}"},
                  f"{path} unreferenced replacement row")
    group_rows = resolved
    freeze = unique(canonical(sha, "freeze.tsv"), "id")
    verdicts = unique(canonical(sha, "verdicts.tsv"), "id")
    cards = unique(canonical(sha, "followup/scorecards.tsv"), "id")
    source_rows = [r for r in canonical(sha, "followup/scorecard-sources.tsv") if r["id"] in eligible]
    by_claim = collections.defaultdict(list)
    for r in source_rows:
        by_claim[r["id"]].append(r)
    check(len(source_rows) == len({(r["id"], r["family"]) for r in source_rows}), "Duplicate claim/family")
    for cid, r in queue.items():
        for col in ("ingredient", "preparation", "symptom"):
            check(len({r[col], baseline[cid][col], freeze[cid][col], group_rows[cid][col], oracle_base[cid][col]}) == 1,
                  f"{cid} {col} divergence")
        check(r["frozen_direction"] == baseline[cid]["direction"] == freeze[cid]["direction"], f"{cid} direction")
        check(r["open_gap"].strip() and r["disposition_detail"].strip(), f"{cid} gap/decision")
        check(r["oracle_receipt"] == f"oracle-baseline.tsv row {cid}", f"{cid} baseline Oracle pointer")
        check(r["canonical_verdict"] == verdicts[cid]["verdict"] and r["canonical_tier"] == cards[cid]["tier"] and
              r["canonical_symptom_effect"] == cards[cid]["symptom_effect"], f"{cid} selected revision differs from queue")
    outputs = [
        provider_audit("pubmed", "pubmed_query", ["pubmed-records.tsv"], "pubmed-title-screen.tsv", "study", queue),
        provider_audit("registry", "registry_query", ["registry-records.tsv"], "registry-screen.tsv", "id", queue),
        provider_audit("epmc", "europe_pmc_query", ["epmc-records.tsv", "epmc-retry-records.tsv"],
                       "epmc-title-screen.tsv", "source_id", queue),
    ]
    native = [native_audit(stem, eligible) for stem in ("oracle-scoped_pairs", "oracle-refresh")]
    open_ids = {cid for cid in eligible if verdicts[cid]["verdict"] == "Unknown"}
    signed_ids = eligible - open_ids
    effects = {cid: {r["observed_effect"] for r in by_claim[cid]} for cid in eligible}
    measured = {"eases", "worsens", "null", "mixed"}
    flags = {"N": "null", "M": "mixed", "W": "worsens"}
    signed_rows = [r for r in source_rows if r["claim_effect"] != "none"]
    check({r["id"] for r in signed_rows} == signed_ids, "Directional family/decision mismatch")
    groups = [("All", eligible), ("Unknown", open_ids), ("Directional", signed_ids)]
    lines = []
    emit = lines.append

    def grid(headers, data):
        emit("| " + " | ".join(headers) + " |")
        emit("| " + " | ".join(["---"] * len(headers)) + " |")
        for row in data:
            emit("| " + " | ".join(map(str, row)) + " |")
        emit("")

    emit("# Search receipts and evidence gaps")
    emit("")
    emit(f"Scientific revision \u0060{sha}\u0060. The {len(eligible)} frozen baseline Unknown claims map one-to-one to the central queue, individual reviewer rows and baseline Oracle receipts. The frozen ingredient, preparation, symptom and direction reconcile. There are {len(source_rows):,} assessed claim/family rows.")
    emit("")
    emit("## Reproducible discovery")
    emit("")
    emit("The decoded executable URL matches each literal saved query. Every provider result ID has retained metadata and a screening row. Occurrences can repeat across queries. PubMed and ClinicalTrials.gov run an ingredient/alias and Parkinson query shared by eligible symptoms. Europe PMC runs a separate ingredient, Parkinson and symptom query for every claim.")
    emit("")
    grid(["Provider", "Initial queries", "Claims covered", "Successful retries", "Nonempty queries",
          "Result occurrences", "Distinct result IDs"], [x[0] for x in outputs])
    empty = sum(all(cov[cid] == 0 for _, cov in outputs) for cid in eligible)
    emit(f"All three live-provider routes returned zero candidates for {empty} claims when the two shared ingredient searches are mapped back to their associated claims. Retrieval counts describe the December 3 snapshot. Searches depend on the recorded aliases, metadata and indexed wording. An empty query cannot establish a null effect. Supplementary reviewer searches and citation chasing provide additional coverage. Their heterogeneous depth is outside the three-provider completeness check.")
    emit("")
    grid(["Native receipt", "Repository revision", "Indexed paths", "Queries", "Claim-scoped queries",
          "Ranked path occurrences", "Empty queries"], native)
    emit("For both archive passes the saved paths match the exact native query keys, result totals and consecutive ranks. The full catalog also includes archive-wide and source-verification queries. The smaller scoped run is a separate discovery checkpoint. These passes share many sources. The repository revision printed for each native receipt identifies the archive actually searched, independently of the later scientific commit used to adjudicate the results.")
    emit("")
    emit("## Observed results in the assessed source families")
    emit("")
    emit("Each cell counts claims once. N denotes a reported null result, M a mixed result and W a reported worsening. The first table permits overlap. The second partitions each group into mutually exclusive combinations of those three flags. A source may measure an indirect endpoint or exposure and carry zero directional weight.")
    emit("")
    counts = []
    for label, ids in groups:
        counts.append([label, len(ids), *[sum(v in effects[c] for c in ids) for v in ("null","mixed","worsens","eases")],
                       sum({"worsens","eases"} <= effects[c] for c in ids), sum(not (effects[c] & measured) for c in ids),
                       sum(not by_claim[c] for c in ids)])
    grid(["Group", "Claims", "N", "M", "W", "Easing observed", "Both easing and worsening", "No measured direction or null/mixed", "No family"], counts)
    masks = ["", "N", "M", "W", "NM", "NW", "MW", "NMW"]
    combinations = {c: "".join(k for k, v in flags.items() if v in effects[c]) for c in eligible}
    grid(["Group", "None of N/M/W", "N only", "M only", "W only", "NM only", "NW only", "MW only", "All three"],
         [[label, *[sum(combinations[c] == mask for c in ids) for mask in masks]] for label, ids in groups])
    preserved = sum(queue[c]["open_gap"] == baseline[c]["baseline_gap"] for c in eligible)
    emit(f"The open-gap text repeats the exact baseline gap for {preserved} claims. It records the missing comparison. A reported worsening can describe an animal assay, secondary inference or remote exposure. It does not quantify adverse events in people. Mixed outcomes within a family and opposing effects across families have different meanings. A cohort may recur across claims.")
    emit("")
    first_scientific = "859988c5aadad4ac0098873316cb9141b0255011"
    if sha != first_scientific:
        earlier = collections.defaultdict(set)
        for r in canonical(first_scientific, "followup/scorecard-sources.tsv"):
            if r["id"] in eligible:
                earlier[r["id"]].add(r["observed_effect"])
        emit("### Changes since the first scientific checkpoint")
        emit("")
        changes = []
        for cid in sorted(eligible):
            added = effects[cid] - earlier[cid]
            removed = earlier[cid] - effects[cid]
            if added or removed:
                affected = ", ".join(r["family"] for r in by_claim[cid] if r["observed_effect"] in added)
                changes.append((cid, ", ".join(sorted(added)) or "None", ", ".join(sorted(removed)) or "None", affected))
        grid(["Claim", "Newly present observed code", "No longer present", "Family carrying the new code"], changes)
        emit("FINS-TEENS compared fish and mixed meat meals in adolescents. Its emotional-symptom composite combined a whole-sample null and an exploratory subgroup contrast (0471, 0478). For 0493, a rheumatoid arthritis study compared mussels against predominantly chicken meals with some ham or beef. Its pain scales differed. For 0604, a healthy-adult pepper meal study measured blood pressure without measuring orthostatic lightheadedness. For 0822, injected sulforaphane failed to improve stride length in rats with spinal cord injury. For 0952, mushrooms produced mixed wall-hugging behavior in a mouse Alzheimer model. For 0991, insomnia scores declined during an uncontrolled ketogenic diet in advanced cancer that included mixed vegetable oil. These observations widen the study record without isolating the frozen food, preparation and Parkinson endpoint.")
        emit("")
        emit(f"The previous report is preserved in commit `11826f3d2441181a26f3e0b24d206b1557e5df30` at the same path, with SHA-256 `366196178c34c49d2dac20abecca9d157fc1e55260b549dca0af95bc00f9007a`. Its scientific input was `{first_scientific}`.")
        emit("")
    emit("## Clinical fit and the directional decisions")
    emit("")
    def fit_counts(group, columns):
        matches = [r for r in source_rows if r["id"] in group and all(r[c] == "direct" for c in columns)]
        return len({r["id"] for r in matches})
    pop, exp, end, att = "population_fit", "exposure_fit", "outcome_fit", "attribution_fit"
    grid(["Direct fit in the same family", "All claims", "Unknown", "Directional"], [
        [label, *[fit_counts(ids, dims) for _, ids in groups]]
        for label, dims in [("Population", (pop,)), ("Population and exposure", (pop, exp)),
                            ("Population and outcome", (pop, end)), ("Population, outcome and attribution", (pop, end, att)),
                            ("Population, exposure and outcome", (pop, exp, end))]])
    emit("The population-fit field also covers reviews and experiential accounts. The following are the actual signed families. An observed effect becomes a directional vote only when the repository assigns it a claim effect.")
    emit("")
    grid(["Claim", "Frozen preparation and ingredient", "Symptom", "Contributing family",
          "Preparation / population / outcome fit", "Verdict"],
         [[r["id"], queue[r["id"]]["preparation"] + " " + queue[r["id"]]["ingredient"], queue[r["id"]]["symptom"],
           r["family"], " / ".join(r[c] for c in (exp, pop, end)), verdicts[r["id"]]["verdict"]]
          for r in sorted(signed_rows, key=lambda r: (r["id"], r["family"]))])
    expected = {"0048","0180","0193","0195","0212","0338","0363","0508","0755","0907"}
    check(signed_ids == expected, "Directional roster changed; review the clinical narratives before publication")
    emit("The ten leans draw on nine qualifying families. Seven claims use six nonhuman experiments, with the two annatto claims sharing one experiment. The three human studies concern Alzheimer disease (0195), burning mouth syndrome (0338) and knee osteoarthritis (0363). For 0195, apathy was among the favorable domains in an uncontrolled apple-juice study, and its domain-specific change did not reach statistical significance. For 0338 and 0363, investigators compared processed preparations given alongside background treatment.")
    emit("")
    emit("Claim 0508 has a firsthand Parkinson constipation account. The contributor described greater bowel regularity with raw beetroot, chili and increased fluids. That observation cannot isolate roasted beetroot. The scored result comes from beetroot juice in a rat model. A Parkinson nitrate review is also present. For 0195 and 0212 a Parkinson cohort measured mortality in relation to apple consumption. A Parkinson diet trial for 0212 included baked apple in the whole menu and did not isolate raw apple or report its effect on rigidity. For 0907 a secondhand clinical remark concerns a multigrain diet and perceived progression. It supplies no comparison of toasted buckwheat and rigidity.")
    emit("")
    if any(r["family"] == "lampe-1993-sugarbeet-fiber-transit" for r in by_claim["0508"]):
        emit("Claim 0508 also has a human comparison of milled sugarbeet fiber and wheat-bran fiber. In 17 healthy men, transit time was similar among diets while stool mass increased on both fibers relative to the usual diet. This is a measured null on transit in a different population and food preparation. It cannot establish a null on clinical constipation with roasted table beet.")
        emit("")
    emit("Both annatto claims (0180, 0193) have a remote animal worsening signal and a separate human null context alongside the signed animal easing result. Those two contexts involve a leaf preparation and a non-Parkinson bone-health cohort, respectively. The mixed context for 0048 involves other allspice material. These sources add uncertainty without establishing opposing results on the frozen clinical comparisons.")
    emit("")
    if any(r["family"] == "postuma-2012-caffeine-pd-fluctuations" for r in by_claim["0617"]):
        emit("Several Unknown decisions include actual Parkinson symptom data. For 0617 a caffeine trial in Parkinson disease reported no significant benefit on motor fluctuations. That trial did not compare brewed black tea. The distinction can also vary by how a family was summarized. One uncontrolled broccoli-seed and mustard study in Parkinson disease was coded mixed for tremor and urgency under 0821 and 0826, which include transient increases, and null or easing under 0882 and 0887, which emphasize the principal regimen. All four carry zero claim effect. The overlap totals describe the retained claim-specific coding. They do not represent harmonized independent studies or clinical event rates.")
        emit("")
    emit("## Reproduction")
    emit("")
    emit("Run the script from any directory with Python 3 and Git. The default writes the report to standard output. The check compares the regenerated report with the saved bytes. The scientific ledgers come from the named commit. Receipt hashes cover the local search snapshot and reviewer pointers.")
    emit("")
    emit("\u0060\u0060\u0060text")
    emit(f"python audit-evidence-gaps.py --revision {sha} --check")
    emit("\u0060\u0060\u0060")
    emit("")
    fingerprint = hashlib.sha256("".join(k + "\t" + v + "\n" for k, v in sorted(RECEIPT_HASHES.items())).encode()).hexdigest()
    emit(f"SHA-256 of the sorted receipt path, tab, SHA-256 and LF records for {len(RECEIPT_HASHES)} input files is \u0060{fingerprint}\u0060. Use \u0060--receipt-hashes\u0060 for the individual hashes.")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True, help="Git commit containing the scientific ledgers")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Compare output with search-and-gap-audit.md")
    mode.add_argument("--receipt-hashes", action="store_true", help="Emit each input receipt SHA-256")
    args = parser.parse_args()
    report = render(args.revision)
    if args.check:
        check(pathlib.Path(__file__).with_name("search-and-gap-audit.md").read_bytes() == report.encode(), "Saved report differs")
        print("Verified saved audit")
    elif args.receipt_hashes:
        for name, digest in sorted(RECEIPT_HASHES.items()):
            print(name, digest, sep="\t")
    else:
        print(report, end="")
