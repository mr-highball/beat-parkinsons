"""Recompute the LF-normalized fingerprints recorded at the scientific close of the Round 3 review."""
import hashlib
import json
from datetime import datetime
from pathlib import Path

packet = Path(__file__).resolve().parents[1]
receipt = json.loads((packet / 'verification/research-close.json').read_bytes())
if datetime.fromisoformat(receipt['sealed_utc']) > datetime.fromisoformat(receipt['research_cutoff_utc'].replace('Z', '+00:00')):
    raise ValueError('Scientific seal falls after the research cutoff')

expected = {'second-reads.tsv', 'europepmc-searches.tsv', 'europepmc-hit-map.tsv', 'europepmc-records.tsv'}
for group in 'abcde':
    for name in ('dispositions', 'proposed-scorecards', 'proposed-scorecard-sources', 'proposed-assessments'):
        expected.add(f'cohorts/{group}/{name}.tsv')
if set(receipt['sha256_lf']) != expected:
    raise ValueError('Receipt does not cover the exact clinical input set')

for name in sorted(expected):
    data = (packet / name).read_bytes().replace(b'\r\n', b'\n')
    if hashlib.sha256(data).hexdigest() != receipt['sha256_lf'][name]:
        raise ValueError('Sealed scientific content differs at ' + name)
print(f"Verified {len(expected)} sealed inputs at {receipt['sealed_utc']}.")
