"""Maintainer-owned Windows CI validation; no network, subject scripts, or coverage edits."""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import shutil
import time
import re
import traceback

EXPECTED_MANIFEST_SHA256 = "8c0bc7654761c7dafe16cc8b47fb9c8026480d5fc3f11c50b75b2a2f6d39bed7"
STUDIES = [
    {"study": "Canning", "cohort": "Canning-ACTRN12608000303347",
     "path": "research/2010-2014/Source-Text/2014-PMID25552576-Canning-Exercise-and-Falls.txt",
     "primary": ["PMID:25552576", "PMC4335992", "DOI:10.1212/WNL.0000000000001155"],
     "registry": "ACTRN12608000303347"},
    {"study": "PDSAFE", "cohort": "PDSAFE-ISRCTN48152791",
     "path": "research/2015-2019/Source-Text/2019-PMID30944149-PDSAFE-Physiotherapy-and-Repeat-Falls.txt",
     "primary": ["PMID:30944149", "PMC6585265", "DOI:10.1136/jnnp-2018-319448"],
     "registry": "ISRCTN48152791",
     "companions": ["PMID:31339100", "PMC6680369", "DOI:10.3310/hta23360",
                    "PMID:32781987", "PMC7418432"]},
    {"study": "Zareie", "cohort": "Zareie-probiotic-constipation",
     "path": "research/2025-2029/Source-Text/2025-PMID42634734-Zareie-Probiotic-Parkinson-Constipation-Trial.txt",
     "primary": ["PMID:42634734", "PMC13500074", "DOI:10.18502/cjn.v24i3.21596"]},
]

STATE = {"stage": "bootstrap", "private_root": None}

class CIError(RuntimeError):
    def __init__(self, code, private_message, harness_line=0):
        super().__init__(private_message)
        self.public_code = code
        self.harness_line = harness_line

def stage(name):
    # Callers supply fixed labels, never paths, source text or exception messages.
    STATE["stage"] = name

def private_diagnostic(kind, detail):
    """Bounded diagnostics; never stdout/stderr or public artifacts; no env dump."""
    try:
        root = STATE["private_root"]
        if root is None:
            return
        root.mkdir(parents=True, exist_ok=True)
        path = root / "private-diagnostics.log"
        remaining = 65536 - (path.stat().st_size if path.exists() else 0)
        if remaining <= 0:
            return
        message = f"[{STATE['stage']}][{kind}]\n{detail}\n"
        with path.open("ab") as stream:
            stream.write(message.encode("utf-8", "replace")[:min(remaining, 8192)])
    except OSError:
        pass

def public_sha(value):
    return value if re.fullmatch(r"[0-9a-f]{40}", value or "") else "<invalid-sha>"

def require(condition, message, public_code="assertion_failed"):
    if not condition:
        raise CIError(public_code, message, sys._getframe(1).f_lineno)

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

# Keep every child boundary narrow even if this trusted script is invoked directly.
CHILD_ENVIRONMENT_KEYS = frozenset((
    "PATH",
    "PATHEXT",
    "SYSTEMROOT",
    "WINDIR",
    "COMSPEC",
    "SYSTEMDRIVE",
    "PROGRAMFILES",
    "PROGRAMFILES(X86)",
    "PROGRAMW6432",
    "NUMBER_OF_PROCESSORS",
    "PROCESSOR_ARCHITECTURE",
    "TEMP",
    "TMP",
    "TMPDIR",
    "SQLITE_TMPDIR",
    "PSMODULEANALYSISCACHEPATH",
    "PYTHONDONTWRITEBYTECODE",
    "PYTHONPYCACHEPREFIX",
    "HOME",
    "USERPROFILE",
    "LOCALAPPDATA",
    "APPDATA",
    "LANG",
    "LC_ALL",
    "LC_CTYPE",
    "TZ",
    "GIT_NO_REPLACE_OBJECTS",
    "GIT_NO_LAZY_FETCH",
    "GIT_OPTIONAL_LOCKS",
))

def child_environment():
    clean = {key: value for key, value in os.environ.items()
             if key.upper() in CHILD_ENVIRONMENT_KEYS}
    clean["GIT_NO_REPLACE_OBJECTS"] = "1"
    clean["GIT_NO_LAZY_FETCH"] = "1"
    clean["GIT_OPTIONAL_LOCKS"] = "0"
    return clean

def run(argv, cwd, timeout=600, input_bytes=None):
    p = subprocess.run([str(a) for a in argv], cwd=cwd, env=child_environment(),
                       input=input_bytes, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       timeout=timeout, check=False)
    if p.returncode != 0:
        private_diagnostic("subprocess_stderr", p.stderr.decode("utf-8", "replace")[-8192:])
    require(p.returncode == 0, f"Command failed with exit code {p.returncode}", "command_failed")
    return p.stdout

def git(root, *args):
    return run(["git", "-c", f"safe.directory={root}", "-C", root, *args], root)

def tree(root, commit):
    rows = {}
    for item in git(root, "ls-tree", "-r", "-z", "--full-tree", commit).split(b"\0"):
        if not item:
            continue
        metadata, raw_path = item.split(b"\t", 1)
        mode, kind, oid = metadata.decode("ascii").split()
        rows[raw_path.decode("utf-8", "strict")] = (mode, kind, oid)
    return rows

def regular_unlinked(path):
    s = path.lstat()
    require(stat.S_ISREG(s.st_mode) and not path.is_symlink()
            and not (getattr(s, "st_file_attributes", 0) & 0x400),
            f"Expected regular non-reparse file: {path}")
    return s

def hash_disk_file(path, expected_oid):
    s = regular_unlinked(path)
    blob = hashlib.sha1(f"blob {s.st_size}\0".encode("ascii"))
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            blob.update(block)
            digest.update(block)
    require(blob.hexdigest() == expected_oid, f"Working bytes differ from pinned Git blob: {path}")
    after = path.stat()
    require((after.st_size, after.st_mtime_ns) == (s.st_size, s.st_mtime_ns),
            f"Source changed while hashing: {path}")
    return {"bytes": s.st_size, "sha256": digest.hexdigest(),
            "mtime_ns": s.st_mtime_ns}

def filesystem_research(root):
    result = set()
    research = root / "research"
    require(research.is_dir(), "Full research checkout is required")
    for current, dirs, files in os.walk(research, followlinks=False):
        p = Path(current)
        attributes = p.lstat()
        require(not p.is_symlink() and not (getattr(attributes, "st_file_attributes", 0) & 0x400),
                f"Linked research directory: {p}")
        for name in files:
            child = p / name
            regular_unlinked(child)
            result.add(child.relative_to(root).as_posix())
    return result

def corpus_proof(root, rows, destination):
    research = {p: row for p, row in rows.items() if p.startswith("research/")}
    require(research, "Pinned research tree is empty")
    require(filesystem_research(root) == set(research),
            "Research disk inventory differs from complete pinned Git research inventory")
    files = []
    for path, (mode, kind, oid) in sorted(research.items()):
        require(mode in ("100644", "100755") and kind == "blob",
                f"Unsupported research entry: {path}")
        row = {"path": path, "git_blob": oid, **hash_disk_file(root / path, oid)}
        row["catalog_eligible"] = Path(path).suffix.lower() in (".md", ".txt", ".tsv")
        files.append(row)
    with destination.open("w", encoding="utf-8", newline="\n") as stream:
        for row in files:
            stream.write(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n")
    return {
        "corpus_complete": True, "canonical_git_bytes": True,
        "tracked_files": len(files), "verified_files": len(files),
        "verified_bytes": sum(f["bytes"] for f in files),
        "expected_index_documents": sum(f["catalog_eligible"] for f in files),
        "expected_index_bytes": sum(f["bytes"] for f in files if f["catalog_eligible"]),
        "full_manifest_sha256": sha256(destination.read_bytes()),
        "full_manifest_uploaded": False,
    }, files

def assert_status(status, proof):
    require(status.get("ready") is True, "Catalog not ready")
    require(status.get("revision", 0) > 0, "Catalog has no committed refresh")
    require(status.get("inventoried") == proof["expected_index_documents"], "Inventory count mismatch")
    require(status.get("indexed") == proof["expected_index_documents"], "Indexed count mismatch")
    require(status.get("read_errors") == 0, "Catalog contains read errors")
    require(status.get("skipped_reparse_points") == 0, "Catalog skipped linked paths")
    require(status.get("indexed_source_bytes") == proof["expected_index_bytes"], "Indexed byte count mismatch")
    require(not status.get("last_refresh_error"), "Catalog reports refresh error")
    require(bool(status.get("refreshed_at_utc")), "Catalog refresh timestamp missing")

def compile_program(args, subject, fixture, output, stem):
    units = output / (stem + "-units")
    units.mkdir()
    binary = output / (stem + ".exe")
    command = [args.compiler, "-Mdelphi", "-Sa", "-Cr", "-Co", "-Ci", "-gl",
               "-Fu" + str(subject / "experiments/tools/parkinsons-oracle"),
               "-Fu" + str(subject / "experiments/1000_see_what_sticks_food/tools"),
               "-Fu" + str(subject / "experiments/tools/vendor/wfc/src"),
               "-FU" + str(units), "-o" + str(binary), str(fixture)]
    p = subprocess.run(command, cwd=output, env=child_environment(), stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, timeout=600, check=False)
    (output / (stem + "-compile.log")).write_bytes(p.stdout[-65536:])
    require(p.returncode == 0, f"Fixed FPC compilation failed for {stem}; inspect private compile log")
    require(binary.is_file(), f"Compiled binary missing: {stem}")
    return binary

def normalize_id(value):
    # Trusted NormalizeArchiveIdentifier returns PMCID:PMC... for bare PMC input.
    value = value.strip()
    if value.upper().startswith("PMC") and not value.upper().startswith("PMCID:"):
        value = "PMCID:" + value
    return value.lower() if value.upper().startswith("DOI:") else value.upper()

def main(args):
    stage("source_preflight")
    start = time.monotonic()
    subject = Path(args.candidate_root).resolve(strict=True)
    baseline = Path(args.baseline_root).resolve(strict=True)
    fixtures = Path(args.fixture_root).resolve(strict=True)
    output = Path(args.output_root).resolve(strict=True)
    public = output / "public"
    scratch = output / "scratch"
    public.mkdir(exist_ok=True)
    require(not scratch.exists(), "Fresh OutputRoot required; scratch already exists")
    scratch.mkdir()
    for repo in (subject, baseline):
        require(output != repo and repo not in output.parents, "OutputRoot must be outside sources")
    for name in ("TEMP", "TMP", "TMPDIR", "SQLITE_TMPDIR"):
        require(Path(os.environ[name]).resolve() == output / "temp", f"Unexpected {name} routing")
    require(os.environ.get("GIT_OPTIONAL_LOCKS") == "0", "Read-only Git lock routing missing")
    require(len(args.validation_workflow_sha) == 40, "Explicit validation workflow SHA required")
    require(git(subject, "rev-parse", "HEAD").decode().strip() == args.expected_candidate_sha,
            "Subject HEAD differs from approved candidate SHA")
    require(git(baseline, "rev-parse", "HEAD").decode().strip() == args.expected_baseline_sha,
            "Baseline HEAD differs from approved baseline SHA")
    stage("source_only_scope")
    proposal_bytes = Path(args.source_manifest).read_bytes()
    require(sha256(proposal_bytes) == EXPECTED_MANIFEST_SHA256, "Unreviewed source manifest bytes")
    proposal = json.loads(proposal_bytes)
    source_files = {f["path"]: f for f in proposal["files"]}
    require(len(source_files) == 11, "Expected exactly eleven independently reviewed source-only files")
    candidate_tree = tree(subject, args.expected_candidate_sha)
    baseline_tree = tree(baseline, args.expected_baseline_sha)
    changed = {p for p in candidate_tree.keys() | baseline_tree.keys()
               if candidate_tree.get(p) != baseline_tree.get(p)}
    require(changed == set(source_files),
            "Candidate change set differs from the exact eleven source-only paths")
    for path, expected in source_files.items():
        data = (subject / path).read_bytes()
        require(sha256(data) == expected["sha256"] and len(data) == expected["bytes"],
                f"Candidate source differs from independently reviewed proposal: {path}")
        data.decode("utf-8", "strict")
        require(b"\r" not in data and not data.startswith(b"\xef\xbb\xbf"),
                f"Noncanonical source encoding: {path}")
        prior = baseline_tree.get(path)
        require((prior[2] if prior else None) == expected["baseline_blob_sha"],
                f"Fresh baseline overlaps original reviewed source path: {path}")
    # Equal Git trees outside these eleven paths freeze all claims, coverage rows,
    # workflows, dependencies, source kind/period/license defaults, and submodule pins.
    stage("compile_input_integrity")
    vendor = "experiments/tools/vendor/wfc"
    require(candidate_tree[vendor][0:2] == ("160000", "commit"), "Pinned WFC submodule missing")
    require(git(subject / vendor, "rev-parse", "HEAD").decode().strip() == candidate_tree[vendor][2],
            "WFC checkout differs from pinned submodule")
    checked_units = 0
    for path, (mode, kind, oid) in candidate_tree.items():
        if kind == "blob" and (path.startswith("experiments/tools/parkinsons-oracle/")
                or path.startswith("experiments/1000_see_what_sticks_food/tools/")):
            if Path(path).suffix.lower() in (".pas", ".inc", ".lpr"):
                hash_disk_file(subject / path, oid)
                checked_units += 1
    for path, (mode, kind, oid) in tree(subject / vendor, candidate_tree[vendor][2]).items():
        if kind == "blob" and Path(path).suffix.lower() in (".pas", ".inc", ".lpr"):
            hash_disk_file(subject / vendor / path, oid)
    for prefix in ("experiments/tools/parkinsons-oracle",
                   "experiments/1000_see_what_sticks_food/tools", vendor + "/src"):
        for current, dirs, files in os.walk(subject / prefix):
            for name in files:
                require(Path(name).suffix.lower() not in (".ppu", ".o", ".a", ".dll", ".exe", ".cfg"),
                        f"Precompiled or configuration input in source unit search path: {name}")
    stage("full_corpus_integrity")
    proof, proof_files = corpus_proof(subject, candidate_tree, scratch / "complete-research-manifest.jsonl")
    receipt = {
        "schema_version": 1, "status": "in_progress", "observed_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "candidate_code_sha": args.expected_candidate_sha, "baseline_sha": args.expected_baseline_sha,
        "validation_workflow_sha": args.validation_workflow_sha,
        "original_proposal_baseline_sha": proposal["baseline_commit"],
        "reviewed_external_source_heads": proposal["candidate_heads_reviewed"],
        "source_manifest_sha256": sha256(proposal_bytes),
        "source_only_changed_paths": sorted(changed), "frozen_and_coverage_invariants_unchanged": True,
        "historical_lookup_rows_included": False, "historical_results_inferred": False,
        "baseline_catalog_refreshed": False, "corpus": proof,
        "compiled_source_units_verified": checked_units, "pinned_wfc_sha": candidate_tree[vendor][2],
        "claim": "Fresh candidate CI retrieval only; not historical receipts or production live MCP",
    }
    write_json(public / "medical-run.json", receipt)
    stage("compiler_metadata")
    compiler = Path(args.compiler).resolve(strict=True)
    receipt["compiler_sha256"] = sha256(compiler.read_bytes())
    receipt["compiler_version"] = run([compiler, "-iV"], scratch).decode("utf-8", "replace").strip()
    stage("positive_headers_compile")
    header = compile_program(args, subject, fixtures / "verify_proposed_headers.lpr", scratch, "header-probe")
    stage("positive_headers")
    positive = json.loads(run([header, subject], scratch))
    require(positive.get("passed") is True and positive.get("checks") == 3
            and positive.get("corpus_complete") is False, "Positive header fixture failed")
    write_json(public / "positive-header-fixture.json", positive)
    stage("catalog_compile")
    driver = compile_program(args, subject, fixtures / "present_catalog_review.lpr", scratch, "catalog-probe")
    database = scratch / "fresh-subject-catalog.sqlite3"
    require(not database.exists(), "Fresh database filename already exists")
    counter = 0
    def probe(command, value=None):
        nonlocal counter
        argv = [driver, subject, database, command]
        if value is not None:
            counter += 1
            input_path = scratch / f"input-{counter}.json"
            write_json(input_path, value)
            argv.append("@" + str(input_path))
        return json.loads(run(argv, scratch, timeout=3600 if command == "index" else 180))
    stage("complete_catalog_refresh")
    indexed = probe("index")
    assert_status(indexed, proof)
    stage("catalog_reopen")
    reopened = probe("status")  # A new process reconstructs TResearchCatalog and checks root identity.
    assert_status(reopened, proof)
    require(indexed == reopened, "Reopened committed catalog differs from refresh result")
    write_json(public / "catalog-status.json", reopened)
    identifiers = []
    descriptors = []
    for study in STUDIES:
        for identifier in study["primary"] + study.get("companions", []) + ([study["registry"]] if "registry" in study else []):
            identifiers.append(identifier)
            descriptors.append({"input": identifier, "study": study["study"], "cohort": study["cohort"],
                                "role": "primary_publication" if identifier in study["primary"]
                                    else ("registry" if identifier == study.get("registry") else "same_cohort_companion")})
    stage("exact_identifiers")
    found = probe("find", identifiers)
    require(len(found["results"]) == len(identifiers), "Exact lookup omitted input rows")
    rows = {normalize_id(r["identifier"]): r for r in found["results"]}
    observed = []
    for desc, row in zip(descriptors, found["results"]):
        require(normalize_id(row["identifier"]) == normalize_id(desc["input"]), "Exact lookup order changed")
        paths = [m["path"] for m in row["matches"]]
        require(paths == sorted(set(paths)), "Exact paths not unique and sorted")
        observed.append({**desc, "normalized_identifier": row["identifier"],
                         "match_count": len(paths), "matches": row["matches"]})
    write_json(public / "exact-identifiers.json", {"results": observed, "corpus_complete": True,
                                                "baseline_or_historical_claim": False})
    for study in STUDIES:
        for identifier in study["primary"]:
            require(any(m["path"] == study["path"] for m in rows[normalize_id(identifier)]["matches"]),
                    f"New summary not retrieved under primary ID: {identifier}")
    stage("registry_fulltext_fallback")
    search_receipts = []
    for study in STUDIES:
        if "registry" not in study:
            continue
        for source_kind in ("source_text", "all"):
            offset, pages, matches = 0, 0, []
            while True:
                page = probe("search", {"terms": study["registry"], "source_kind": source_kind,
                                        "offset": offset, "limit": 100})
                pages += 1
                matches.extend({"path": m["path"], "period": m["period"]} for m in page["matches"])
                nxt = page.get("next_offset")
                if nxt is None:
                    break
                require(isinstance(nxt, int) and nxt > offset, "Search cursor did not advance")
                offset = nxt
            require(len(matches) == page["total"], "Search pagination/count mismatch")
            require(any(m["path"] == study["path"] for m in matches), "Registry fulltext fallback omitted new summary")
            search_receipts.append({"terms": study["registry"], "source_kind": source_kind,
                                    "total": page["total"], "pages": pages, "matches": matches})
        exact_paths = [m["path"] for m in rows[normalize_id(study["registry"])]["matches"]]
        # PMID filenames are not registry exports. Do not force registry exact hits.
        require(study["path"] not in exact_paths, "Unexpected registry exact indexing of PMID summary; review semantics")
    write_json(public / "registry-fallbacks.json", {
        "scope": "Fulltext citation mentions are distinct from exact archive identity",
        "no_assertion_that_full_registry_exact_counts_are_zero": True, "searches": search_receipts})
    stage("own_summary_read_source")
    reads = []
    for study in STUDIES:
        source = probe("read", {"path": study["path"], "offset": 0})
        require(source["path"] == study["path"] and source.get("offset") == 0
                and source.get("next_offset") is None, "New own summary was not fully read")
        text_bytes = source["text"].encode("utf-8")
        require(sha256(text_bytes) == source_files[study["path"]]["sha256"], "ReadSource text differs from approved own summary")
        reads.append({"path": study["path"], "period": source["period"], "bytes": len(text_bytes),
                      "read_source_sha256": sha256(text_bytes), "full_text_uploaded": False})
    write_json(public / "source-read-checks.json", {"results": reads})
    stage("fresh_baseline_dedup")
    original_tree = tree(baseline, proposal["baseline_commit"])
    baseline_delta = {p for p in baseline_tree.keys() | original_tree.keys()
                      if p.startswith("research/") and baseline_tree.get(p) != original_tree.get(p)}
    new_baseline_identity_paths = sorted({m["path"] for r in found["results"]
                                         for m in r["matches"] if m["path"] in baseline_delta})
    write_json(public / "fresh-baseline-dedup-check.json", {
        "original_proposal_baseline_sha": proposal["baseline_commit"],
        "fresh_baseline_sha": args.expected_baseline_sha,
        "changed_research_paths": len(baseline_delta),
        "new_or_modified_baseline_exact_identity_paths": new_baseline_identity_paths,
        "review_required": bool(new_baseline_identity_paths),
        "companion_reports_are_not_independent_cohorts": True})
    # Exercise the real user entrypoint using a CLOSED, same-root catalog copy.
    # No second refresh and no reuse of any production/live database.
    stage("actual_mcp_compile")
    native = compile_program(args, subject,
        subject / "experiments/tools/parkinsons-oracle/parkinsons-oracle.lpr", scratch, "actual-oracle")
    stage("same_root_closed_db_copy")
    default_db = subject / "build/parkinsons-oracle/catalog.sqlite3"
    require(not default_db.exists(), "Actual MCP default database must be fresh, never overwritten")
    default_db.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(database, default_db)
    require(sha256(database.read_bytes()) == sha256(default_db.read_bytes()), "Closed catalog copy differs")
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {},
            "clientInfo": {"name": "maintainer-medical-ci", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
         "params": {"name": "oracle_status", "arguments": {}}},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
         "params": {"name": "oracle_find_sources", "arguments": {"identifiers": identifiers}}},
    ]
    search_requests, read_requests = [], []
    next_request_id = 4
    for question_index, search in enumerate(search_receipts):
        # Include offset zero for an empty result, and drain every expected page.
        for offset in range(0, max(search["total"], 1), 100):
            requests.append({"jsonrpc": "2.0", "id": next_request_id, "method": "tools/call",
                             "params": {"name": "oracle_search_catalog", "arguments": {
                                 "terms": search["terms"], "source_kind": search["source_kind"],
                                 "offset": offset, "limit": 100}}})
            search_requests.append((next_request_id, question_index, offset))
            next_request_id += 1
    for study in STUDIES:
        requests.append({"jsonrpc": "2.0", "id": next_request_id, "method": "tools/call",
                         "params": {"name": "oracle_read_source", "arguments": {
                             "path": study["path"], "offset": 0}}})
        read_requests.append((next_request_id, study))
        next_request_id += 1
    schema_request_id = next_request_id
    requests.append({"jsonrpc": "2.0", "id": schema_request_id, "method": "tools/list", "params": {}})
    payload = ("\n".join(json.dumps(r) for r in requests) + "\n").encode("utf-8")
    stage("actual_mcp_protocol")
    replies = [json.loads(line) for line in run([native, "serve", subject], scratch, 300, payload).splitlines() if line]
    replies_by_id = {r.get("id"): r for r in replies}
    def tool_reply(identifier):
        r = replies_by_id[identifier]
        require("error" not in r and not r["result"].get("isError"), "Actual MCP tool returned an error")
        return json.loads(r["result"]["content"][0]["text"])
    require(1 in replies_by_id and "error" not in replies_by_id[1], "Actual MCP initialize failed")
    actual_status = tool_reply(2)
    assert_status(actual_status["catalog"], proof)
    # Trusted ReadStatus returns these snapshot fields, with no database filename.
    snapshot_fields = ("ready", "revision", "refreshed_at_utc", "skipped_reparse_points",
                       "inventoried", "indexed", "read_errors", "indexed_source_bytes",
                       "scope", "last_refresh_error", "read_error_examples", "read_error_example_limit")
    require(all(field in actual_status["catalog"] and field in reopened for field in snapshot_fields),
            "Actual MCP omitted an immutable catalog snapshot field")
    require({field: actual_status["catalog"][field] for field in snapshot_fields}
            == {field: reopened[field] for field in snapshot_fields},
            "Actual MCP catalog snapshot differs from fresh reopened catalog")
    # Trusted TClaimIndex.LoadGitRevision pins rev-parse --verify HEAD; Status
    # publishes that FRevision, rather than the integer catalog refresh revision.
    require(actual_status["claims"]["revision"] == args.expected_candidate_sha,
            "Actual MCP claim snapshot is not the approved candidate commit")
    actual_found = tool_reply(3)
    require(actual_found["results"] == found["results"], "Actual MCP exact lookup differs from independent probe")
    expected_reply_ids = {r["id"] for r in requests if "id" in r}
    require(set(replies_by_id) == expected_reply_ids and len(replies) == len(expected_reply_ids),
            "Actual MCP omitted, duplicated or unexpectedly answered a notification")
    require(replies_by_id[1]["result"]["protocolVersion"] == "2025-06-18",
            "Actual MCP protocol negotiation differs from requested supported version")
    actual_search_matches = {index: [] for index in range(len(search_receipts))}
    actual_search_pages = {index: 0 for index in range(len(search_receipts))}
    for request_id, question_index, offset in search_requests:
        independent_search = search_receipts[question_index]
        actual_search = tool_reply(request_id)
        actual_matches = [{"path": m["path"], "period": m["period"]} for m in actual_search["matches"]]
        expected_matches = independent_search["matches"][offset:offset + 100]
        expected_next = offset + len(expected_matches)
        if expected_next >= independent_search["total"]:
            expected_next = None
        require(actual_search["total"] == independent_search["total"]
                and actual_search["offset"] == offset
                and actual_search.get("next_offset") == expected_next
                and actual_matches == expected_matches,
                "Actual MCP Search page differs from independent registry fallback")
        actual_search_matches[question_index].extend(actual_matches)
        actual_search_pages[question_index] += 1
    mcp_search_receipts = []
    for question_index, independent_search in enumerate(search_receipts):
        matches = actual_search_matches[question_index]
        require(matches == independent_search["matches"]
                and len(matches) == independent_search["total"]
                and len({m["path"] for m in matches}) == len(matches),
                "Actual MCP did not reproduce the complete registry result set")
        study = next(s for s in STUDIES if s.get("registry") == independent_search["terms"])
        require(any(m["path"] == study["path"] for m in matches),
                "Actual MCP registry fallback omitted the new own summary")
        mcp_search_receipts.append({
            "terms": independent_search["terms"], "source_kind": independent_search["source_kind"],
            "total": len(matches), "pages": actual_search_pages[question_index],
            "complete_ordered_results_equal_independent_probe": True, "own_summary_present": True})
    for request_id, study in read_requests:
        actual_read = tool_reply(request_id)
        require(actual_read["path"] == study["path"] and actual_read.get("next_offset") is None
                and sha256(actual_read["text"].encode("utf-8")) == source_files[study["path"]]["sha256"],
                "Actual MCP ReadSource differs from approved own summary")
    schema_reply = replies_by_id[schema_request_id]
    require("error" not in schema_reply, "Actual MCP tools/list failed")
    tools = {tool["name"]: tool for tool in schema_reply["result"]["tools"]}
    require("source_kind" in tools["oracle_search_catalog"]["inputSchema"]["properties"]
            and "oracle_read_source" in tools and "oracle_find_sources" in tools,
            "Actual MCP omitted minimum retrieval capabilities")
    write_json(public / "actual-mcp-check.json", {
        "transport": "actual subject native MCP stdio", "ci_snapshot_only": True,
        "production_live_mcp_verified": False, "command": ["actual-oracle.exe", "serve", "<candidate-root>"],
        "catalog_status": {field: actual_status["catalog"][field] for field in snapshot_fields},
        "immutable_catalog_snapshot_equal_reopened": True, "snapshot_fields_compared": list(snapshot_fields),
        "claims_revision": actual_status.get("claims", {}).get("revision"),
        "exact_identifier_rows": len(actual_found["results"]),
        "exact_results_equal_independent_probe": True,
        "closed_same_root_catalog_copy": True, "registry_search_questions": len(search_receipts),
        "registry_search_pages_verified": len(search_requests), "registry_search_pagination": mcp_search_receipts,
        "hash_only_source_read_parity_checks": len(read_requests),
        "minimum_retrieval_capabilities_verified": True, "full_schema_parity_verified": False})
    # Recheck complete research bytes after all indexing and user-entrypoint reads.
    stage("post_run_corpus_integrity")
    for row in proof_files:
        hash_disk_file(subject / row["path"], row["git_blob"])
    require(filesystem_research(subject) == {r["path"] for r in proof_files}, "Research inventory changed during CI")
    receipt["corpus"]["post_run_git_blob_recheck_passed"] = True
    receipt["fresh_baseline_identity_review_required"] = bool(new_baseline_identity_paths)
    receipt["catalog_revision"] = reopened["revision"]
    receipt["catalog_refreshed_at_utc"] = reopened["refreshed_at_utc"]
    receipt["positive_primary_publication_checks"] = 9
    receipt["exact_lookup_rows"] = len(observed)
    receipt["actual_mcp_verified"] = True
    receipt["elapsed_seconds"] = round(time.monotonic() - start, 3)
    receipt["status"] = "review_required" if new_baseline_identity_paths else "passed"
    receipt["finished_at_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
    write_json(public / "medical-run.json", receipt)
    require(not new_baseline_identity_paths, "Fresh baseline has target exact-ID records requiring owner dedup review")
    print(json.dumps({"status": "passed", "candidate_code_sha": args.expected_candidate_sha,
                      "public_receipts": "public/", "catalog_documents": reopened["indexed"],
                      "exact_lookup_rows": len(observed), "historical_claims": False}))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog="medical-catalog-ci")
    for key in ("candidate-root", "baseline-root", "compiler", "output-root",
                "expected-candidate-sha", "expected-baseline-sha", "validation-workflow-sha",
                "source-manifest", "fixture-root"):
        parser.add_argument("--" + key, required=True)
    arguments = parser.parse_args()
    STATE["private_root"] = Path(arguments.output_root) / "scratch"
    try:
        main(arguments)
    except Exception as exc:
        private_diagnostic("exception", "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))
        if isinstance(exc, CIError):
            code, line = exc.public_code, exc.harness_line
        elif isinstance(exc, subprocess.TimeoutExpired):
            code, line = "subprocess_timeout", 0
        elif isinstance(exc, OSError):
            code, line = "filesystem_or_process_error", 0
        elif isinstance(exc, (ValueError, KeyError, TypeError)):
            code, line = "response_or_metadata_shape_error", 0
        else:
            code, line = "unexpected_validation_error", 0
        failure = {
            "status": "failed", "candidate_code_sha": public_sha(arguments.expected_candidate_sha),
            "validation_workflow_sha": public_sha(arguments.validation_workflow_sha),
            "stage": STATE["stage"], "code": code, "pinned_harness_line": line,
            "historical_claims": False, "private_diagnostics_uploaded": False}
        try:
            write_json(Path(arguments.output_root) / "public" / "failure.json", failure)
        except OSError:
            pass
        print(f"MEDICAL_CI_FAILED stage={STATE['stage']} code={code} harness_line={line}", file=sys.stderr)
        sys.exit(1)