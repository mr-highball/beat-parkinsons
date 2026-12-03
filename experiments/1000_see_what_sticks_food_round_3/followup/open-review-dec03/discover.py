"""Run or resume the Round 3 Europe PMC search plan. Record bibliographic metadata only."""
import argparse
import csv
import datetime as dt
import json
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
API = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"

def clean(value):
    return " ".join(str(value or "").split())

def stamp():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")

def request(params):
    url = API + "?" + urlencode(params)
    for attempt in range(4):
        try:
            req = Request(url, headers={"Accept":"application/json","User-Agent":"BeatParkinsonsEvidenceReview/1.0"})
            with urlopen(req, timeout=45) as response:
                return json.load(response)
        except HTTPError as exc:
            if exc.code not in {429, 500, 502, 503, 504} or attempt == 3:
                raise
            retry = str(exc.headers.get("Retry-After", ""))
            time.sleep(min(60, int(retry)) if retry.isdigit() else 2 ** (attempt+1))
        except (OSError,ValueError):
            if attempt == 3:
                raise
            time.sleep(2 ** (attempt+1))

def fetch(row):
    base = {"query":row["query"],"format":"json","resultType":"lite","pageSize":1000}
    result = {"key":row["key"],"query":row["query"],"searched":stamp(),"status":"unavailable","reported":None,"pages":0,"records":[],"url":API+"?"+urlencode(base),"limitation":""}
    cursor = "*"
    observed = set()
    try:
        while cursor:
            data = request(dict(base,cursorMark=cursor))
            if "hitCount" not in data:
                raise ValueError("Provider returned no hit count")
            reported = int(data["hitCount"])
            if result["reported"] is None:
                result["reported"] = reported
            if reported != result["reported"]:
                raise ValueError("Provider total changed while paging; repeat this query")
            result["pages"] += 1
            hits = data["resultList"].get("result", [])
            for hit in hits:
                key = (hit.get("source",""), str(hit.get("id","")))
                if not all(key) or key in observed:
                    raise ValueError("Missing or duplicate provider identifier during paging")
                observed.add(key)
                result["records"].append([*key, clean(hit.get("pmid")), clean(hit.get("pmcid")),
                    clean(hit.get("doi")), clean(hit.get("firstPublicationDate",hit.get("pubYear"))), clean(hit.get("title"))])
            if len(observed) == reported:
                result["status"] = "retrieved"
                break
            nxt = data.get("nextCursorMark")
            if not hits or not nxt or nxt == cursor or len(observed) > reported:
                raise ValueError("Incomplete provider pagination; confirmed count differs from retained records")
            cursor = nxt
    except Exception as exc:
        result["status"] = "partial" if result["records"] else "unavailable"
        result["limitation"] = clean(f"{type(exc).__name__}: {exc}")[:340]
    return result

def write_table(target, columns, rows):
    tmp = target.with_suffix(".tsv.tmp")
    with tmp.open("w",encoding="utf-8",newline="") as out:
        w = csv.writer(out,delimiter="\t",lineterminator="\n")
        w.writerow(columns)
        w.writerows(rows)
    tmp.replace(target)

def export(db, plan):
    states, links, docs = [], [], {}
    for row in plan:
        stored = db.execute("select query, payload from receipts where key = ?",(row["key"],)).fetchone()
        if not stored or stored[0] != row["query"]:
            continue
        item = json.loads(stored[1])
        states.append([row["key"],row["id"],row["group"],item["searched"],item["status"],item["reported"],len(item["records"]),item["pages"],item["url"],item["limitation"]])
        for rec in item["records"]:
            record_key = ":".join(rec[:2])
            docs[record_key] = rec
            links.append([row["key"],row["id"],record_key])
    write_table(HERE/"europepmc-searches.tsv",["key","id","group","searched_utc","status","reported","retrieved","pages","url","limitation"],states)
    write_table(HERE/"europepmc-hit-map.tsv",["key","id","provider_record"],links)
    write_table(HERE/"europepmc-records.tsv",["source","record","pmid","pmcid","doi","first_public_date","title"],(docs[k] for k in sorted(docs)))
    print(f"{stamp()} recorded {len(states)}/{len(plan)} queries, {len(links)} query hits and {len(docs)} distinct records",flush=True)

def run(args):
    with (HERE/"europepmc-plan.tsv").open(encoding="utf-8-sig",newline="") as f:
        plan = list(csv.DictReader(f,delimiter="\t"))
    args.cache.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(args.cache/"queries.sqlite3") as db:
        db.execute("create table if not exists receipts (key text primary key, query text not null, status text not null, payload text not null)")
        loaded = dict((k,(q,s)) for k,q,s in db.execute("select key,query,status from receipts"))
        todo = [r for r in plan if (not args.group or r["group"] in args.group) and loaded.get(r["key"]) != (r["query"],"retrieved")]
        if args.limit:
            todo = todo[:args.limit]
        if args.export_only:
            export(db,plan)
            return
        with ThreadPoolExecutor(max_workers=args.workers) as workers:
            for offset in range(0,len(todo),24):
                block=todo[offset:offset+24]
                failed=0
                for job in as_completed([workers.submit(fetch,r) for r in block]):
                    item=job.result()
                    db.execute("insert or replace into receipts (key,query,status,payload) values (?,?,?,?)",(item["key"],item["query"],item["status"],json.dumps(item,ensure_ascii=False)))
                    db.commit()
                    failed += item["status"] != "retrieved"
                if offset % 96 == 0 or failed or offset+24>=len(todo):
                    export(db,plan)
                if failed == len(block):
                    raise RuntimeError("This entire block failed. Check the provider before resuming.")
                time.sleep(0.6)
        export(db,plan)

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache",type=Path,default=Path("build/round3-open-review-discovery"))
    parser.add_argument("--group",action="append", choices=list("abcde"))
    parser.add_argument("--workers",type=int,choices=[1,2,3,4],default=3)
    parser.add_argument("--limit",type=int)
    parser.add_argument("--export-only",action="store_true")
    run(parser.parse_args())
