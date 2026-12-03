"""Verify the Round 3 group-register fingerprints, source rights, and tabular links at a Git commit."""

import argparse
import hashlib
import json
import re
import runpy
from collections import Counter, defaultdict
from pathlib import Path

PACKET = Path(__file__).resolve().parents[1]
UTIL = runpy.run_path(str(PACKET / "verify-sources.py"))
BASE = UTIL["BASE"]
PREFIX = PACKET.relative_to(UTIL["ROOT"]).as_posix() + "/"
REGISTERS = {
    # Filename plus the path, publication date, and external source locator columns.
    "a": ("source-register.tsv", "proposed_path", "date_basis", "source_url"),
    "b": ("source-register.tsv", "local_reference", "date", "primary_url"),
    "c": ("source-register.tsv", "source_path", "first_published", "source"),
    "d": ("source-note-register.tsv", "intended_path", "publication_date", "urls"),
    "e": ("source-records.tsv", "local_reference", "first_publication", "primary_url"),
}
PATH_COLUMNS = {
    "local_reference", "local_references", "intended_path", "path", "proposed_path",
    "source_path", "source_registers", "draft_path", "staged_note",
}
RIGHTS = re.compile(
    r"rights|copyright|licen[cs]|public.domain|attribut|redistribut|privacy|"
    r"not reproduc|no (?:text|excerpt|figure|quotation|published|full text).*reproduc|"
    r"factual (?:synopsis|summary|paraphrase)|original (?:summary|synopsis|factual|evidence summary|paraphrase)",
    re.I,
)
STABLE_PATH = "research/2010-2014/Source-Text/2010-PMID20645831-Intahphuak-VCO-Rodent-Analgesic-Antiinflammatory.txt"


def article_identifiers(row):
    text = " | ".join(row.get(name, "") for name in ("primary_identifier", "identifiers", "pmcid", "doi"))
    if row.get("pmid"):
        text += " | PMID:" + row["pmid"]
    result = set()
    for prefix, pattern in (
        ("PMID:", r"\bPMID[:\s_]*(\d+)\b"),
        ("PMCID:", r"\b(PMC\d+)\b"),
        ("DOI:", r"\b(10\.\d{4,9}/[-a-z0-9./_():]+)"),
    ):
        for value in re.findall(pattern, text, re.I):
            result.add(prefix + value.rstrip(".,;)").lower())
    return result


def check(revision):
    git, blobs, rows = (UTIL[key] for key in ("git", "blobs", "read"))
    revision = git("rev-parse", "--verify", revision + "^{commit}").decode().strip()
    members = set(git("ls-tree", "-r", "--name-only", revision).decode().splitlines())
    changed = set(git("diff", "--name-only", "--diff-filter=AM", BASE, revision).decode().splitlines())
    paths = sorted(p for p in changed if p.startswith(PREFIX) and p.endswith(".tsv"))
    data = blobs(revision, paths)
    summary = {r["local_reference"]: r for r in rows(data[PREFIX + "source-records.tsv"][1])}
    registered = defaultdict(list)
    for group, (name, path_col, date_col, url_col) in REGISTERS.items():
        path = PREFIX + "cohorts/" + group + "/" + name
        for row in rows(data[path][1]):
            registered[row[path_col]].append((group, row, date_col, url_col))
    article_paths = defaultdict(set)
    for path, records in registered.items():
        for _, row, _, _ in records:
            for article in article_identifiers(row):
                article_paths[article].add(path)
    evidence = blobs(revision, sorted(set(registered) & members))
    errors = []
    counts = Counter()
    for path, registrations in sorted(registered.items()):
        if path not in evidence:
            errors.append(["missing-source", path])
            continue
        content = evidence[path][1]
        exact = hashlib.sha256(content).hexdigest()
        crlf = hashlib.sha256(content.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")).hexdigest()
        for group, row, date_col, url_col in registrations:
            if row["sha256"] == exact:
                counts["register_hash_exact_git_bytes"] += 1
            elif row["sha256"] == crlf:
                counts["register_hash_crlf_serialization"] += 1
            else:
                errors.append(["register-hash", group, path])
            if not re.search(r"\b(?:19|20)\d{2}\b", row[date_col]):
                errors.append(["publication-date", group, path])
            if not re.search(r"https?://", row[url_col]):
                errors.append(["source-url", group, path])
        if path not in summary:
            continue
        if RIGHTS.search(content.decode("utf-8-sig")) or any(row.get("rights") for _, row, _, _ in registrations):
            counts["changed_sources_with_rights_provenance"] += 1
        else:
            errors.append(["rights-provenance", path])
        if path not in changed:
            errors.append(["indexed-but-unchanged", path])
        if summary[path]["group"] != "|".join(sorted({group for group, _, _, _ in registrations})):
            errors.append(["index-group", path])
    for path in sorted(set(summary) - set(registered)):
        errors.append(["missing-group-register", path])
    missing = set()
    for table, (_, raw) in sorted(data.items()):
        for row in rows(raw):
            for field in PATH_COLUMNS.intersection(row):
                for value in row[field].split("|"):
                    path = value.strip().partition("#")[0]
                    if path.startswith("cohorts/"):
                        path = PREFIX + path
                    if path.startswith(("research/", "experiments/")):
                        counts["tabular_path_occurrences"] += 1
                        if path not in members:
                            missing.add((table, path))
    errors.extend(["tabular-path", table, path] for table, path in sorted(missing))
    stable = summary.get(STABLE_PATH, {})
    if [stable.get(k) for k in ("first_publication", "first_publication_period", "filed_period")] != [
        "2009-12-29", "2005-2009", "2010-2014"
    ]:
        errors.append(["first-online-period", STABLE_PATH])
    counts.update({
        "changed_packet_tables": len(data),
        "distinct_registered_source_paths": len(registered),
        "group_register_rows": sum(map(len, registered.values())),
        "changed_source_paths": len(summary),
        "distinct_pmid_pmcid_doi_identifiers": len(article_paths),
    })
    return {
        "baseline": BASE, "revision": revision, "counts": dict(sorted(counts.items())),
        "source_operations": dict(sorted(Counter(r["operation"] for r in summary.values()).items())),
        "article_identifiers_with_multiple_source_paths": {article: sorted(paths) for article, paths in sorted(article_paths.items()) if len(paths) > 1},
        "errors": errors,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision", nargs="?", default="HEAD")
    result = check(parser.parse_args().revision)
    print(json.dumps(result, indent=2))
    raise SystemExit(bool(result["errors"]))
