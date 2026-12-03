"""Verify relative Markdown links introduced in this review against the named local Git tree."""
import argparse
import os
from pathlib import Path
import posixpath
import re
import subprocess
from urllib.parse import unquote, urlsplit

BASE = "cfd091baea45e595f08a715b40ddd5591bdb0aac"
LINK = re.compile(r"!?\[[^\]\n]*\]\(\s*(?:<([^>\n]+)>|((?:\\.|[^()\s]|\([^()\n]*\))+))(?:\s+\"[^\"]*\")?\s*\)")
def git(*args):
    return subprocess.check_output(["git", *args])
def text_at(revision, path):
    return git("show", revision + ":" + path).decode("utf-8-sig")
def local_links(data, name):
    result = set()
    fence = None
    for line in data.splitlines():
        marker = re.match(r"^\s*(\x60{3,}|~{3,})", line)
        if marker:
            if not fence:
                fence = marker.group(1)[0]
            elif fence == marker.group(1)[0]:
                fence = None
            continue
        if fence:
            continue
        for match in LINK.finditer(line):
            target = (match.group(1) or match.group(2)).replace("\\(", "(").replace("\\)", ")")
            parsed = urlsplit(target)
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue
            path = unquote(parsed.path)
            relative = path.lstrip("/") if path.startswith("/") else posixpath.join(posixpath.dirname(name), path)
            result.add((target, posixpath.normpath(relative)))
    return result
def paths_at(revision):
    return {os.fsdecode(p) for p in git("ls-tree","-rz","--name-only",revision).split(b"\0") if p}
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reviewed_revision")
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    latest=git("rev-parse","--verify",args.reviewed_revision+"^{commit}").decode().strip()
    new=paths_at(latest)
    base=paths_at(BASE)
    dirs=set()
    for f in new:
        directory=posixpath.dirname(f)
        while directory and directory not in dirs:
            dirs.add(directory)
            directory=posixpath.dirname(directory)
    changed=[os.fsdecode(x) for x in git("diff","--name-only","-z","--diff-filter=ACMR",BASE,latest,"--","*.md").split(b"\0") if x]
    missing=[]
    lines=["document\tnew_relative_links\tresolved_in_reviewed_revision\treviewed_revision"]
    for name in sorted(changed):
        old=local_links(text_at(BASE,name),name) if name in base else set()
        delta=local_links(text_at(latest,name),name)-old
        unresolved=[target for target,loc in delta if loc not in new and loc not in dirs]
        missing.extend((name,url) for url in unresolved)
        lines.append(f"{name}\t{len(delta)}\t{len(delta)-len(unresolved)}\t{latest}")
    data="\n".join(lines)+"\n"
    if args.output:
        args.output.write_bytes(data.encode("utf-8"))
    else:
        print(data,end="")
    if missing:
        raise SystemExit("Unresolved newly introduced relative links: "+repr(sorted(missing)))
if __name__=="__main__":
    main()
