"""
Two-stage triage: select a BROADENED-net candidate set from the full corpus
(wider than the original keyword net -> gains sample size) but a small fraction
of 244k (-> light on rate limits). Reuse already-coded full_coded/ batches;
only the not-yet-coded candidates go to triage_batches/ for coding.
"""
import json, re
from pathlib import Path
CACHE=Path.home()/"scribe_comm_research_cache"
FB=CACHE/"full_batches"; FC=CACHE/"full_coded"
TB=CACHE/"triage_batches"; TB.mkdir(exist_ok=True); (CACHE/"triage_coded").mkdir(exist_ok=True)
BATCH=80

# broadened lexicon (case-insensitive substring)
VAX=r"(vaccin|immuniz| vax|flu shot|covid|booster|tdap|pneumococc|shingles|rsv|mmr|hpv|hep b|hepb|varicella|well[ -]?child|wcc|anti[ -]?vax)"
HES=r"(hesitan|reluctan|not interested|no thank|side effect|microchip|against vaccin|natural immunity|refus|declin|don.t want|doesn.t want|not safe)"
DIST=r"(trust|lied|experiment|mistreat|dismiss|bad experience|racist|judged|disrespect|skeptic|suspicious|won.t listen|doesn.t listen|gave up on|second opinion|don.t believe|not comfortable|uncomfortable)"
rx=re.compile(VAX+"|"+HES+"|"+DIST, re.I)

coded_ids=set()
for f in FC.glob("batch_*.json"):
    try:
        for c in json.loads(f.read_text()): coded_ids.add(c["note_id"])
    except Exception: pass
print(f"already-coded notes available for reuse: {len(coded_ids)}")

cand=[]   # (note_id, text)
for f in sorted(FB.glob("batch_*.json")):
    for r in json.loads(f.read_text()):
        if rx.search(r["note_text"]): cand.append((r["note_id"], r["note_text"]))
cand_ids=set(n for n,_ in cand)
print(f"broadened-net candidates: {len(cand)} (of 244,207 = {100*len(cand)/244207:.1f}% of corpus)")
(CACHE/"triage_candidate_ids.json").write_text(json.dumps(sorted(cand_ids)))

to_code=[(n,t) for n,t in cand if n not in coded_ids]
print(f"candidates already coded (reused from full_coded): {len(cand)-len(to_code)}")
print(f"candidates to code now (triage_batches): {len(to_code)}  -> {(-(-len(to_code)//BATCH))} batches")

for f in TB.glob("batch_*.json"): f.unlink()
import math
for b in range(math.ceil(len(to_code)/BATCH)):
    chunk=to_code[b*BATCH:(b+1)*BATCH]
    (TB/f"batch_{b:04d}.json").write_text(json.dumps([{"note_id":n,"note_text":t[:16000]} for n,t in chunk]))
print(f"wrote {math.ceil(len(to_code)/BATCH)} triage batches -> {TB}")
