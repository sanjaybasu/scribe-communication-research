"""
Prep step for the workflow-based coding path (no API key needed; coding is done
by harness subagents). Pulls ALL candidate EncounterNotes (vaccine-mention UNION
distrust-signal -> maximize recall; the LLM separates true hesitancy/distrust
from routine mentions), strips HTML, and writes:
  ~/scribe_comm_research_cache/batches/batch_NNN.json   (note_id + note_text)
  ~/scribe_comm_research_cache/meta.parquet             (structured fields for join)
PHI stays in the home cache dir, outside any git repo.
"""
import sys, json, re, math
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path.home() / ".claude/skills/waymark-data-access/scripts"))
from wm_conn import lighthouse, query

CACHE = Path.home() / "scribe_comm_research_cache"
BATCHES = CACHE / "batches"; BATCHES.mkdir(parents=True, exist_ok=True)
(CACHE / "coded").mkdir(exist_ok=True)
BATCH_SIZE = 30

HTML = re.compile(r"<[^>]+>"); WS = re.compile(r"\s+")
def strip_html(t):
    if t is None or (isinstance(t, float) and pd.isna(t)): return ""
    return WS.sub(" ", HTML.sub(" ", str(t))).strip()

VAX = ("(t ILIKE '%vaccin%' OR t ILIKE '%immuniz%' OR t ILIKE '%flu shot%' OR t ILIKE '%covid%' "
       "OR t ILIKE '%booster%' OR t ILIKE '%tdap%' OR t ILIKE '%pneumococc%' OR t ILIKE '%shingles%' OR t ILIKE '%rsv%')")
DIST = ("(t ILIKE '%don%t trust%' OR t ILIKE '%doesn%t trust%' OR t ILIKE '%trust issue%' OR t ILIKE '%bad experience%' "
        "OR t ILIKE '%they don%t care%' OR t ILIKE '%lied%' OR t ILIKE '%experiment%' OR t ILIKE '%won%t listen%' "
        "OR t ILIKE '%mistreat%' OR t ILIKE '%treated me%' OR t ILIKE '%judged%' OR t ILIKE '%disrespect%' "
        "OR t ILIKE '%gave up on%' OR t ILIKE '%racist%' OR t ILIKE '%dismiss%')")
HES = ("(t ILIKE '%hesitan%' OR t ILIKE '%refus%' OR t ILIKE '%declin%' OR t ILIKE '%don%t want%' OR t ILIKE '%doesn%t want%' "
       "OR t ILIKE '%not safe%' OR t ILIKE '%side effect%' OR t ILIKE '%worried%' OR t ILIKE '%scared%' OR t ILIKE '%microchip%' "
       "OR t ILIKE '%against vaccin%' OR t ILIKE '%not interested%' OR t ILIKE '%no thank%' OR t ILIKE '%anti-vax%' "
       "OR t ILIKE '%natural immunity%' OR t ILIKE '%unsure%' OR t ILIKE '%rather not%')")

eng = lighthouse("prod")
print("pulling candidates ...", flush=True)
df = query(eng, f"""
  WITH c AS (
    SELECT "id" AS note_id, "updatedAt" AS updated_at, "patientId" AS patient_id,
           "dateOfEncounter"::date AS enc_date, "encounterType"::text AS encounter_type,
           "metWith" AS met_with, "providerCbo" AS provider_cbo, "contactType"::text AS contact_type,
           "createdByWaymarkerId" AS author_id, COALESCE(NULLIF("noteV2",''),"note") AS t
    FROM public."EncounterNote"
    WHERE "dateOfEncounter" >= '2023-01-01' AND "dateOfEncounter" < '2026-06-07'
      AND "deleted" IS NOT TRUE AND "published" = true)
  SELECT note_id, updated_at, patient_id, enc_date, encounter_type, met_with, provider_cbo,
         contact_type, author_id, t AS note_html,
         (({VAX}) AND ({HES})) AS kw_vax_hesitancy, ({VAX}) AS kw_vax_mention, ({DIST}) AS kw_distrust
  FROM c WHERE ({VAX}) OR ({DIST})
""")
df["note_text"] = df["note_html"].map(strip_html)
df = df[df["note_text"].str.len() >= 40].reset_index(drop=True)
print(f"candidates={len(df)}  vax_mention={int(df.kw_vax_mention.sum())} "
      f"vax_hesitancy_kw={int(df.kw_vax_hesitancy.sum())} distrust_kw={int(df.kw_distrust.sum())}")

# save metadata for the join step (no note text)
df.drop(columns=["note_html", "note_text"]).to_parquet(CACHE / "meta.parquet")

# write batches
n_batches = math.ceil(len(df) / BATCH_SIZE)
for b in range(n_batches):
    chunk = df.iloc[b*BATCH_SIZE:(b+1)*BATCH_SIZE]
    recs = [{"note_id": r.note_id, "note_text": r.note_text[:16000]} for _, r in chunk.iterrows()]
    (BATCHES / f"batch_{b:03d}.json").write_text(json.dumps(recs))
print(f"wrote {n_batches} batches of <= {BATCH_SIZE} -> {BATCHES}")
