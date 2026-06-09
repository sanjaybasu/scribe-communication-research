"""
Larger-N (broadened-net) re-analysis of the provider-distrust arm.

Distrust cohort grew 277 -> 1,035 confirmed cases (700 patients); advocacy-
discordant patients for the within-patient fixed-effects test grew 19 -> 91, so
the FE test (the cleanest confounding-robust contrast) is now powered.

Independent, patient-driven outcomes (ascertained outside the index note):
  inbound90  : >=1 INCOMING (patient->team) message within 90d post-index
               (lighthouse public.messages.direction='INCOMING')
  retain6    : any subsequent published EncounterNote on days 120-210 post-index
  disenroll180: Medicaid enrollment_end_date <= index+180d (coredb dbt.eligibility)

Confounding-robust estimators for advocacy -> inbound90:
  (1) within-patient conditional logit (removes time-invariant patient confounding)
  (2) clinician-preference 2SLS IV (leave-one-out staff advocacy rate)
  (3) overlap-weighted ATT (Li 2018) on prior-year claims/eligibility covariates
  (4) Bayesian beta-binomial (Jeffreys) for probability-of-benefit framing
Verifies the inbound90 reconstruction against the prior n=277 CSV first.
Read-only; counts/rates only to logs.
"""
import sys, math, json
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path.home()/".claude/skills/waymark-data-access/scripts"))
from wm_conn import lighthouse, coredb, query
OUT=Path(__file__).resolve().parent/"outputs"
rng=np.random.default_rng(20260608)

def wilson(k,n,z=1.96):
    if not n: return (None,None,None)
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return round(p,3),round(max(0,c-h),3),round(min(1,c+h),3)
def fisher(a,b,c,d):
    try:
        from scipy.stats import fisher_exact; return round(fisher_exact([[a,b],[c,d]])[1],4)
    except Exception: return None
def smd(a,b):
    a,b=np.asarray(a,float),np.asarray(b,float)
    sd=math.sqrt((a.var()+b.var())/2) or 1e-9
    return (a.mean()-b.mean())/sd

le,ce=lighthouse("prod"),coredb("prod")
d=pd.read_csv(OUT/"bigN_distrust_cohort.csv")
d["enc"]=pd.to_datetime(d.enc_date,format="mixed",errors="coerce")
d=d.dropna(subset=["enc","patient_id"]).copy()
d["dist_strategies"]=d.dist_strategies.fillna("[]")
import ast
d["strat"]=d.dist_strategies.map(lambda s: ast.literal_eval(s) if isinstance(s,str) and s.startswith("[") else [])
d["adv"]=d.strat.map(lambda L:int("concrete_advocacy_help" in L))
pids=[str(x) for x in d.patient_id.dropna().unique()]
print(f"distrust cohort: {len(d)} notes, {len(pids)} patients, advocacy notes {int(d.adv.sum())}")

# ---- inbound90 (patient-initiated INCOMING messages) ----
msg=query(le,"""SELECT patient_id AS pid, created_at AS d FROM public.messages
  WHERE patient_id=ANY(%(ids)s) AND direction='INCOMING'""",ids=pids)
msg["d"]=pd.to_datetime(msg.d,errors="coerce")
inb=msg.groupby("pid")["d"].apply(list).to_dict()
def inbound(row,days):
    ds=inb.get(str(row.patient_id),[])
    return int(any(row.enc < x <= row.enc+pd.Timedelta(days=days) for x in ds if pd.notna(x)))
d["inbound90"]=d.apply(lambda r:inbound(r,90),axis=1)

# ---- retain6 (subsequent encounter days 120-210) ----
enc=query(le,'SELECT "patientId" AS pid, "dateOfEncounter" AS d FROM public."EncounterNote" WHERE "patientId"=ANY(%(ids)s) AND "published"=true AND "deleted" IS NOT TRUE',ids=pids)
enc["d"]=pd.to_datetime(enc.d,errors="coerce")
ebyp=enc.groupby("pid")["d"].apply(list).to_dict()
def retain(row):
    ds=ebyp.get(str(row.patient_id),[])
    return int(any(row.enc+pd.Timedelta(days=120) <= x <= row.enc+pd.Timedelta(days=210) for x in ds if pd.notna(x)))
d["retain6"]=d.apply(retain,axis=1)

# ---- crosswalk + disenroll180 ----
xw=query(le,'SELECT "id" AS patient_id, "medicaidNumber" AS member_id FROM public."Patient" WHERE "id"=ANY(%(ids)s)',ids=pids)
d=d.merge(xw,on="patient_id",how="left")
mids=[str(x) for x in d.member_id.dropna().unique()]
elig=query(ce,"SELECT member_id AS mid, max(enrollment_end_date) AS ee, min(birth_date) AS bd, max(gender) AS sex, min(enrollment_start_date) AS es FROM dbt.eligibility WHERE member_id=ANY(%(ids)s) GROUP BY 1",ids=mids)
for c_ in ["ee","bd","es"]: elig[c_]=pd.to_datetime(elig[c_],errors="coerce")
E=elig.set_index(elig.mid.astype(str)).to_dict("index")
def disenroll(row):
    e=E.get(str(row.member_id),{}); ee=e.get("ee")
    if ee is None or pd.isna(ee): return np.nan
    return int(ee <= row.enc+pd.Timedelta(days=180))
d["disenroll180"]=d.apply(disenroll,axis=1)

# ---- VERIFY inbound90 reconstruction vs prior n=277 CSV ----
print("\n--- verification vs prior n=277 distrust_independent_outcomes.csv ---")
try:
    old=pd.read_csv(OUT/"distrust_independent_outcomes.csv")[["note_id","inbound90"]].rename(columns={"inbound90":"old_inb"})
    chk=d[["note_id","inbound90"]].merge(old,on="note_id",how="inner")
    agree=(chk.inbound90==chk.old_inb).mean() if len(chk) else float("nan")
    print(f"  overlap notes={len(chk)} ; inbound90 agreement with prior file = {agree:.1%} "
          f"(prior base {old.old_inb.mean():.2f}, new base {chk.inbound90.mean():.2f})")
except Exception as e:
    print("  (could not verify:", str(e)[:90],")")

# ---- base rates ----
print("\n=== DISTRUST independent outcomes (n=%d) ===" % len(d))
for v in ["inbound90","retain6"]:
    k=int(d[v].sum()); print(f"  {v}: {k}/{len(d)} = {wilson(k,len(d))}")
dd=d.dropna(subset=["disenroll180"])
k=int(dd.disenroll180.sum()); print(f"  disenroll180: {k}/{len(dd)} = {wilson(k,len(dd))}")

print("\n=== strategy -> inbound90 (Fisher; n>=10) ===  base {:.2f}".format(d.inbound90.mean()))
allstr=sorted({s for L in d.strat for s in L})
for s in allstr:
    sub=d[d.strat.map(lambda L:s in L)]; oth=d[d.strat.map(lambda L:s not in L)]
    if len(sub)>=10:
        ks,no=int(sub.inbound90.sum()),len(sub); ko,nn=int(oth.inbound90.sum()),len(oth)
        p,lo,hi=wilson(ks,no)
        print(f"  {s:34s} {ks}/{no}={p} [{lo},{hi}] vs absent {ko/nn:.2f}  RD {p-ko/nn:+.2f}  Fisher P={fisher(ks,no-ks,ko,nn-ko)}")

# ============ CONFOUNDING-ROBUST: advocacy -> inbound90 ============
d2=d.dropna(subset=["author_id"]).copy()
print("\n"+"="*64+"\n(1) WITHIN-PATIENT FIXED EFFECTS (conditional logit) — now powered\n"+"="*64)
disc=d2.groupby("patient_id").filter(lambda g: g.adv.nunique()==2 and len(g)>=2)
print(f"  discordant patients: {disc.patient_id.nunique()} ; encounters: {len(disc)}")
try:
    from statsmodels.discrete.conditional_models import ConditionalLogit
    m=ConditionalLogit(disc.inbound90.values, disc[["adv"]].values.astype(float), groups=disc.patient_id.values).fit(disp=0)
    or_=np.exp(m.params[0]); ci=np.exp(m.conf_int()[0])
    print(f"  within-patient OR(advocacy->inbound90) = {or_:.2f}  (95% CI {ci[0]:.2f}-{ci[1]:.2f}), p={m.pvalues[0]:.3f}")
except Exception as e:
    print("  conditional logit failed:", str(e)[:140])

print("\n"+"="*64+"\n(2) CLINICIAN-PREFERENCE IV (2SLS)\n"+"="*64)
import statsmodels.api as sm
cnt=d2.groupby("author_id")["adv"].transform("count"); ssum=d2.groupby("author_id")["adv"].transform("sum")
d2["staff_loo"]=(ssum-d2.adv)/(cnt-1)
iv=d2[cnt>=2].dropna(subset=["staff_loo","inbound90","adv"]).copy()
X1=sm.add_constant(iv[["staff_loo"]]); fs=sm.OLS(iv.adv,X1).fit()
print(f"  notes usable: {len(iv)} (staff {iv.author_id.nunique()}); first-stage F={fs.fvalue:.1f}")
iv["adv_hat"]=fs.predict(X1)
ss=sm.OLS(iv.inbound90,sm.add_constant(iv[["adv_hat"]])).fit()
b=ss.params["adv_hat"]; lo,hi=ss.conf_int().loc["adv_hat"]
nv=sm.OLS(iv.inbound90,sm.add_constant(iv[["adv"]])).fit()
print(f"  2SLS advocacy->inbound90 RD = {b:+.2f} (95% CI {lo:+.2f},{hi:+.2f}) ; naive OLS {nv.params['adv']:+.2f}")

print("\n"+"="*64+"\n(3) OVERLAP-WEIGHTED ATT (Li 2018) on prior-year covariates\n"+"="*64)
mc=query(ce,"SELECT member_id AS mid, claim_start_date AS d FROM dbt_tuva_core.medical_claim WHERE member_id=ANY(%(ids)s)",ids=mids)
mc["d"]=pd.to_datetime(mc.d,errors="coerce")
mcby=mc.groupby("mid")["d"].apply(list).to_dict()
def cov(row):
    mid=str(row.member_id); e=E.get(mid,{}); lo=row.enc-pd.Timedelta(days=365)
    util=sum(1 for x in mcby.get(mid,[]) if pd.notna(x) and lo<=x<row.enc)
    bd=e.get("bd"); es=e.get("es")
    age=(row.enc-bd).days/365.25 if bd is not None and pd.notna(bd) else np.nan
    enrd=min(365,(row.enc-es).days) if es is not None and pd.notna(es) else np.nan
    fem=1 if str(e.get("sex","")).lower().startswith("f") else 0
    return pd.Series({"prior_util":util,"age":age,"female":fem,"enr_days_prior":enrd})
dm=d2[d2.member_id.notna()].copy()
dm=dm.join(dm.apply(cov,axis=1))
COV=["prior_util","age","female","enr_days_prior"]
for c_ in ["age","enr_days_prior","prior_util"]: dm[c_]=dm[c_].fillna(dm[c_].median())
print(f"  linkable members for PS: {len(dm)} ; advocacy {int(dm.adv.sum())} vs {int((1-dm.adv).sum())}")
print("  pre-adjust SMD (advocacy vs not):")
for c_ in COV: print(f"    {c_:16s} SMD {smd(dm[dm.adv==1][c_],dm[dm.adv==0][c_]):+.2f}")
X=sm.add_constant(dm[COV].astype(float))
try: ps=sm.Logit(dm.adv,X).fit(disp=0,maxiter=300).predict(X)
except Exception: ps=sm.Logit(dm.adv,X).fit_regularized(disp=0).predict(X)
dm["ps"]=np.clip(ps,1e-3,1-1e-3); dm["ow"]=np.where(dm.adv==1,1-dm.ps,dm.ps)
t,c=dm[dm.adv==1],dm[dm.adv==0]
wt=np.average(t.inbound90,weights=t.ow); wc=np.average(c.inbound90,weights=c.ow)
print(f"  OVERLAP-WEIGHTED inbound90: advocacy {wt:.2f} vs not {wc:.2f}  RD {wt-wc:+.2f}")
print("  post-weight wSMD:")
for c_ in COV:
    ta=np.average(t[c_],weights=t.ow); ca=np.average(c[c_],weights=c.ow)
    sd=math.sqrt((t[c_].var()+c[c_].var())/2) or 1e-9
    print(f"    {c_:16s} wSMD {(ta-ca)/sd:+.2f}")
rr=(wt or 1e-3)/(wc or 1e-3); rr=max(rr,1/rr); ev=rr+math.sqrt(rr*(rr-1))
print(f"  E-value (RR {rr:.2f}) = {ev:.2f}")

print("\n"+"="*64+"\n(4) BAYESIAN advocacy -> inbound90\n"+"="*64)
A=d2[d2.adv==1]; N=d2[d2.adv==0]; a=0.5
pA=rng.beta(int(A.inbound90.sum())+a,len(A)-int(A.inbound90.sum())+a,200000)
pN=rng.beta(int(N.inbound90.sum())+a,len(N)-int(N.inbound90.sum())+a,200000)
rd=pA-pN; rr_=pA/pN
print(f"  advocacy {int(A.inbound90.sum())}/{len(A)} vs none {int(N.inbound90.sum())}/{len(N)}")
print(f"  P(advocacy>none)={(rd>0).mean():.2f} ; median RD {np.median(rd):+.3f} (95% CrI {np.percentile(rd,2.5):+.3f},{np.percentile(rd,97.5):+.3f})")
print(f"  median RR {np.median(rr_):.2f} ; P(RR>1)={(rr_>1).mean():.2f}")

d.drop(columns=["enc","strat"]).to_csv(OUT/"bigN_distrust_outcomes.csv",index=False)
dm.drop(columns=["enc","strat"],errors="ignore").to_csv(OUT/"bigN_distrust_ps.csv",index=False)
print(f"\nwrote outputs/bigN_distrust_outcomes.csv ({len(d)}) + bigN_distrust_ps.csv ({len(dm)})")
