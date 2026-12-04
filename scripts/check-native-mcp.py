#!/usr/bin/env python3
"""Exercise the native Oracle's real index and persistent MCP stdio entry points.

Uses only Python's standard library. Each invocation retains a new small fixture
under --build-root; it never indexes the working research archive or removes it.
"""

import argparse
import errno
import json
import os
from pathlib import Path
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time


class CheckFailure(Exception):
    pass


def require(condition, message):
    if not condition:
        raise CheckFailure(message)


def parse_json(raw):
    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "Duplicate JSON object key")
            result[key] = value
        return result

    def invalid_constant(value):
        raise CheckFailure("Nonstandard JSON constant: " + value)

    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_keys,
                          parse_constant=invalid_constant)
    except (UnicodeError, ValueError) as error:
        raise CheckFailure("Native stdout was not valid UTF-8 JSON") from error


class NativeProcess:
    """Drain both pipes concurrently, with bounded output and response deadlines."""

    MAX_LINE = 256 * 1024
    MAX_STDOUT = 2 * 1024 * 1024
    MAX_STDERR = 64 * 1024

    def __init__(self, command, fixture, environment, timeout, expected_exit=0):
        self.timeout = timeout
        self.expected_exit = expected_exit
        self.lines = queue.Queue(maxsize=64)
        self.failure = None
        self.stderr = bytearray()
        self.process = subprocess.Popen(
            command, cwd=str(fixture), env=environment, stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=-1)
        self.readers = [
            threading.Thread(target=self._read_stdout, daemon=True),
            threading.Thread(target=self._read_stderr, daemon=True),
        ]
        for reader in self.readers:
            reader.start()

    def _post(self, value):
        try:
            self.lines.put_nowait(value)
        except queue.Full:
            self.failure = "Native stdout produced too many unrequested lines"

    def _read_stdout(self):
        total = 0
        try:
            while True:
                line = self.process.stdout.readline(self.MAX_LINE + 1)
                if not line:
                    break
                total += len(line)
                if (len(line) > self.MAX_LINE or total > self.MAX_STDOUT
                        or not line.endswith(b"\n")):
                    self.failure = "Native stdout exceeded its framing or byte bound"
                    break
                self._post(line)
        except (OSError, ValueError):
            self.failure = "Native stdout reader failed"
        finally:
            self._post(None)

    def _read_stderr(self):
        try:
            while True:
                chunk = self.process.stderr.read(4096)
                if not chunk:
                    return
                if len(self.stderr) + len(chunk) > self.MAX_STDERR:
                    self.failure = "Native stderr exceeded its byte bound"
                    return
                self.stderr.extend(chunk)
        except (OSError, ValueError):
            self.failure = "Native stderr reader failed"

    def check_io(self):
        require(self.failure is None, self.failure or "Native pipe failure")

    def send(self, value):
        self.check_io()
        require(not self.process.stdin.closed, "MCP stdin closed before a request")
        data = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
        encoded = data.encode("utf-8") + b"\n"
        require(len(encoded) <= 4096, "Owner request exceeded its byte bound")
        try:
            self.process.stdin.write(encoded)
            self.process.stdin.flush()
        except (BrokenPipeError, OSError) as error:
            raise CheckFailure("Native process closed MCP stdin") from error

    def receive(self):
        deadline = time.monotonic() + self.timeout
        while True:
            self.check_io()
            remaining = deadline - time.monotonic()
            require(remaining > 0, "Timed out waiting for a reply before stdin EOF")
            try:
                line = self.lines.get(timeout=min(0.1, remaining))
            except queue.Empty:
                continue
            require(line is not None, "Native stdout closed before a reply")
            return parse_json(line)

    def finish(self):
        if not self.process.stdin.closed:
            self.process.stdin.close()
        deadline = time.monotonic() + self.timeout
        while self.process.poll() is None:
            self.check_io()
            remaining = deadline - time.monotonic()
            require(remaining > 0, "Native process did not exit after stdin EOF")
            try:
                self.process.wait(timeout=min(0.1, remaining))
            except subprocess.TimeoutExpired:
                pass
        for reader in self.readers:
            reader.join(timeout=2)
            require(not reader.is_alive(), "Native pipe reader did not finish")
        self.check_io()
        succeeded = (self.process.returncode != 0 if self.expected_exit is None
                     else self.process.returncode == self.expected_exit)
        require(succeeded,
                "Unexpected native exit " + str(self.process.returncode)
                + ": " + self.stderr.decode("utf-8", errors="replace")[:500])
        while True:
            try:
                extra = self.lines.get_nowait()
            except queue.Empty:
                break
            require(extra is None, "Unrequested stdout response or diagnostic chatter")

    def abort(self):
        if self.process.poll() is None:
            self.process.kill()
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
        for pipe in (self.process.stdin, self.process.stdout, self.process.stderr):
            try:
                pipe.close()
            except OSError:
                pass
        for reader in self.readers:
            reader.join(timeout=1)

    def __enter__(self):
        return self

    def __exit__(self, kind, error, traceback):
        if kind is not None:
            self.abort()
            return False
        try:
            self.finish()
        except BaseException:
            self.abort()
            raise
        finally:
            for pipe in (self.process.stdin, self.process.stdout, self.process.stderr):
                pipe.close()
        return False


class Mcp:
    def __init__(self, child):
        self.child = child
        self.next_id = 0
        self.calls = 0

    def request(self, method, parameters):
        self.next_id += 1
        request_id = self.next_id
        self.child.send({"jsonrpc": "2.0", "id": request_id,
                         "method": method, "params": parameters})
        response = self.child.receive()
        require(not self.child.process.stdin.closed,
                "Reply was observed only after stdin EOF")
        require(isinstance(response, dict) and response.get("jsonrpc") == "2.0"
                and type(response.get("id")) is int and response["id"] == request_id,
                "Unexpected JSON-RPC response or stdout chatter")
        require("error" not in response and isinstance(response.get("result"), dict),
                "JSON-RPC request failed: " + method)
        return response["result"]

    def initialize(self):
        result = self.request("initialize", {
            "protocolVersion": "2024-11-05", "capabilities": {},
            "clientInfo": {"name": "owner-native-mcp-check", "version": "1"}})
        require(result.get("protocolVersion") == "2024-11-05",
                "Initialize did not negotiate the requested supported protocol")
        self.child.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        listing = self.request("tools/list", {})
        require(isinstance(listing.get("tools"), list), "Missing real MCP tool list")
        names = {tool.get("name") for tool in listing["tools"]
                 if isinstance(tool, dict)}
        require({"oracle_search_catalog", "oracle_find_sources", "oracle_read_source"}
                <= names, "Catalog tools were absent from tools/list")

    def call(self, name, arguments, expect_error=False):
        self.calls += 1
        result = self.request("tools/call", {"name": name, "arguments": arguments})
        content = result.get("content")
        require(isinstance(content, list) and len(content) == 1
                and isinstance(content[0], dict) and content[0].get("type") == "text"
                and isinstance(content[0].get("text"), str),
                "Tool result did not contain one text block")
        if "isError" in result:
            require(isinstance(result["isError"], bool), "Tool isError was not Boolean")
        failed = result.get("isError", False)
        if expect_error:
            require(failed is True and bool(content[0]["text"]),
                    "Unsafe or invalid tool request was not rejected: " + name)
            require("OUTSIDE_OWNER_FIXTURE" not in content[0]["text"],
                    "Rejected source request exposed outside file content")
            return None
        require(failed is False, "Tool failed: " + name + ": " + content[0]["text"][:300])
        data = parse_json(content[0]["text"].encode("utf-8"))
        require(isinstance(data, dict), "Inner catalog tool result was not an object")
        return data


def verify_sqlite_mapping(child, expected):
    """Inspect only this owned Linux server after a real catalog call loaded SQLite."""
    if expected is None:
        return
    require(child.process.poll() is None, "Native server exited before SQLite mapping check")
    with Path("/proc", str(child.process.pid), "maps").open("rb") as stream:
        raw = stream.read(4 * 1024 * 1024 + 1)
    require(len(raw) <= 4 * 1024 * 1024, "Owned native process maps exceeded its bound")
    mapped = set()
    for line in os.fsdecode(raw).splitlines():
        fields = line.split(None, 5)
        if len(fields) != 6 or not fields[5].startswith("/"):
            continue
        path = re.sub(r"\\([0-7]{3})", lambda match: chr(int(match[1], 8)), fields[5])
        if Path(path[:-10] if path.endswith(" (deleted)") else path).name.startswith("libsqlite3.so"):
            require(not path.endswith(" (deleted)"), "Loaded SQLite library was deleted")
            mapped.add(Path(path).resolve(strict=True))
    require(expected in mapped, "Owned native server did not load the requested SQLite library")
    require(mapped == {expected}, "Owned native server also loaded a different SQLite library")


def write_fixture(root, relative, body):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body.encode("utf-8"))
    return path


def link_if_supported(name, operation, skipped):
    try:
        operation()
        return True
    except OSError as error:
        unsupported = {errno.EPERM, errno.EACCES, errno.ENOSYS,
                       getattr(errno, "ENOTSUP", errno.EINVAL),
                       getattr(errno, "EOPNOTSUPP", errno.EINVAL)}
        if error.errno not in unsupported and getattr(error, "winerror", None) not in {1, 50, 1314}:
            raise
        skipped.append({"check": name, "reason": "filesystem capability unavailable",
                        "errno": error.errno, "winerror": getattr(error, "winerror", None)})
        return False


def search_paths(client, **arguments):
    query = {"terms": "ownernativefixture", "offset": 0, "limit": 100}
    query.update(arguments)
    data = client.call("oracle_search_catalog", query)
    require(isinstance(data.get("matches"), list), "Missing catalog matches")
    return data, [match["path"] for match in data["matches"]]


def read_complete(client, path, expected):
    offset = 0
    pieces = []
    for unused in range(32):
        page = client.call("oracle_read_source", {"path": path, "offset": offset})
        require(page.get("path") == path and page.get("offset") == offset,
                "Source page identity or byte offset changed")
        require(isinstance(page.get("text"), str), "Source page text was missing")
        piece = page["text"].encode("utf-8")
        require(len(piece) <= 16384, "Source page exceeded its byte limit")
        pieces.append(piece)
        following = page.get("next_offset")
        if following is None:
            require(b"".join(pieces) == expected, "UTF-8 paged source bytes changed")
            require(len(pieces) > 1, "Fixture did not exercise paged source reads")
            return
        require(type(following) is int and piece and following == offset + len(piece),
                "Source paging did not advance by complete UTF-8 bytes")
        offset = following
    raise CheckFailure("Source paging exceeded the owner fixture bound")


def run_checks(binary, build_root, timeout, sqlite_library):
    fixture = Path(tempfile.mkdtemp(prefix="native-mcp-", dir=str(build_root)))
    (fixture / "experiments").mkdir()
    temporary = fixture / "tmp"
    temporary.mkdir()
    environment = os.environ.copy()
    environment.update({"TEMP": str(temporary), "TMP": str(temporary),
                        "TMPDIR": str(temporary), "PYTHONDONTWRITEBYTECODE": "1"})
    prefix = "research/2020-2024/Source-Text/"
    main = prefix + "owner-caf\u00e9.txt"
    culture = "research/2020-2024/Cultural-and-Experiential/Conversations/note.txt"
    main_body = ("Title: Owner native MCP fixture\n"
                 "Source: https://pubmed.ncbi.nlm.nih.gov/85000041/\n"
                 "PMID: 85000041\nDOI: 10.54321/owner-native-smoke\n\n"
                 + "ownernativefixture caf\u00e9 \u03bb \u8336 \U0001f375\n" * 1200)
    regular = {
        main: main_body,
        prefix + "second.txt": "ownernativefixture second source\n",
        culture: "Title: Owner conversation fixture\nSource: https://example.invalid/fixture\n\nownernativefixture cultural caf\u00e9\n",
        prefix + "replace-file.txt": "ownernativefixture replaceable file\n",
        prefix + "linked-parent/inside.txt": "ownernativefixture replaceable parent\n",
        prefix + "hardlink-file.txt": "ownernativefixture hardlink target\n",
        prefix + "changed-file.txt": "ownernativefixture mutable source\n",
    }
    for relative, body in regular.items():
        write_fixture(fixture, relative, body)
    # Empty is valid; a directory that cannot be inventoried is not empty.
    (fixture / prefix / "empty-directory").mkdir()
    outside = fixture / "outside"
    outside.mkdir()
    secret = outside / "secret.txt"
    secret.write_text("OUTSIDE_OWNER_FIXTURE privateoutsidefixture\n", encoding="utf-8")
    (outside / "inside.txt").write_bytes(secret.read_bytes())
    skipped = []
    file_symlink = link_if_supported("file symlink", lambda: os.symlink(
        str(secret), str(fixture / (prefix + "unindexed-link.txt"))), skipped)
    directory_symlink = link_if_supported("directory symlink", lambda: os.symlink(
        str(outside), str(fixture / (prefix + "unindexed-directory")),
        target_is_directory=True), skipped)

    if sys.platform.startswith("linux"):
        require(file_symlink and directory_symlink, "Linux link rejection fixtures were unavailable")

    with NativeProcess([str(binary), "index", str(fixture)], fixture, environment, timeout) as child:
        child.process.stdin.close()
        status = child.receive()
        require(isinstance(status, dict) and status.get("ready") is True,
                "Real index entry point did not report a ready catalog")
    permission_failure_checked = False
    if sys.platform.startswith("linux"):
        require(os.geteuid() != 0, "Linux permission regression requires a nonroot runner")
        directory = fixture / prefix / "linked-parent"
        previous_mode = directory.stat().st_mode & 0o7777
        directory.chmod(0)
        try:
            with NativeProcess([str(binary), "index", str(fixture)], fixture,
                               environment, timeout, expected_exit=None) as denied:
                denied.process.stdin.close()
            require("Cannot inventory" in denied.stderr.decode("utf-8", errors="replace"),
                    "Unreadable directory failed for an unexpected reason")
            permission_failure_checked = True
        finally:
            directory.chmod(previous_mode)
    expected_paths = set(regular)
    calls = 0
    with NativeProcess([str(binary), "serve", str(fixture)], fixture, environment, timeout) as child:
        client = Mcp(child)
        client.initialize()
        data, paths = search_paths(client)
        verify_sqlite_mapping(child, sqlite_library)
        require(not permission_failure_checked or (
                    type(status.get("revision")) is int
                    and type(data.get("revision")) is int
                    and data["revision"] == status["revision"]),
                "Failed directory inventory committed a partial catalog refresh")
        require(data.get("total") == len(expected_paths)
                and len(paths) == len(set(paths)) and set(paths) == expected_paths,
                "Real catalog search inventory differs from the fresh fixture")
        # FTS relevance determines order; validate pagination against the real full page.
        expected_order = list(paths)
        page, paths = search_paths(client, limit=1)
        require(paths == expected_order[:1] and page.get("next_offset") == 1,
                "Catalog first-page offset is incorrect")
        unused, paths = search_paths(client, offset=1, limit=2)
        require(paths == expected_order[1:3], "Catalog continuation page is incorrect")
        unused, paths = search_paths(client, source_kind="conversations", period="2020-2024")
        require(paths == [culture], "Cultural source-kind/period filtering failed")
        source = client.call("oracle_read_source", {"path": culture, "offset": 0})
        require(source.get("cultural", {}).get("collection") == "conversations",
                "Real source read omitted cultural metadata")
        identifiers = ["PMID:85000041", "DOI:10.54321/owner-native-smoke",
                       "PMID:85000099", "PMID:85000041"]
        found = client.call("oracle_find_sources", {"identifiers": identifiers})
        results = found.get("results")
        require(isinstance(results, list) and len(results) == len(identifiers),
                "Exact-ID result count changed")
        require([result.get("identifier") for result in results] == identifiers,
                "Exact identifier lookup changed input order or dropped a duplicate")
        require([[match["path"] for match in result["matches"]] for result in results]
                == [[main], [main], [], [main]],
                "Exact identifier lookup did not resolve only its source")
        read_complete(client, main, main_body.encode("utf-8"))
        eof = client.call("oracle_read_source", {"path": main, "offset": len(main_body.encode("utf-8"))})
        require(eof.get("text") == "" and eof.get("next_offset") is None,
                "Source read at exact EOF was incorrect")
        hidden = client.call("oracle_search_catalog", {"terms": "privateoutsidefixture"})
        require(hidden.get("total") == 0, "Index followed an outside symlink")
        for bad_path in ("../outside/secret.txt", "research/../outside/secret.txt",
                         prefix + "../../outside/secret.txt", str(secret),
                         main.replace("/", "\\"), main.replace("owner-", "OWNER-")):
            client.call("oracle_read_source", {"path": bad_path}, expect_error=True)
        continuation = main_body.encode("utf-8").index(b"\xc3\xa9") + 1
        for offset in (-1, len(main_body.encode("utf-8")) + 1, continuation):
            client.call("oracle_read_source", {"path": main, "offset": offset}, expect_error=True)
        client.call("oracle_search_catalog", {"terms": "ownernativefixture", "source_kind": "invalid"}, expect_error=True)
        new_path = prefix + "not-indexed.txt"
        write_fixture(fixture, new_path, "not indexed after refresh\n")
        client.call("oracle_read_source", {"path": new_path}, expect_error=True)
        changed = fixture / (prefix + "changed-file.txt")
        with changed.open("ab") as stream:
            stream.write(b"changed after indexing\n")
        client.call("oracle_read_source", {"path": prefix + "changed-file.txt"}, expect_error=True)
        if file_symlink:
            victim = fixture / (prefix + "replace-file.txt")
            victim.rename(outside / "saved-file.txt")
            os.symlink(str(secret), str(victim))
            client.call("oracle_read_source", {"path": prefix + "replace-file.txt"}, expect_error=True)
        if directory_symlink:
            victim = fixture / (prefix + "linked-parent")
            victim.rename(outside / "saved-parent")
            os.symlink(str(outside), str(victim), target_is_directory=True)
            client.call("oracle_read_source", {"path": prefix + "linked-parent/inside.txt"}, expect_error=True)
        hardlink = link_if_supported("hardlink", lambda: os.link(
            str(fixture / (prefix + "hardlink-file.txt")), str(outside / "hardlink-copy.txt")), skipped)
        if sys.platform.startswith("linux"):
            require(hardlink, "Linux hardlink rejection fixture was unavailable")
        if hardlink:
            client.call("oracle_read_source", {"path": prefix + "hardlink-file.txt"}, expect_error=True)
        # The same still-open connection must remain usable after every rejection.
        read_complete(client, main, main_body.encode("utf-8"))
        calls += client.calls
    with NativeProcess([str(binary), "serve", str(fixture)], fixture, environment, timeout) as child:
        client = Mcp(child)
        client.initialize()
        unused, paths = search_paths(client)
        verify_sqlite_mapping(child, sqlite_library)
        require(paths == expected_order, "Catalog inventory changed on close/reopen without refresh")
        read_complete(client, main, main_body.encode("utf-8"))
        calls += client.calls
    return {"status": "passed", "tool_calls": calls, "fixture": str(fixture),
            "persistent_sessions": 2, "filesystem_checks_skipped": skipped,
            "unreadable_directory_rollback_verified": permission_failure_checked,
            "sqlite_library_verified": sqlite_library is not None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--build-root", required=True, type=Path)
    parser.add_argument("--sqlite-library", type=Path,
                        help="Linux only: require this exact library in the owned server maps")
    parser.add_argument("--timeout", type=float, default=20,
                        help="Per-command/reply deadline in seconds (1..120)")
    arguments = parser.parse_args()
    require(1 <= arguments.timeout <= 120, "Timeout must be between 1 and 120 seconds")
    binary = arguments.binary.resolve(strict=True)
    require(binary.is_file(), "Native binary must be an existing file")
    sqlite_library = None
    if arguments.sqlite_library is not None:
        require(sys.platform.startswith("linux"), "--sqlite-library is supported only on Linux")
        sqlite_library = arguments.sqlite_library.resolve(strict=True)
        require(sqlite_library.is_file(), "SQLite library must be an existing file")
    build_root = arguments.build_root.resolve()
    require(not (os.name == "nt" and build_root.drive.upper() == "C:"),
            "Windows test fixtures must stay off the system drive")
    build_root.mkdir(parents=True, exist_ok=True)
    result = run_checks(binary, build_root, arguments.timeout, sqlite_library)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (CheckFailure, OSError, ValueError, KeyError, TypeError) as error:
        print("FAIL native MCP check: " + str(error), file=sys.stderr)
        sys.exit(1)
