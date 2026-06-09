"""
Larger-N vaccine-hesitancy arm (secondary, claims-validated). n=127 confirmed
vaccine-hesitancy notes (broadened net). Independent outcome = vaccine procedure
code in claims within 30/90/180d post-index (coredb dbt_tuva_core.procedure).
ACTIVATED = an active/evidence-based move (vs passive info-only/defer/none).
Bayesian beta-binomial (Jeffreys) for probability-of-benefit framing, since the
arm is small and the frequentist test underpowered. Read-only; counts only.
"""
import sys, math
from pathlib import Path
import numpy as np, pandas as pd, ast
sys.path.insert(0, str(Path.home()/".claude/skills/waymark-data-access/scripts"))
from wm_conn import lighthouse, coredb, query
OUT=Path(__file__).resolve().parent/"outputs"; rng=np.random.default_rng(20260608)
VAX=r"^(90[3-7][0-9]{2}|9046[0-9]|9047[0-4]|9148[0-9])$"
def wilson(k,n,z=1.96):
    if not n: return (None,None,None)
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return round(p,3),round(max(0,c-h),3),round(min(1,c+h),3)

le,ce=lighthouse("prod"),coredb("prod")
v=pd.read_csv(OUT/"bigN_vax_cohort.csv")
v["enc"]=pd.to_datetime(v.enc_date,format="mixed",errors="coerce")
v=v.dropna(subset=["enc","patient_id"]).copy()
v["strat"]=v.vax_strategies.fillna("[]").map(lambda s: ast.literal_eval(s) if isinstance(s,str) and s.startswith("[") else [])
pids=[str(x) for x in v.patient_id.dropna().unique()]
xw=query(le,'SELECT "id" AS patient_id, "medicaidNumber" AS member_id FROM public."Patient" WHERE "id"=ANY(%(ids)s)',ids=pids)
v=v.merge(xw,on="patient_id",how="left")
v=v[v.member_id.notna()].copy()
mids=[str(x) for x in v.member_id.dropna().unique()]
print(f"vaccine arm: {len(v)} confirmed notes, linkable members {v.member_id.nunique()}")

proc=query(ce,f"""SELECT member_id AS mid, procedure_date AS d FROM dbt_tuva_core.procedure
  WHERE member_id=ANY(%(ids)s) AND (normalized_code ~ %(re)s OR source_code ~ %(re)s)""",ids=mids,re=VAX)
proc["d"]=pd.to_datetime(proc.d,errors="coerce")
maxc=query(ce,"SELECT max(procedure_date) m FROM dbt_tuva_core.procedure").iloc[0,0]
bym=proc.groupby("mid")["d"].apply(list).to_dict()
def upt(row,days):
    ds=bym.get(str(row.member_id),[])
    return int(any(row.enc < x <= row.enc+pd.Timedelta(days=days) for x in ds if pd.notna(x)))
print(f"  [claims max procedure_date = {maxc}]")
for w in (30,90,180):
    v[f"v{w}"]=v.apply(lambda r:upt(r,w),axis=1); k=int(v[f"v{w}"].sum())
    print(f"  uptake within {w}d: {k}/{len(v)} = {wilson(k,len(v))}")

ACTIVE={"announce_and_facilitate","presumptive_recommendation","motivational_interviewing",
        "address_specific_concern","pursue_after_resistance","elicit_and_validate_concern",
        "personal_recommendation_endorsement","participatory_recommendation"}
v["activated"]=v.strat.map(lambda L:int(bool(set(L)&ACTIVE)))
ka,na=int(v[v.activated==1].v180.sum()),int((v.activated==1).sum())
kn,nn=int(v[v.activated==0].v180.sum()),int((v.activated==0).sum())
print(f"\nACTIVATED {ka}/{na} vs not {kn}/{nn} (uptake@180)")
a=0.5
pa=rng.beta(ka+a,na-ka+a,200000); pn=rng.beta(kn+a,nn-kn+a,200000); rd=pa-pn; rr=pa/pn
print(f"  Bayesian P(activated>not)={(rd>0).mean():.2f} ; median RR {np.median(rr):.2f} "
      f"(95% CrI {np.percentile(rr,2.5):.2f},{np.percentile(rr,97.5):.2f}) ; P(RR>1)={(rr>1).mean():.2f} ; P(RR>1.5)={(rr>1.5).mean():.2f}")
print(f"  median RD {np.median(rd):+.3f} (95% CrI {np.percentile(rd,2.5):+.3f},{np.percentile(rd,97.5):+.3f})")
v.drop(columns=["enc","strat"]).to_csv(OUT/"bigN_vax_outcomes.csv",index=False)
print(f"\nwrote outputs/bigN_vax_outcomes.csv ({len(v)})")
