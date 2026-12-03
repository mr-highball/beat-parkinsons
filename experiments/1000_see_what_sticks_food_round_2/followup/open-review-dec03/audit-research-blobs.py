"""Verify every committed research file on disk. The database only caches completed reads."""
from __future__ import annotations

import argparse
import collections
import ctypes
import csv
import hashlib
import json
import os
import sqlite3
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

BLOCK = 256 * 1024
DEFAULT_REVISION = "859988c5aadad4ac0098873316cb9141b0255011"
CACHE = Path("build/round2-dec03-d/reviewed-blob-hashes")
METHOD = "git-blob-raw-or-crlf-v1"
ACCEPTED = {"raw_blob", "working_crlf_to_blob_lf", "same_after_both_crlf_to_lf"}


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def git(*args):
    return subprocess.check_output(["git", *args])


def inventory():
    result = {}
    stack = [Path("research")]
    while stack:
        directory = stack.pop()
        with os.scandir(directory) as entries:
            for entry in entries:
                name = Path(entry.path).as_posix()
                if entry.is_symlink():
                    result[name] = ("nonregular", 0, 0)
                elif entry.is_dir(follow_symlinks=False):
                    stack.append(Path(entry.path))
                elif entry.is_file(follow_symlinks=False):
                    stat = entry.stat(follow_symlinks=False)
                    result[name] = ("file", stat.st_size, stat.st_mtime_ns)
                else:
                    result[name] = ("nonregular", 0, 0)
    return result


def background_priority(normal_io):
    if normal_io and os.name != "nt":
        return "rate-limited sequential reader at normal I/O priority"
    if os.name != "nt":
        return "single sequential reader"
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    kernel.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    if normal_io:
        if kernel.SetPriorityClass(kernel.GetCurrentProcess(), 0x00004000):
            return "below-normal Windows CPU priority, rate-limited ordinary I/O"
        return "rate-limited sequential reader at ordinary I/O priority"
    if kernel.SetPriorityClass(kernel.GetCurrentProcess(), 0x00100000):
        return "Windows background processing mode"
    return "single sequential reader (background class unavailable)"


def clean(block, carry):
    block = carry + block
    if block.endswith(b"\r"):
        return block[:-1].replace(b"\r\n", b"\n"), b"\r"
    return block.replace(b"\r\n", b"\n"), b""


def git_hash(size):
    return hashlib.sha1(f"blob {size}\0".encode("ascii"))


def normalized_digest(handle):
    digest = hashlib.sha256()
    carry = b""
    while block := handle.read(BLOCK):
        chunk, carry = clean(block, carry)
        digest.update(chunk)
    digest.update(carry)
    return digest.digest()


def compare(name, oid, committed_size, physical):
    _, physical_size, mtime_ns = physical
    digest = git_hash(committed_size)
    with open(name, "rb") as handle:
        before = os.fstat(handle.fileno())
        if (before.st_size, before.st_mtime_ns) != (physical_size, mtime_ns):
            return "file_changed_before_read", ""
        if physical_size == committed_size:
            for block in iter(lambda: handle.read(BLOCK), b""):
                digest.update(block)
            verdict = "raw_blob" if digest.hexdigest() == oid else ""
        else:
            length = 0
            carry = b""
            while block := handle.read(BLOCK):
                chunk, carry = clean(block, carry)
                length += len(chunk)
                digest.update(chunk)
            digest.update(carry)
            length += len(carry)
            verdict = "working_crlf_to_blob_lf" if length == committed_size and digest.hexdigest() == oid else ""
        if not verdict:
            # Only candidate mismatches require the Git body. This also handles an
            # original blob with CRLFs and a worktree normalized in the other direction.
            handle.seek(0)
            physical_digest = normalized_digest(handle)
            with subprocess.Popen(["git", "cat-file", "blob", oid], stdout=subprocess.PIPE) as process:
                blob_digest = normalized_digest(process.stdout)
                if process.wait() != 0:
                    return "git_blob_read_error", oid
            if physical_digest == blob_digest:
                verdict = "same_after_both_crlf_to_lf"
            else:
                return "content_mismatch", f"normalized working SHA256 {physical_digest.hex()}, normalized blob SHA256 {blob_digest.hex()}"
        after = os.fstat(handle.fileno())
        if (after.st_size, after.st_mtime_ns) != (physical_size, mtime_ns):
            return "file_changed_during_read", ""
        return verdict, ""


def atomic_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes((json.dumps(obj, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    tmp.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", default=DEFAULT_REVISION)
    parser.add_argument("--reuse-from-revision", help="allow a verified path/blob with identical physical size and mtime from this prior Git revision")
    parser.add_argument("--normal-io", action="store_true", help="use after other heavy disk work is released")
    parser.add_argument("--checkpoint-every", type=int, default=1024, help="verified paths per durable SQLite commit")
    parser.add_argument("--files-per-second", type=int, default=175)
    parser.add_argument("--mib-per-second", type=int, default=12)
    parser.add_argument("--stop-utc", help="optional ISO timestamp at which to save progress and stop")
    opt = parser.parse_args()
    if opt.files_per_second <= 0 or opt.mib_per_second <= 0 or opt.checkpoint_every <= 0:
        parser.error("positive rate limits required")
    stop = datetime.fromisoformat(opt.stop_utc).astimezone(timezone.utc) if opt.stop_utc else None
    root = Path(git("rev-parse", "--show-toplevel").decode().strip()).resolve()
    os.chdir(root)
    packet = Path(__file__).resolve().parent
    revision = git("rev-parse", "--verify", opt.revision + "^{commit}").decode().strip()
    if git("rev-parse", "--show-object-format").strip() != b"sha1":
        raise ValueError("this checker expects a SHA-1 repository")
    subtree = git("rev-parse", revision + ":research").decode().strip()
    priority = background_priority(opt.normal_io)
    data = git("ls-tree", "-rz", revision, "--", "research")
    by_path = {}
    for item in data.split(b"\0"):
        if item:
            meta, filename = item.split(b"\t", 1)
            mode, kind, oid = meta.split()
            if mode not in {b"100644", b"100755"} or kind != b"blob":
                raise ValueError(f"unsupported entry: {filename!r} {meta!r}")
            by_path[filename.decode("utf-8")] = oid.decode("ascii")
    # The earlier Git size inventory is only a header-length cache. A wrong length
    # cannot pass Git's blob ID check; all contents are checked independently.
    old_inventory = Path("build/round2-dec03-d/checkout-integrity/research-pinned-sizes-from-inventory.tsv")
    sizes = {}
    if old_inventory.is_file():
        with old_inventory.open(encoding="utf-8", newline="") as handle:
            sizes = {row["oid"]: int(row["bytes"]) for row in csv.DictReader(handle, delimiter="\t")}
    need_sizes = sorted(set(by_path.values()) - sizes.keys())
    if need_sizes:
        queried = subprocess.check_output(
            ["git", "cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)"],
            input=("\n".join(need_sizes) + "\n").encode("ascii"),
        )
        lines = queried.decode("ascii").splitlines()
        if len(lines) != len(need_sizes):
            raise ValueError("incomplete Git size lookup")
        for expected, line in zip(need_sizes, lines):
            oid, kind, length = line.split()
            if expected != oid or kind != "blob":
                raise ValueError(f"unexpected Git response {line}")
            sizes[oid] = int(length)
    tree = {path: (oid, sizes[oid]) for path, oid in by_path.items()}
    before = inventory()
    extras = sorted(before.keys() - tree.keys())
    missing = sorted(tree.keys() - before.keys())
    errors = []
    counts = collections.Counter()
    CACHE.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(CACHE / "verified.sqlite")
    journal = db.execute("PRAGMA journal_mode=PERSIST").fetchone()[0]
    db.execute("PRAGMA synchronous=FULL")
    db.execute("CREATE TABLE IF NOT EXISTS verified (revision TEXT, method TEXT, path TEXT, oid TEXT, size INTEGER, mtime INTEGER, verdict TEXT, PRIMARY KEY (revision, method, path))")
    cached = {row[0]: row[1:] for row in db.execute("SELECT path, oid, size, mtime, verdict FROM verified WHERE revision=? AND method=?", (revision, METHOD))}
    reuse_revision = None
    prior_cached = {}
    if opt.reuse_from_revision:
        reuse_revision = git("rev-parse", "--verify", opt.reuse_from_revision + "^{commit}").decode().strip()
        if reuse_revision != revision:
            prior_cached = {row[0]: row[1:] for row in db.execute("SELECT path, oid, size, mtime, verdict FROM verified WHERE revision=? AND method=?", (reuse_revision, METHOD))}
    reused_from_prior = 0
    matching_prior_signatures = 0
    started = utc()
    tic = time.monotonic()
    prior_clock = tic
    bytes_read = 0
    resumed = 0
    examined = 0
    ordered_digest = hashlib.sha256()
    print(f"{started} comparing {len(tree)} pinned research blobs, {len(cached)} cached verifications", flush=True)
    for name, (oid, size) in sorted(tree.items()):
        if stop and datetime.now(timezone.utc) >= stop:
            db.commit()
            db.close()
            atomic_json(CACHE / "progress.json", {"checked": examined, "total": len(tree), "revision": revision, "utc": utc(), "counts": counts, "errors": errors, "paused_at_requested_time": True})
            return 2
        physical = before.get(name)
        if physical is not None and name in prior_cached and prior_cached[name][:3] == (oid, physical[1], physical[2]) and prior_cached[name][3] in ACCEPTED:
            matching_prior_signatures += 1
        if physical is None:
            verdict, detail = "missing", ""
        elif physical[0] != "file":
            verdict, detail = "nonregular", ""
        elif name in cached and cached[name][:3] == (oid, physical[1], physical[2]) and cached[name][3] in ACCEPTED:
            verdict, detail = cached[name][3], ""
            resumed += 1
        elif name in prior_cached and prior_cached[name][:3] == (oid, physical[1], physical[2]) and prior_cached[name][3] in ACCEPTED:
            verdict, detail = prior_cached[name][3], ""
            resumed += 1
            reused_from_prior += 1
            db.execute("INSERT OR REPLACE INTO verified VALUES (?,?,?,?,?,?,?)", (revision, METHOD, name, oid, physical[1], physical[2], verdict))
        else:
            try:
                verdict, detail = compare(name, oid, size, physical)
            except OSError as exc:
                verdict, detail = "read_error", str(exc)
            bytes_read += physical[1]
            if verdict in ACCEPTED:
                db.execute("INSERT OR REPLACE INTO verified VALUES (?,?,?,?,?,?,?)", (revision, METHOD, name, oid, physical[1], physical[2], verdict))
        examined += 1
        counts[verdict] += 1
        if verdict not in ACCEPTED:
            errors.append({"path": name, "git_blob": oid, "status": verdict, "detail": detail})
            print("EXCEPTION", name, verdict, detail, flush=True)
        ordered_digest.update(f"{name}\t{oid}\t{verdict}\n".encode("utf-8"))
        if examined % opt.checkpoint_every == 0:
            db.commit()
        if examined % 32 == 0:
            # Throttle independently of durable transaction size.
            elapsed = time.monotonic() - tic
            target = max((examined - resumed) / opt.files_per_second, bytes_read / (opt.mib_per_second * 1024 * 1024))
            if target > elapsed:
                time.sleep(target - elapsed)
        if time.monotonic() - prior_clock > 30:
            atomic_json(CACHE / "progress.json", {"checked": examined, "total": len(tree), "revision": revision, "utc": utc(), "counts": counts, "errors": errors})
            print(f"{utc()} {examined}/{len(tree)} {dict(counts)}", flush=True)
            prior_clock = time.monotonic()
    db.commit()
    db.close()
    after = inventory()
    changed = sorted(name for name in before.keys() | after.keys() if before.get(name) != after.get(name))
    receipt = {
        "revision": revision, "research_subtree": subtree, "started_utc": started, "completed_utc": utc(),
        "blob_size_lookups": len(need_sizes), "method": METHOD, "description": "Enumerated git ls-tree -rz, using previously cached sizes for identical Git blob IDs and one batched metadata lookup for any other blobs. Checked SHA-1 of Git blob header plus physical bytes when lengths matched, or streamed CRLF-to-LF bytes when lengths differed. Only residual candidates required streaming a Git blob body and comparing both CRLF-normalized SHA-256 digests. No other normalization.",
        "physical_inventory": "Regular research files checked before and after hashing; path set, file size and last-write nanoseconds compared. Restart cache keys use revision, method, expected blob ID, physical size and last-write nanoseconds.",
        "reader": {"workers": 1, "block_bytes": BLOCK, "priority": priority, "target_files_per_second": opt.files_per_second, "target_bytes_per_second": opt.mib_per_second * 1024 * 1024},
        "expected_paths": len(tree), "regular_files_on_disk": sum(row[0] == "file" for row in after.values()),
        "committed_bytes": sum(row[1] for row in tree.values()), "physical_bytes": sum(row[1] for row in after.values()),
        "checkpoint_every_paths": opt.checkpoint_every, "sqlite_journal_mode": journal, "matching_signatures_in_prior_revision": matching_prior_signatures,
        "reread_paths": examined - resumed, "resumed_verified_paths": resumed, "reuse_from_revision": reuse_revision,
        "verified_paths_reused_from_that_prior_revision": reused_from_prior, "counts": counts,
        "absent_paths": missing, "unexpected_paths": extras, "unstable_paths": changed, "verification_errors": errors,
        "ordered_path_blob_verdict_sha256": ordered_digest.hexdigest(),
        "pass": (not missing and not extras and not changed and not errors and examined == len(tree)),
    }
    atomic_json(CACHE / "progress.json", {"checked": examined, "total": len(tree), "revision": revision, "utc": utc(), "counts": counts, "errors": errors})
    atomic_json(packet / "checkout-research-content-audit.json", receipt)
    print(f"{receipt['completed_utc']} pass={receipt['pass']} {dict(counts)}; stable={not changed}, extras={len(extras)}", flush=True)
    return 0 if receipt["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
