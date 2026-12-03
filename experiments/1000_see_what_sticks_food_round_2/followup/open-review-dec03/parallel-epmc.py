"""Resume the Europe PMC pass concurrently and emit the same discovery tables as search.py.

Use this from the repository root when the sequential pass is paused. The initial
completed queries in build/ are reused. Max four active provider requests.
"""
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import time
from search import CACHE, CUTOFF, clean, export, now, queries, retrieve

def run_one(item):
    key, pairs, query = item
    path = CACHE / "epmc" / (key + ".json")
    if path.exists():
        r = json.loads(path.read_text(encoding="utf-8"))
        if r.get("status") == "retrieved" and r.get("query") == query:
            return r
    if now() >= CUTOFF:
        return None
    r = {"key":key, "query":query, "date":now().isoformat(timespec="seconds"),
         "ingredient":pairs[0]["ingredient"],"symptom":pairs[0]["symptom"],"claims":[pairs[0]["id"]],
         "status":"unavailable","error":"","records":[],"count":"","url":""}
    try:
        r["count"], r["records"], r["url"] = retrieve("epmc",query)
        r["status"] = "retrieved"
    except Exception as exc:
        r["error"] = clean(str(exc))[:500]
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(r,ensure_ascii=False),encoding="utf-8")
    tmp.replace(path)
    time.sleep(0.8)
    return r

def main():
    (CACHE/"epmc").mkdir(parents=True, exist_ok=True)
    by_key = {}
    work = list(queries("epmc"))
    with ThreadPoolExecutor(max_workers=4) as workers:
        for offset in range(0,len(work),32):
            if now() >= CUTOFF: break
            block = [workers.submit(run_one, item) for item in work[offset:offset+32]]
            for job in as_completed(block):
                r = job.result()
                if r is not None: by_key[r["key"]] = r
            export("epmc",[by_key[k] for k in sorted(by_key)])
            print("receipts",len(by_key),"of",len(work),flush=True)
            if block and all(j.result() and j.result()["status"]=="unavailable" for j in block):
                print("Provider unavailable for a full block; stopping.",flush=True)
                break

if __name__=="__main__":
    main()
