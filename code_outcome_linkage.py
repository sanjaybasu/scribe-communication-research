"""
Claims-based + lighthouse-based outcome linkage to break the same-note tautology.

VERIFIED CROSSWALK (2026-06-07): lighthouse EncounterNote.patientId
  -> lighthouse Patient.medicaidNumber  (100% of cohort have one)
  -> coredb dbt_tuva_core.procedure.member_id (93% match) / dbt.eligibility.member_id (97%).
Direct id joins (person_id/member_id == patientId) were 0% — different id spaces.

Independent outcomes, measured AFTER the index encounter:
  RQ1 vaccine uptake (CLAIMS): vaccine administration CPT in procedure within
      30/90/180d post-index (independent of the note's coded outcome).
  RQ2 re-engagement (LIGHTHOUSE): >=1 subsequent published EncounterNote within
      90/180d (independent of the index note's self-coded engagement signal).

Caveats: claims lag (recent encounters right-censored -> we report max claim date
and an enrollment-restricted denominator); vaccines outside the claims footprint
(mass clinics/some pharmacies) are missed -> biases toward null; small vaccine arm.
Read-only; no PHI to logs (rates/counts only).
"""
import sys, json, math
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path.home() / ".claude/skills/waymark-data-access/scripts"))
from wm_conn import lighthouse, coredb, query

CACHE = Path.home() / "scribe_comm_research_cache"
OUT = Path(__file__).resolve().parent / "outputs"; OUT.mkdir(exist_ok=True)
# first-pass vaccine code set (CPT): 903xx COVID, 906xx-907xx products, 9046x-9047x admin, 9148x COVID product
VAX_RE = r"^(90[3-7][0-9]{2}|9046[0-9]|9047[0-4]|9148[0-9])$"

def wilson(k, n, z=1.96):
    if not n: return (None, None, None)
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return round(p,3), round(max(0,c-h),3), round(min(1,c+h),3)

def load_cohort(le):
    txt={}
    for f in (CACHE/"batches").glob("batch_*.json"):
        for r in json.loads(f.read_text()): txt[r["note_id"]]=r["note_text"].lower()
    coded={}
    for f in (CACHE/"coded").glob("batch_*.json"):
        for c in json.loads(f.read_text()): coded[c["note_id"]]=c
    def supp(c):
        lc=txt.get(c["note_id"],"")
        return " ".join((q.get("field") or "").lower() for q in (c.get("evidence_quotes") or [])
                        if (q.get("quote") or "").strip().lower() in lc)
    rows=[]
    for nid,c in coded.items():
        f=supp(c)
        rows.append({"note_id":nid,
            "is_vax":bool(c.get("is_vaccine_hesitancy")) and ("hesitan" in f or "vacc" in f or "clinician_strategies" in f),
            "is_dist":bool(c.get("is_provider_distrust")) and ("distrust" in f or "trust_building" in f),
            "vax_strategies":(c.get("vaccine") or {}).get("clinician_strategies") or [],
            "dist_strategies":(c.get("distrust") or {}).get("trust_building_strategies") or []})
    df=pd.DataFrame(rows)
    meta=pd.read_parquet(CACHE/"meta.parquet")[["note_id","patient_id","enc_date"]]
    df=df.merge(meta,on="note_id",how="left")
    # crosswalk: patient_id -> medicaidNumber
    pids=[str(x) for x in df.patient_id.dropna().unique()]
    xw=query(le,'SELECT "id" AS patient_id, "medicaidNumber" AS member_id FROM public."Patient" WHERE "id"=ANY(%(ids)s)',ids=pids)
    df=df.merge(xw,on="patient_id",how="left")
    df["enc"]=pd.to_datetime(df.enc_date,errors="coerce")
    return df

def main():
    le, ce = lighthouse("prod"), coredb("prod")
    df=load_cohort(le)
    vax=df[df.is_vax & df.member_id.notna()].copy()
    dist=df[df.is_dist & df.member_id.notna()].copy()
    print(f"cohort: vax_confirmed={int(df.is_vax.sum())} (linkable {len(vax)}), "
          f"distrust_confirmed={int(df.is_dist.sum())} (linkable {len(dist)})")

    # ---- RQ1 vaccine uptake (claims) ----
    mids=[str(x) for x in vax.member_id.dropna().unique()]
    proc=query(ce,f"""SELECT member_id AS mid, procedure_date FROM dbt_tuva_core.procedure
        WHERE member_id=ANY(%(ids)s) AND (normalized_code ~ %(re)s OR source_code ~ %(re)s)""",ids=mids,re=VAX_RE)
    proc["procedure_date"]=pd.to_datetime(proc.procedure_date,errors="coerce")
    maxclaim=query(ce,"SELECT max(procedure_date) m FROM dbt_tuva_core.procedure").iloc[0,0]
    print(f"  [claims max procedure_date = {maxclaim} -> encounters after this minus window are right-censored]")
    bym=proc.groupby("mid")["procedure_date"].apply(list).to_dict()
    def upt(row,days):
        ds=bym.get(str(row.member_id),[])
        return int(any(row.enc < d <= row.enc+pd.Timedelta(days=days) for d in ds if pd.notna(d)))
    # enrollment spans for an observable denominator
    elig=query(ce,"SELECT member_id AS mid, max(enrollment_end_date) AS enr_end FROM dbt.eligibility WHERE member_id=ANY(%(ids)s) GROUP BY 1",ids=mids)
    enr=dict(zip(elig.mid.astype(str),pd.to_datetime(elig.enr_end,errors="coerce")))
    print("\n=== RQ1 VACCINE UPTAKE (claims, post-index) ===")
    for w in (30,90,180):
        vax[f"v{w}"]=vax.apply(lambda r:upt(r,w),axis=1)
        k=int(vax[f"v{w}"].sum()); print(f"  within {w}d (all linkable): {k}/{len(vax)} = {wilson(k,len(vax))}")
    # enrollment-restricted @90d (member observably enrolled through index+90)
    obs=vax[vax.apply(lambda r: pd.notna(enr.get(str(r.member_id))) and enr[str(r.member_id)]>=r.enc+pd.Timedelta(days=90),axis=1)]
    if len(obs): k=int(obs["v90"].sum()); print(f"  within 90d (enrolled >=90d post-index, n={len(obs)}): {k}/{len(obs)} = {wilson(k,len(obs))}")
    print("  uptake@90d by clinician strategy (n>=3):")
    for s in sorted({x for L in vax.vax_strategies for x in L}):
        sub=vax[vax.vax_strategies.map(lambda L:s in L)]
        if len(sub)>=3: k=int(sub["v90"].sum()); print(f"    {s:32s} {k}/{len(sub)} = {wilson(k,len(sub))}")

    # ---- RQ2 re-engagement (lighthouse, independent) ----
    pids=[str(x) for x in dist.patient_id.dropna().unique()]
    sub=query(le,'SELECT "patientId" AS pid, "dateOfEncounter" AS d FROM public."EncounterNote" WHERE "patientId"=ANY(%(ids)s) AND "published"=true AND "deleted" IS NOT TRUE',ids=pids)
    sub["d"]=pd.to_datetime(sub.d,errors="coerce")
    byp=sub.groupby("pid")["d"].apply(list).to_dict()
    def reeng(row,days):
        ds=byp.get(str(row.patient_id),[])
        return int(any(row.enc < d <= row.enc+pd.Timedelta(days=days) for d in ds if pd.notna(d)))
    print("\n=== RQ2 RE-ENGAGEMENT (lighthouse subsequent encounter, independent of note) ===")
    for w in (90,180):
        dist[f"r{w}"]=dist.apply(lambda r:reeng(r,w),axis=1)
        k=int(dist[f"r{w}"].sum()); print(f"  >=1 subsequent encounter within {w}d: {k}/{len(dist)} = {wilson(k,len(dist))}")
    print("  re-engagement@90d by trust strategy (THE tautology-free test, n>=5):")
    base=int(dist["r90"].sum())/len(dist)
    for s in sorted({x for L in dist.dist_strategies for x in L}):
        sb=dist[dist.dist_strategies.map(lambda L:s in L)]
        if len(sb)>=5:
            k=int(sb["r90"].sum()); p,lo,hi=wilson(k,len(sb))
            ab=dist[dist.dist_strategies.map(lambda L:s not in L)]; pa=ab["r90"].mean()
            print(f"    {s:34s} {k}/{len(sb)} = {p} [{lo},{hi}]  (absent {pa:.2f}, RD {p-pa:+.2f})")
    print(f"  base re-engagement@90d = {base:.2f}")
    vax.drop(columns=["enc"]).to_csv(OUT/"vax_uptake_linked.csv",index=False)
    dist.drop(columns=["enc"]).to_csv(OUT/"distrust_reengagement_linked.csv",index=False)
    print(f"\nwrote -> {OUT}")

if __name__=="__main__":
    main()
