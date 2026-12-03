"""Complementary symptom searches without a Parkinson population filter.

Run this script from the independent review worktree. Bibliographic metadata and
query receipts go into this packet. The cache stays under ignored build/.
"""
import concurrent.futures
import datetime
import hashlib
import json
import sys
from pathlib import Path
from urllib.parse import urlencode

PACKET = Path(__file__).resolve().parent
sys.path.insert(0, str(PACKET.parent))
import search as shared

CACHE = shared.CACHE / "a-broader"
def work(args):
    claim, query = args
    cache = CACHE / (claim["id"] + ".json")
    if cache.exists():
        saved = json.loads(cache.read_text(encoding="utf-8"))
        if saved["query"] == query and saved["status"] == "retrieved":
            return saved
    params = {"query": query, "format": "json", "resultType": "lite", "pageSize": 1000}
    address = shared.EUROPE + "?" + urlencode(params)
    stamp = shared.now().isoformat(timespec="seconds")
    rows, n, error = [], "", ""
    try:
        cursor = "*"
        while cursor:
            data = shared.get(shared.EUROPE, dict(params, cursorMark=cursor))
            n = int(data["hitCount"])
            for hit in data.get("resultList", {}).get("result", []):
                key = hit["source"] + ":" + hit["id"]
                rows.append([key, shared.clean(hit.get("title")), hit.get("doi",""), hit.get("firstPublicationDate","")])
            nxt = data.get("nextCursorMark")
            if len(rows) >= n or not nxt or nxt == cursor:
                break
            cursor = nxt
        if len(rows) != n or len({r[0] for r in rows}) != n:
            raise ValueError(f"Returned {n}, retrieved {len(rows)}")
    except Exception as exc:
        error = str(exc)
    result = dict(id=claim["id"],date_utc=stamp,query=query,address=address,records=rows,
                  count=n,status="unavailable" if error else "retrieved",error=error)
    cache.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    return result
def run():
    CACHE.mkdir(parents=True,exist_ok=True)
    inputs = shared.load_tsv(PACKET / "baseline-queue.tsv")
    vocab = {r["ingredient"]:r["discovery_terms"].split("|") for r in shared.load_tsv(PACKET.parent / "exposure-terms.tsv")}
    symptoms = {r["symptom"]:r["aliases"].split("|") for r in shared.table("symptoms.tsv")}
    leads = {"adzuki beans":["Phaseolus angularis"],"annatto":["bixin","norbixin"],"allspice":["Pimenta officinalis"],
             "anise seed":["Pimpinella anisum"],"almond":["Prunus dulcis"],"almond oil":["sweet almond oil"],
             "amaranth":["amaranth grain","amaranth seed","Amaranthus caudatus","Amaranthus hypochondriacus","Amaranthus cruentus"]}
    def query(c):
        foods = shared.terms([c["ingredient"]] + vocab[c["ingredient"]] + leads[c["ingredient"]])
        outcomes = shared.terms([c["symptom"]] + symptoms[c["symptom"]] + [shared.re.sub(r" (severity|frequency|impairment)$","",c["symptom"])])
        return " AND ".join("(" + " OR ".join(f'TITLE_ABS:"{t}"' for t in items) + ")" for items in (foods,outcomes))
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        jobs = [executor.submit(work,(c,query(c))) for c in inputs]
        for _ in concurrent.futures.as_completed(jobs):
            _.result()
    results = [json.loads((CACHE / (c["id"] + ".json")).read_text(encoding="utf-8")) for c in inputs]
    shared.save_tsv(PACKET/"endpoint-queries.tsv",["id","date_utc","query","url","status","reported_hits","retrieved","limitation"],
                    [[r["id"],r["date_utc"],r["query"],r["address"],r["status"],r["count"],len(r["records"]),r["error"]] for r in results])
    shared.save_tsv(PACKET/"endpoint-results.tsv",["id","record","title","doi","first_publication_date"],
                    [[r["id"]]+rec for r in results for rec in r["records"]])
    print("queries",len(results),"retrieved",sum(r["status"]=="retrieved" for r in results),"records",sum(len(r["records"]) for r in results))
if __name__ == "__main__":
    run()
