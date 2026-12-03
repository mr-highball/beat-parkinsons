"""Reproduce a Round 2 discovery checkpoint from the repository root.

Each completed query is cached under ignored build/. The TSV exports contain query
receipts and bibliographic metadata. They do not reproduce abstracts or study text.
Run a provider independently: python <this file> pubmed|registry|epmc
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import re
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from baseline import PACKET, table

ROOT = PACKET.parents[3]
CACHE = ROOT / "build" / "round2-dec03-search"
SESSION_CUTOFF = dt.datetime(2026, 12, 3, 20, 45, tzinfo=dt.timezone.utc)
# The agreed stop applies to processes launched for this review session.
_launched = dt.datetime.now(dt.timezone.utc)
CUTOFF = SESSION_CUTOFF if _launched.date() == SESSION_CUTOFF.date() else dt.datetime.max.replace(tzinfo=dt.timezone.utc)
NCBI = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
REGISTRY = "https://clinicaltrials.gov/api/v2/studies"
EUROPE = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
COLS = ["key", "provider", "date_utc", "eligible_ids", "ingredient", "symptom", "query",
        "status", "returned", "retrieved", "ids", "url", "limitation"]

def now():
    return dt.datetime.now(dt.timezone.utc)

def load_tsv(file):
    with file.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))

def terms(values):
    return list(dict.fromkeys(v.strip() for v in values if v.strip()))

def clean(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()

def get(url, params):
    address = url + "?" + urlencode(params)
    for attempt in range(3):
        if now() >= CUTOFF:
            raise TimeoutError("session search deadline")
        try:
            req = Request(address, headers={"User-Agent": "BeatParkinsonsEvidenceReview/1.0", "Accept": "application/json"})
            with urlopen(req, timeout=32) as response:
                return json.load(response)
        except HTTPError as exc:
            if exc.code not in {429, 500, 502, 503, 504} or attempt == 2:
                raise
            time.sleep(min(20, 3 ** (attempt + 1)))
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2 + attempt)
    raise RuntimeError("Incomplete provider request")

def queries(provider):
    base = load_tsv(PACKET / "baseline.tsv")
    vocab = {r["ingredient"]: r for r in table("ingredients.tsv")}
    endpoints = {r["symptom"]: r["aliases"].split("|") for r in table("symptoms.tsv")}
    for row in load_tsv(PACKET / "exposure-terms.tsv"):
        ingredient = row["ingredient"]
        ids = [x for x in base if x["ingredient"] == ingredient]
        if not ids:
            raise ValueError(ingredient)
        exposure = terms([ingredient] + row["discovery_terms"].split("|") + vocab[ingredient]["aliases"].split("|"))
        if provider == "pubmed":
            exposure_part = " OR ".join(f'"{t}"[tiab]' for t in exposure)
            query = f'({exposure_part}) AND ("Parkinson Disease"[Mesh] OR parkinson*[tiab])'
            yield ("PM-" + ids[0]["id"], ids, query)
        elif provider == "registry":
            query = " OR ".join(f'"{t}"' for t in exposure)
            yield ("CT-" + ids[0]["id"], ids, query)
        else:
            exposure_part = " OR ".join(f'TITLE_ABS:"{t}"' for t in exposure)
            for pair in ids:
                symptom = pair["symptom"]
                suffixless = re.sub(r" (severity|frequency|impairment)$", "", symptom)
                symptom_part = " OR ".join(f'TITLE_ABS:"{t}"' for t in terms([suffixless] + endpoints[symptom]))
                query = f'({exposure_part}) AND (TITLE_ABS:parkinson* OR MESH:"Parkinson Disease") AND ({symptom_part})'
                yield ("EP-" + pair["id"], [pair], query)

def retrieve(provider, query):
    records = []
    if provider == "pubmed":
        params = {"db":"pubmed", "retmode":"json", "retmax":9999, "term":query}
        body = get(NCBI + "esearch.fcgi", params)["esearchresult"]
        if body.get("ERROR") or body.get("errorlist", {}).get("fieldsnotfound"):
            raise RuntimeError(str(body.get("errorlist",body.get("ERROR"))))
        ids = body["idlist"]
        count = int(body["count"])
        for start in range(0, len(ids), 80):
            time.sleep(0.38)
            detail = get(NCBI + "esummary.fcgi", {"db":"pubmed","retmode":"json","id":",".join(ids[start:start+80])})["result"]
            for ident in detail["uids"]:
                item = detail[ident]
                doi = next((v["value"] for v in item.get("articleids",[]) if v["idtype"] == "doi"), "")
                records.append(("PMID:"+ident, clean(item["title"]), item["pubdate"], doi))
        url = NCBI + "esearch.fcgi?" + urlencode(params)
    elif provider == "registry":
        params = {"query.cond":"Parkinson Disease", "query.intr":query, "countTotal":"true", "pageSize":100}
        url = REGISTRY + "?" + urlencode(params)
        while True:
            body = get(REGISTRY, params)
            count = int(body["totalCount"])
            for study in body["studies"]:
                p = study["protocolSection"]
                ident = p["identificationModule"]
                outcomes = p.get("outcomesModule",{}).get("primaryOutcomes",[])
                extra = json.dumps({
                    "interventions":[v.get("name","") for v in p.get("armsInterventionsModule",{}).get("interventions",[])],
                    "primary_measures":[v.get("measure","") for v in outcomes],
                    "posted_results":study.get("hasResults",False)}, ensure_ascii=False, separators=(",",":"))
                records.append((ident["nctId"], clean(ident["briefTitle"]),
                                p["statusModule"].get("studyFirstPostDateStruct",{}).get("date",""), clean(extra)))
            token = body.get("nextPageToken")
            if not token:
                break
            params["pageToken"] = token
    else:
        params = {"query":query, "format":"json", "resultType":"lite", "pageSize":1000}
        url = EUROPE + "?" + urlencode(params)
        cursor = "*"
        while True:
            body = get(EUROPE, dict(params,cursorMark=cursor))
            if "hitCount" not in body:
                raise RuntimeError(clean(body)[:200])
            count = int(body["hitCount"])
            hits = body["resultList"]["result"]
            for hit in hits:
                ident = ("PMID:" + str(hit["pmid"])) if hit.get("pmid") else hit["source"] + ":" + str(hit["id"])
                records.append((ident, clean(hit.get("title")), hit.get("firstPublicationDate",hit.get("pubYear","")),hit.get("doi","")))
            nxt = body.get("nextCursorMark")
            if len(records) >= count or not hits or not nxt or nxt == cursor:
                break
            cursor = nxt
    if len(records) != count or len(set(r[0] for r in records)) != count:
        raise ValueError(f"count={count}, returned={len(records)}, unique={len(set(r[0] for r in records))}")
    return count, records, url

def save_tsv(path, header, rows):
    tmp = path.with_suffix(".tmp")
    with tmp.open("w",encoding="utf-8",newline="") as stream:
        w = csv.writer(stream,delimiter="\t",lineterminator="\n",quoting=csv.QUOTE_NONE,quotechar=None)
        w.writerow(header)
        w.writerows(rows)
    tmp.replace(path)

def export(provider, results):
    rows, refs = [], {}
    for r in results:
        ids = [v[0] for v in r["records"]]
        rows.append([r["key"],provider,r["date"],"|".join(r["claims"]),r["ingredient"],r["symptom"],r["query"],
                     r["status"],r["count"],len(ids),"|".join(ids),r["url"],r["error"]])
        refs.update({v[0]:v for v in r["records"]})
    save_tsv(PACKET / (provider+"-queries.tsv"), COLS, rows)
    save_tsv(PACKET / (provider+"-records.tsv"),["id","title","source_date","doi_or_registry_fields"],[refs[k] for k in sorted(refs)])

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("provider", choices=["pubmed","registry","epmc"])
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()
    directory = CACHE / args.provider
    directory.mkdir(exist_ok=True,parents=True)
    results = []
    failures = 0
    for idx, (key, pairs, q) in enumerate(queries(args.provider)):
        if args.limit and idx >= args.limit:
            break
        path = directory / (key + ".json")
        r = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        if r.get("status") != "retrieved" or r.get("query") != q:
            if now() >= CUTOFF:
                break
            if failures >= 4:
                print("Four successive failures; provider paused for diagnosis.",flush=True)
                break
            r = {"key":key,"ingredient":pairs[0]["ingredient"],"symptom":pairs[0]["symptom"] if len(pairs)==1 else "all assigned",
                 "claims":[v["id"] for v in pairs],"date":now().isoformat(timespec="seconds"),"query":q,"url":"","count":"",
                 "status":"unavailable","error":"","records":[]}
            try:
                r["count"], r["records"], r["url"] = retrieve(args.provider,q)
                r["status"] = "retrieved"
                failures = 0
            except Exception as exc:
                r["error"] = clean(f"{type(exc).__name__}: {exc}")[:500]
                failures += 1
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(r,ensure_ascii=False),encoding="utf-8")
            tmp.replace(path)
            time.sleep(0.38 if args.provider == "pubmed" else 0.15)
        results.append(r)
        if idx < 2 or (idx+1) % 25 == 0 or r["status"] != "retrieved":
            export(args.provider,results)
            print(key,r["status"],r["count"],r["error"],flush=True)
    export(args.provider,results)
    print(args.provider,len(results),sum(v["status"]=="retrieved" for v in results),flush=True)

if __name__ == "__main__":
    main()
