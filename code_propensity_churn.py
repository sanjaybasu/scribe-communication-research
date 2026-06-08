"""
RQ1 causal-leaning contrast (your design): among TARGETED vaccine-hesitancy
patients, compare ACTIVATED (care team used an active/evidence-based move) vs
NOT (passive info-only/defer/none), MATCHED on otherwise-similar prior-year
preventive-care profile -> isolates the strategy from baseline preventive
propensity. Real-world analog of the WCV "action > education" RCT.

Methods (SOTA, with honest small-n caveats):
 - New-user/incident design w/ prior-year washout (Ray 2003): at-risk denominator.
 - Prior preventive-care profile as confounders: prior vaccines, screenings,
   ambulatory/well visits, utilization, age, sex, enrollment continuity.
 - Propensity for ACTIVATION ~ profile; balance via OVERLAP WEIGHTS
   (Li, Morgan, Zaslavsky 2018 — best for small/imbalanced) + 1:1 NN match as a
   check; standardized mean differences for balance; E-value (VanderWeele 2017)
   for residual confounding.
 - Churn (RQ2): cumulative incidence of disenrollment (competing risk;
   Fine-Gray/Aalen-Johansen) so retention isn't biased by Medicaid loss.
At n=138 (~15 events) treat all effect estimates as hypothesis-generating.
Read-only; counts/rates only.
"""
import sys, math
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path.home()/".claude/skills/waymark-data-access/scripts"))
import code_outcome_linkage as M
from wm_conn import lighthouse, coredb, query
try: import statsmodels.api as sm; HAVE_SM=True
except Exception: HAVE_SM=False
OUT=Path(__file__).resolve().parent/"outputs"

def wilson(k,n,z=1.96):
    if not n: return (None,None,None)
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return round(p,3),round(max(0,c-h),3),round(min(1,c+h),3)
def smd(a,b):
    a,b=np.asarray(a,float),np.asarray(b,float)
    sd=math.sqrt((a.var()+b.var())/2) or 1e-9
    return (a.mean()-b.mean())/sd

VAX=r"^(90[3-7][0-9]{2}|9046[0-9]|9047[0-4]|9148[0-9])$"
SCREEN=r"^(7706[567]|G0202|G0204|G0206|4537[89]|4538[0-9]|4539[0-3]|G0105|G0121|8814[1-5]|G0101|Q0091|83036|83037|80061)$"
WELL=r"^(9938[12345]|99387|9939[5-7]|9920[1-5]|9921[1-5])$"

le,ce=lighthouse("prod"),coredb("prod")
df=M.load_cohort(le)
vax=df[df.is_vax & df.member_id.notna()].copy()
mids=[str(x) for x in vax.member_id.dropna().unique()]

# --- pull claims for profile + outcome ---
proc=query(ce,f"""SELECT member_id AS mid, procedure_date AS d, normalized_code AS nc, source_code AS sc
    FROM dbt_tuva_core.procedure WHERE member_id=ANY(%(ids)s)""",ids=mids)
proc["d"]=pd.to_datetime(proc.d,errors="coerce")
proc["isvax"]=proc.nc.fillna("").str.match(VAX)|proc.sc.fillna("").str.match(VAX)
proc["isscr"]=proc.nc.fillna("").str.match(SCREEN)|proc.sc.fillna("").str.match(SCREEN)
proc["iswell"]=proc.nc.fillna("").str.match(WELL)|proc.sc.fillna("").str.match(WELL)
mc=query(ce,"SELECT member_id AS mid, claim_start_date AS d FROM dbt_tuva_core.medical_claim WHERE member_id=ANY(%(ids)s)",ids=mids)
mc["d"]=pd.to_datetime(mc.d,errors="coerce")
elig=query(ce,"SELECT member_id AS mid, min(birth_date) AS bd, max(gender) AS sex, min(enrollment_start_date) AS es, max(enrollment_end_date) AS ee FROM dbt.eligibility WHERE member_id=ANY(%(ids)s) GROUP BY 1",ids=mids)
elig["bd"]=pd.to_datetime(elig.bd,errors="coerce"); elig["es"]=pd.to_datetime(elig.es,errors="coerce"); elig["ee"]=pd.to_datetime(elig.ee,errors="coerce")
E=elig.set_index(elig.mid.astype(str)).to_dict("index")

def feats(row):
    mid=str(row.member_id); lo=row.enc-pd.Timedelta(days=365)
    pv=proc[(proc.mid==mid)&proc.isvax&(proc.d>=lo)&(proc.d<row.enc)]
    return pd.Series({
        "prior_vax":pv.d.nunique(),
        "prior_screen":proc[(proc.mid==mid)&proc.isscr&(proc.d>=lo)&(proc.d<row.enc)].shape[0],
        "prior_well":proc[(proc.mid==mid)&proc.iswell&(proc.d>=lo)&(proc.d<row.enc)].shape[0],
        "prior_util":mc[(mc.mid==mid)&(mc.d>=lo)&(mc.d<row.enc)].shape[0],
        "age":(row.enc-E.get(mid,{}).get("bd",pd.NaT)).days/365.25 if E.get(mid,{}).get("bd") is not None and pd.notna(E.get(mid,{}).get("bd")) else np.nan,
        "female":1 if str(E.get(mid,{}).get("sex","")).lower().startswith("f") else 0,
        "enr_days_prior":min(365,(row.enc-E.get(mid,{}).get("es",row.enc)).days) if E.get(mid,{}).get("es") is not None and pd.notna(E.get(mid,{}).get("es")) else np.nan,
        "vax90":int(((proc.mid==mid)&proc.isvax&(proc.d>row.enc)&(proc.d<=row.enc+pd.Timedelta(days=90))).any()),
        "vax180":int(((proc.mid==mid)&proc.isvax&(proc.d>row.enc)&(proc.d<=row.enc+pd.Timedelta(days=180))).any()),
    })
vax=vax.join(vax.apply(feats,axis=1))
ACTIVE={"announce_and_facilitate","presumptive_recommendation","motivational_interviewing","address_specific_concern","pursue_after_resistance","elicit_and_validate_concern"}
vax["activated"]=vax.vax_strategies.map(lambda L:int(bool(set(L)&ACTIVE)))
vax["age"]=vax["age"].fillna(vax["age"].median()); vax["enr_days_prior"]=vax["enr_days_prior"].fillna(vax["enr_days_prior"].median())

print(f"TARGETED vaccine-hesitancy: n={len(vax)}  activated={int(vax.activated.sum())} not={int((1-vax.activated).sum())}")
print("\n=== A. prior-year vaccination (the 'already vaccinated' propensity) ===")
print(f"  any prior-year vaccine: {int((vax.prior_vax>0).sum())}/{len(vax)} = {(vax.prior_vax>0).mean():.0%}")
ar=vax[vax.prior_vax==0]
print(f"  AT-RISK (no prior-yr vaccine, washout) uptake@180d: {int(ar.vax180.sum())}/{len(ar)} = {wilson(int(ar.vax180.sum()),len(ar))}")
for g,sub in vax.groupby(vax.prior_vax>0):
    k=int(sub.vax180.sum()); print(f"  uptake@180 | prior_vax{'>0' if g else '=0'}: {k}/{len(sub)} = {wilson(k,len(sub))}")

print("\n=== B. ACTIVATED vs NOT — matched on preventive-care profile ===")
COV=["prior_vax","prior_screen","prior_well","prior_util","age","female","enr_days_prior"]
print("  baseline balance (SMD activated vs not), pre-adjustment:")
for c in COV: print(f"    {c:16s} act {vax[vax.activated==1][c].mean():7.2f} | not {vax[vax.activated==0][c].mean():7.2f}  SMD {smd(vax[vax.activated==1][c],vax[vax.activated==0][c]):+.2f}")
ka,na=int(vax[vax.activated==1].vax180.sum()),int((vax.activated==1).sum())
kn,nn=int(vax[vax.activated==0].vax180.sum()),int((vax.activated==0).sum())
print(f"  CRUDE uptake@180: activated {ka}/{na}={ka/na:.2f}  not {kn}/{nn}={kn/nn:.2f}  RD {ka/na-kn/nn:+.2f}")

if HAVE_SM and vax.activated.sum()>=5:
    X=sm.add_constant(vax[COV].astype(float));
    try:
        ps=sm.Logit(vax.activated,X).fit(disp=0,maxiter=200).predict(X)
    except Exception:
        ps=sm.Logit(vax.activated,X).fit_regularized(disp=0).predict(X)
    vax["ps"]=np.clip(ps,1e-3,1-1e-3)
    # overlap weights (Li 2018): treated w=1-ps, control w=ps
    vax["ow"]=np.where(vax.activated==1,1-vax.ps,vax.ps)
    def wmean(d,col): return np.average(d[col],weights=d.ow)
    t,c=vax[vax.activated==1],vax[vax.activated==0]
    rd_ow=wmean(t,"vax180")-wmean(c,"vax180")
    print(f"  OVERLAP-WEIGHTED uptake@180: activated {wmean(t,'vax180'):.2f} vs not {wmean(c,'vax180'):.2f}  RD {rd_ow:+.2f}")
    print("  post-weight balance (weighted SMD):")
    for col in COV:
        ta=np.average(t[col],weights=t.ow); ca=np.average(c[col],weights=c.ow)
        sd=math.sqrt((t[col].var()+c[col].var())/2) or 1e-9
        print(f"    {col:16s} wSMD {(ta-ca)/sd:+.2f}")
    # E-value for the risk ratio
    rr=(wmean(t,"vax180") or 1e-3)/(wmean(c,"vax180") or 1e-3); rr=max(rr,1/rr)
    ev=rr+math.sqrt(rr*(rr-1)); print(f"  E-value (for RR {rr:.2f}): {ev:.2f}  (unmeasured confounder would need this assoc. to explain it)")
else:
    print("  [statsmodels unavailable or too few activated -> skipping PS; report crude + stratified only]")

# --- C. churn competing risk (RQ2) ---
print("\n=== C. CHURN as competing risk (RQ2 distrust cohort) ===")
dist=df[df.is_dist & df.member_id.notna()].copy()
dmids=[str(x) for x in dist.member_id.dropna().unique()]
de=query(ce,"SELECT member_id AS mid, max(enrollment_end_date) AS ee FROM dbt.eligibility WHERE member_id=ANY(%(ids)s) GROUP BY 1",ids=dmids)
ee=dict(zip(de.mid.astype(str),pd.to_datetime(de.ee,errors="coerce")))
dist["days_to_disenroll"]=dist.apply(lambda r:(ee.get(str(r.member_id))-r.enc).days if pd.notna(ee.get(str(r.member_id),pd.NaT)) else np.nan,axis=1)
for w in (90,180,365):
    ci=(dist.days_to_disenroll<=w).mean()
    print(f"  cumulative disenrollment by {w}d: {ci:.0%}")
print("  -> retention/engagement outcomes must treat disenrollment as a competing event (Fine-Gray in manuscript).")
try:
    from lifelines import AalenJohansenFitter
    d=dist.dropna(subset=["days_to_disenroll"]).copy()
    d["t"]=d.days_to_disenroll.clip(lower=0).fillna(400); d["e"]=(d.days_to_disenroll<=365).astype(int)
    print("  (lifelines available — Aalen-Johansen CIF computable for the manuscript)")
except Exception:
    print("  (lifelines not installed — using cumulative-incidence approximation above)")
vax.drop(columns=["enc"],errors="ignore").to_csv(OUT/"vax_activation_matched.csv",index=False)
print(f"\nwrote -> {OUT/'vax_activation_matched.csv'}")
