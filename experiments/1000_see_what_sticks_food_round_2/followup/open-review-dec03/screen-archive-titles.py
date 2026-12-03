"""Triage the pinned archive scan using bibliographic metadata and body proximity."""
import csv
import gzip
import hashlib
import io
import io
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

BASE = "cfd091baea45e595f08a715b40ddd5591bdb0aac"
PACKET = Path(__file__).resolve().parent
ROUND = PACKET.parent.parent
REVIEW = ROUND.parent.parent


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream, delimiter="\t")


def pattern(words):
    alts = []
    for word in words:
        tokens = re.findall("[a-z0-9]+", word.lower())
        if tokens:
            alts.append(r"[^a-z0-9]+".join(re.escape(t) for t in tokens))
    return re.compile(r"(?<![a-z0-9])(?:" + "|".join(alts) + r")(?![a-z0-9])", re.I)


def run(repo):
    inventory = next(rows(PACKET / "git-archive-inventory.tsv"))
    if inventory["git_revision"] != BASE or int(inventory["claims"]) != 886:
        raise ValueError("Unexpected archive inventory")
    foods = {r["ingredient"]: pattern([r["ingredient"], *r["discovery_terms"].split("|")])
             for r in rows(PACKET / "exposure-terms.tsv")}
    symptoms = {r["symptom"]: pattern([r["symptom"], *r["aliases"].split("|")])
                for r in rows(ROUND / "symptoms.tsv")}
    baseline = {r["id"]: r for r in rows(PACKET / "oracle-baseline.tsv")}
    cited = defaultdict(set)
    round_path = ROUND.relative_to(REVIEW).as_posix()
    for name, col in (("verdicts.tsv", "local_references"),
                      ("followup/assessments.tsv", "local_reference"),
                      ("followup/scorecard-sources.tsv", "local_reference")):
        raw = subprocess.check_output(["git","-C",str(repo),"show",f"{BASE}:{round_path}/{name}"])
        for record in csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), delimiter="\t"):
            cited[record["id"]].update(x.partition("#")[0].strip() for x in record[col].split("|"))
    path_claims = defaultdict(set)
    scratch = REVIEW / "build" / "round2-open-review"
    if (scratch / "reconciled" / "git-archive-candidate-paths.tsv").is_file():
        scratch = scratch / "reconciled"
    for row in rows(scratch / "git-archive-candidate-paths.tsv"):
        if row["kind"] == "source_text" and row["path"].lower().endswith(".txt"):
            path_claims[row["blob"], row["path"]].add(row["id"])
    pd = pattern(["Parkinson disease", "Parkinson's disease", "Parkinsons disease",
                  "Parkinsonism", "Parkinsonian", "shaking palsy", "Parkinson patients"])
    proc = subprocess.Popen(["git", "-C", str(repo), "cat-file", "--batch"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    dest = PACKET / "git-archive-title-leads.tsv"
    count = 0
    with dest.open("w", encoding="utf-8", newline="") as out:
        writer = csv.writer(out, delimiter="\t", lineterminator="\n")
        writer.writerow(["id", "ingredient", "symptom", "title_mentions_exposure",
                         "title_mentions_parkinsonism", "filename_mentions_exposure",
                         "nearby_exposure_endpoint", "cited_baseline_locator",
                         "pmid", "doi", "title", "path", "git_blob"])
        for (blob, path), ids in sorted(path_claims.items(), key=lambda x: x[0][1]):
            proc.stdin.write((blob + "\n").encode("ascii"))
            proc.stdin.flush()
            header = proc.stdout.readline().decode("ascii").strip().split()
            if len(header) != 3 or header[:2] != [blob, "blob"]:
                raise ValueError(f"Git did not return {blob}")
            n = int(header[2])
            data = proc.stdout.read(n)
            if len(data) != n or proc.stdout.read(1) != b"\n":
                raise ValueError(f"Incomplete Git read for {blob}")
            text = data.decode("utf-8-sig", errors="replace")
            head = text[:8192]
            labels = {}
            for key, value in re.findall(r"(?im)^(Title|PMID|DOI)\s*:\s*([^\r\n]+)", head):
                labels.setdefault(key.lower(), " ".join(value.split()))
            title = labels.get("title", "")
            in_pd = bool(pd.search(title))
            for ident in sorted(ids):
                current = baseline[ident]
                food = foods[current["ingredient"]]
                in_title = bool(food.search(title))
                in_path = bool(food.search(Path(path).stem))
                if not (in_title or in_path or in_pd):
                    continue
                sym = symptoms[current["symptom"]]
                near = any(sym.search(text[max(0,m.start()-160):m.end()+160])
                           for m in food.finditer(text))
                if not (in_title or in_path or near):
                    continue
                already = path in cited[ident]
                writer.writerow([ident,current["ingredient"],current["symptom"],int(in_title),
                                 int(in_pd),int(in_path),int(near),int(already),
                                 labels.get("pmid",""),labels.get("doi",""),title,path,blob])
                count += 1
    proc.stdin.close()
    if proc.wait():
        raise RuntimeError("Git reader failed")
    print(f"{len(path_claims)} candidate source texts checked. {count} metadata/proximity leads.")

def pack_signals():
    """Attach the metadata triage to each path while preserving nonclinical rows."""
    source = REVIEW / "build" / "round2-open-review" / "reconciled" / "git-archive-candidate-paths.tsv"
    signals = {(r["id"],r["path"]):r for r in rows(PACKET/"git-archive-title-leads.tsv")}
    fields = ["title_mentions_exposure","title_mentions_parkinsonism","filename_mentions_exposure",
              "nearby_exposure_endpoint","cited_baseline_locator"]
    temp = source.parent / "git-archive-candidates-with-screen.tsv.gz"
    n = 0
    used = 0
    with temp.open("wb") as raw, gzip.GzipFile(filename="",mode="wb",fileobj=raw,mtime=0) as compressed:
        with io.TextIOWrapper(compressed,encoding="utf-8",newline="") as out:
            writer=csv.writer(out,delimiter="\t",lineterminator="\n")
            writer.writerow(["id","blob","kind","path","metadata_triage",*fields])
            for record in rows(source):
                ident,path=record["id"],record["path"]
                match=signals.get((ident,path))
                if match:
                    if match["git_blob"]!=record["blob"]:
                        raise ValueError("Title result is from a different Git object")
                    status="metadata/proximity lead"
                    used+=1
                elif record["kind"]=="source_text" and path.lower().endswith(".txt"):
                    status="screened; no metadata/proximity lead"
                else:
                    status="outside source-text title screen"
                writer.writerow([ident,record["blob"],record["kind"],path,status,
                                 *[match[k] if match else "" for k in fields]])
                n+=1
    if used!=len(signals) or n!=14048:
        raise ValueError("Screen results or pinned candidates incomplete")
    data=gzip.decompress(temp.read_bytes())
    if data.count(b"\n")!=n+1:
        raise ValueError("Durable candidate row count differs")
    dest=PACKET/"git-archive-candidates.tsv.gz"
    temp.replace(dest)
    print(f"Verified {n} claim-path rows, {used} flagged, {dest.stat().st_size} compressed bytes. "
          f"Decompressed SHA-256 {hashlib.sha256(data).hexdigest()}")

if __name__ == "__main__":
    if len(sys.argv)>1 and sys.argv[1]=="--pack-existing":
        pack_signals()
    else:
        run(Path(sys.argv[1]).resolve())
        pack_signals()
