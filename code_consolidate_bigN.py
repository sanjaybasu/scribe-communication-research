"""
Consolidate the larger-N coded sets (full_coded + triage_coded), apply the
evidence-quote guard, and report new confirmed-case counts + the key power
question: how many advocacy-discordant distrust patients (within-patient FE).
Local only.
"""
import json
from pathlib import Path
import pandas as pd
CACHE=Path.home()/"scribe_comm_research_cache"
OUT=Path("outputs"); OUT.mkdir(exist_ok=True)

coded={}
for d in ("full_coded","triage_coded"):
    for f in (CACHE/d).glob("batch_*.json"):
        try:
            for c in json.loads(f.read_text()):
                coded.setdefault(c["note_id"], c)   # full_coded precedence (first)
        except Exception: pass
print(f"total coded notes (deduped): {len(coded)}")
flagged={n for n,c in coded.items() if c.get("is_vaccine_hesitancy") or c.get("is_provider_distrust")}
print(f"flagged (vax or distrust, pre-guard): {len(flagged)}")

# load text for flagged notes (for substring guard)
txt={}
for f in (CACHE/"full_batches").glob("batch_*.json"):
    for r in json.loads(f.read_text()):
        if r["note_id"] in flagged: txt[r["note_id"]]=r["note_text"].lower()
def supp(c):
    lc=txt.get(c["note_id"],"")
    return " ".join((q.get("field") or "").lower() for q in (c.get("evidence_quotes") or [])
                    if (q.get("quote") or "").strip().lower() in lc)
rows=[]
for n in flagged:
    c=coded[n]; f=supp(c)
    rows.append({"note_id":n,
        "is_vax":bool(c.get("is_vaccine_hesitancy")) and ("hesitan" in f or "vacc" in f or "clinician_strategies" in f),
        "is_dist":bool(c.get("is_provider_distrust")) and ("distrust" in f or "trust_building" in f),
        "vax_strategies":(c.get("vaccine") or {}).get("clinician_strategies") or [],
        "dist_strategies":(c.get("distrust") or {}).get("trust_building_strategies") or [],
        "vax":c.get("vaccine") or {}, "distrust":c.get("distrust") or {}})
df=pd.DataFrame(rows)
meta=pd.read_parquet(CACHE/"full_meta.parquet")[["note_id","patient_id","author_id","enc_date"]]
df=df.merge(meta,on="note_id",how="left")
nv,nd=int(df.is_vax.sum()),int(df.is_dist.sum())
print(f"\nCONFIRMED (quote-supported): vaccine-hesitancy={nv} (was 138) | provider-distrust={nd} (was 277)")

dist=df[df.is_dist].copy()
dist["adv"]=dist.dist_strategies.map(lambda L:int("concrete_advocacy_help" in L))
vc=dist.patient_id.value_counts()
disc=dist.groupby("patient_id").filter(lambda g: g.adv.nunique()==2 and len(g)>=2)
print(f"\nWITHIN-PATIENT FE POWER: distrust patients={dist.patient_id.nunique()} ; "
      f">=2 notes={(vc>=2).sum()} ; advocacy-DISCORDANT={disc.patient_id.nunique()} (was 19)")
from collections import Counter
print("\ndistrust trust-strategy prevalence:", dict(Counter(s for L in dist.dist_strategies for s in L).most_common(8)))
vax=df[df.is_vax].copy()
print("vaccine clinician-strategy prevalence:", dict(Counter(s for L in vax.vax_strategies for s in L).most_common(8)))

# save cohorts for outcome linkage
dist[["note_id","patient_id","author_id","enc_date","dist_strategies","adv"]].to_csv(OUT/"bigN_distrust_cohort.csv",index=False)
def vfield(d,k): return d.get(k)
vax2=vax.copy()
for k in ["vaccine_type","hesitancy_driver","in_note_outcome"]:
    vax2[k]=vax2["vax"].map(lambda d:vfield(d,k))
vax2[["note_id","patient_id","author_id","enc_date","vax_strategies","vaccine_type","hesitancy_driver","in_note_outcome"]].to_csv(OUT/"bigN_vax_cohort.csv",index=False)
print(f"\nwrote outputs/bigN_distrust_cohort.csv ({len(dist)}) + bigN_vax_cohort.csv ({len(vax)})")
