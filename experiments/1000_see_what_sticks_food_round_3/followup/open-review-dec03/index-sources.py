"""Index newly added and amended chronological sources and verify their recorded file identities."""
import argparse
import csv
import hashlib
import io
import re
import subprocess
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote

PACKET = Path(__file__).resolve().parent
ROUND = PACKET.parents[1]
ROOT = ROUND.parents[1]
BASE = "b5f30272582763c91365d45b4f356f9f53dd67b2"
DATED = re.compile(r"^research/(\d{4}-\d{4})/(Source-Text|Cultural-and-Experiential|Observations)/.+\.(?:txt|md)$", re.I)


def git(*args):
    return subprocess.check_output(["git", "-c", "core.quotepath=false", *args], cwd=ROOT).decode("utf-8").splitlines()


def read(path):
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def first(row, *fields):
    return next((row[f] for f in fields if row.get(f)), "")


def tab(rows):
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, list(rows[0]), delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, quotechar=None)
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode("utf-8")


def write(path, data, check):
    if path.exists() and path.read_bytes() == data:
        return
    if check:
        raise ValueError(f"Unreconciled index {path.relative_to(ROOT)}")
    tmp = path.with_name(path.name + ".review-tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def add_period_link(path, period, check):
    rel = "../" * (len(path.parent.relative_to(ROOT).parts))
    ref = f"{rel}{PACKET.relative_to(ROOT).as_posix()}/source-records.md#{period}"
    sentence = f"The [December 3 Round 3 follow-up]({ref}) links the dated source records for {period} and the claims for which reviewers assessed them."
    data = path.read_bytes()
    if sentence.encode() in data:
        return
    eol = b"\r\n" if b"\r\n" in data else b"\n"
    first, sep, rest = data.partition(eol)
    if not sep or not first.lstrip(b"\xef\xbb\xbf").startswith(b"#"):
        raise ValueError(f"Unexpected index format {path.relative_to(ROOT)}")
    write(path,first + sep + eol + sentence.encode() + eol + rest,check)


def run(check):
    tracked = set(git("diff","--name-only","--diff-filter=AM",BASE,"--","research"))
    untracked = set(git("ls-files","--others","--exclude-standard","--","research"))
    changed = sorted(k for k in tracked | untracked if DATED.fullmatch(k) and Path(k).name.casefold()!="readme.md")
    if not changed:
        raise ValueError("No changed chronological records found")
    existing = set(git("ls-tree","-r","--name-only",BASE,"--","research"))
    registries = {}
    checksums = defaultdict(list)
    publication_dates = defaultdict(list)
    for group in sorted((PACKET/"cohorts").iterdir()):
        if not group.is_dir():
            continue
        choices = [group/n for n in ("source-register.tsv","source-note-register.tsv","source-records.tsv") if (group/n).is_file()]
        if len(choices)!=1:
            raise ValueError(f"Expected one source register in {group.name}")
        registries[group.name] = choices[0].relative_to(PACKET).as_posix()
        for row in read(choices[0]):
            path = first(row,"source_path","local_reference","intended_path","proposed_path","canonical_path","path")
            sha = first(row,"sha256","canonical_sha256","source_sha256")
            if not path or not re.fullmatch("[0-9a-fA-F]{64}",sha):
                raise ValueError("Missing source path or SHA in " + registries[group.name])
            checksums[path].append((group.name,sha.casefold()))
            published = first(row,"first_publication","first_published","date_basis","publication_date","date")
            if published:
                publication_dates[path].append(published)
    care = defaultdict(set)
    for group in registries:
        for fname in ("proposed-assessments.tsv","proposed-scorecard-sources.tsv"):
            for row in read(PACKET/"cohorts"/group/fname):
                care[row["local_reference"]].add(row["id"])
    summary, contents, period_targets = [], defaultdict(list), defaultdict(set)
    # Registers may fingerprint the reviewed checkout or Git's canonical text.
    # Query Git's clean-filter identity before accepting an end-of-line conversion.
    algorithm = git("rev-parse", "--show-object-format")[0]
    object_ids = subprocess.check_output(
        ["git", "-c", "core.safecrlf=false", "hash-object", "--stdin-paths"],
        input=("\n".join(changed) + "\n").encode("utf-8"), cwd=ROOT,
    ).decode("ascii").splitlines()
    if len(object_ids) != len(changed):
        raise ValueError("Git returned an incomplete source inventory")
    for path, object_id in zip(changed, object_ids):
        full = ROOT/path
        physical = full.read_bytes()
        for data in (physical, physical.replace(b"\r\n", b"\n")):
            header = f"blob {len(data)}\0".encode("ascii")
            if hashlib.new(algorithm, header + data).hexdigest() == object_id:
                break
        else:
            raise ValueError("Unrecognized Git content conversion at " + path)
        sha = hashlib.sha256(data).hexdigest()
        verified_hashes = {sha, hashlib.sha256(physical).hexdigest()}
        if not checksums[path] or any(s not in verified_hashes for _, s in checksums[path]):
            raise ValueError("Unregistered source bytes or stale register at "+path)
        group_names = sorted({g for g,_ in checksums[path]})
        filed_period, section = DATED.fullmatch(path).groups()
        dates = sorted(set(publication_dates[path]))
        years = {int(s[:4]) for s in dates if re.match(r"^\d{4}(?:\D|$)",s)}
        if len(years) > 1:
            raise ValueError("Reviewers recorded different first-publication years at "+path)
        year = next(iter(years),int(filed_period[:4]))
        since = year - year % 5
        period = f"{since:04d}-{since+4:04d}"
        period_targets[(ROOT/"research"/period/"README.md")].add(period)
        period_targets[(ROOT/"research"/filed_period/"README.md")].add(period)
        subindex = ROOT/"research"/filed_period/section/"README.md"
        if section in ("Observations","Cultural-and-Experiential") and subindex.is_file():
            period_targets[subindex].add(period)
        lines = data.decode("utf-8-sig").splitlines()
        title = next((x.split(":",1)[1].strip() for x in lines[:16] if x.lower().startswith("title:") and x.split(":",1)[1].strip()),"")
        if not title:
            title = next((x.strip("# ").strip() for x in lines if x.strip()),full.stem)
        title = title.replace("[","(").replace("]",")")
        marker = "amended" if path in existing else "added"
        ids = sorted(care[path])
        summary.append(dict(local_reference=path, operation=marker, group="|".join(group_names), title=title,
                            first_publication=" | ".join(dates), first_publication_period=period, filed_period=filed_period,
                            claim_ids="|".join(ids), source_registers="|".join(registries[g] for g in group_names),
                            file_sha256=sha, bytes=len(data)))
        label = ", ".join(ids) if ids else "supporting provenance or screened source"
        if filed_period != period:
            label += f". First-publication dates place the record in {period}; its established file link is in {filed_period}"
        contents[period].append(f"- [{title}](../../../../{quote(path,safe='/._-')}) ({marker}). {label}.")
    prefix = ["# December 3 Round 3 source records", "",
              "Each entry links to the original factual note, its dated publication or public record, and the claim IDs in the new assessment or scorecard proposals. Two entries can describe different outcomes from one cohort. The cohort registers retain the access and attribution details.", "",
              "[File hashes and claim map](source-records.tsv)", ""]
    for period, items in sorted(contents.items()):
        prefix.extend([f"## {period}", "", *items, ""])
    for target, periods in sorted(period_targets.items()):
        for period in sorted(periods):
            add_period_link(target,period,check)
    write(PACKET/"source-records.md",("\n".join(prefix).rstrip()+"\n").encode(),check)
    write(PACKET/"source-records.tsv",tab(summary),check)
    print(f"{len(summary)} registered dated source notes in {len(contents)} periods; "
          f"{sum(x['operation']=='added' for x in summary)} new and {sum(x['operation']=='amended' for x in summary)} amended")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    run(parser.parse_args().check)
