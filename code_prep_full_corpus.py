"""
FULL-CORPUS prep (max-N): pull ALL published, non-deleted EncounterNotes
(2023-01 .. 2026-07, >=40 chars), no keyword filter, to catch cases the keyword
net missed. Chunked by month to bound memory. Writes:
  ~/scribe_comm_research_cache/full_batches/batch_NNNN.json  (80 notes each)
  ~/scribe_comm_research_cache/full_meta.parquet             (note_id,patient_id,enc_date,encounter_type,author_id,kw flags)
PHI in home cache only.
"""
import sys, json, re
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path.home()/".claude/skills/waymark-data-access/scripts"))
from wm_conn import lighthouse, query

CACHE=Path.home()/"scribe_comm_research_cache"
BD=CACHE/"full_batches"; BD.mkdir(parents=True, exist_ok=True)
(CACHE/"full_coded").mkdir(exist_ok=True)
BATCH=80
HTML=re.compile(r"<[^>]+>"); WS=re.compile(r"\s+")
def strip_html(t):
    if t is None or (isinstance(t,float) and pd.isna(t)): return ""
    return WS.sub(" ", HTML.sub(" ", str(t))).strip()
# keyword flags (for later stratification / comparison to original net)
VAX="(t ILIKE '%vaccin%' OR t ILIKE '%immuniz%' OR t ILIKE '%flu shot%' OR t ILIKE '%covid%' OR t ILIKE '%booster%' OR t ILIKE '%tdap%' OR t ILIKE '%pneumococc%' OR t ILIKE '%shingles%' OR t ILIKE '%rsv%')"
DIST="(t ILIKE '%trust%' OR t ILIKE '%lied%' OR t ILIKE '%experiment%' OR t ILIKE '%mistreat%' OR t ILIKE '%dismiss%' OR t ILIKE '%bad experience%' OR t ILIKE '%racist%' OR t ILIKE '%judged%' OR t ILIKE '%disrespect%')"

eng=lighthouse("prod")
months=pd.date_range("2023-01-01","2026-07-01",freq="MS")
buf=[]; meta=[]; bn=0
def flush(force=False):
    global buf,bn
    while len(buf)>=BATCH or (force and buf):
        chunk=buf[:BATCH]; buf=buf[BATCH:]
        (BD/f"batch_{bn:04d}.json").write_text(json.dumps([{"note_id":r[0],"note_text":r[1][:16000]} for r in chunk]))
        bn+=1
for i in range(len(months)-1):
    lo,hi=months[i].date(),months[i+1].date()
    df=query(eng,f"""
      WITH c AS (
        SELECT "id" AS note_id, "patientId" AS patient_id, "dateOfEncounter" AS enc_date,
               "encounterType" AS encounter_type, "createdByWaymarkerId" AS author_id,
               COALESCE(NULLIF("noteV2",''),"note") AS t
        FROM public."EncounterNote"
        WHERE "dateOfEncounter">=%(lo)s AND "dateOfEncounter"<%(hi)s
          AND "deleted" IS NOT TRUE AND "published"=true)
      SELECT note_id, patient_id, enc_date, encounter_type, author_id, t,
             ({VAX}) AS kw_vax, ({DIST}) AS kw_dist
      FROM c""", lo=lo, hi=hi)
    df["note_text"]=df["t"].map(strip_html); df=df[df["note_text"].str.len()>=40]
    for r in df.itertuples():
        buf.append((r.note_id, r.note_text))
        meta.append({"note_id":r.note_id,"patient_id":r.patient_id,"enc_date":str(r.enc_date),
                     "encounter_type":r.encounter_type,"author_id":r.author_id,
                     "kw_vax":bool(r.kw_vax),"kw_dist":bool(r.kw_dist)})
    flush()
    print(f"  {lo}: cumulative notes={len(meta)} batches={bn}", flush=True)
flush(force=True)
pd.DataFrame(meta).to_parquet(CACHE/"full_meta.parquet")
print(f"DONE. notes={len(meta)} batches={bn} -> {BD}")
