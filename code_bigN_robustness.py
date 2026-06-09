"""
Adversarial robustness for the advocacy -> patient-initiated-engagement positive.

THREAT: inbound90 = any INCOMING message in (index, +90d]. If concrete advocacy
(arranging rides, medication delivery, benefits) is itself transacted over the
message channel, those INCOMING messages are the SAME episode, not independent
re-engagement -> a mechanical (tautological) positive, not a real one.

TEST: re-estimate advocacy->inbound under washout windows that exclude the
immediate episode (days 15-90, 30-90), under a strictly-unprompted definition
(INCOMING not within 24h after an OUTGOING), and on retain6 (days 120-210, far
outside any single episode). A real effect persists off-episode; a mechanical
one collapses to the first days. Within-patient FE re-run on the off-episode and
retention outcomes. Read-only; counts only.
"""
import sys, math
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path.home()/".claude/skills/waymark-data-access/scripts"))
from wm_conn import lighthouse, query
import statsmodels.api as sm
from statsmodels.discrete.conditional_models import ConditionalLogit
OUT=Path(__file__).resolve().parent/"outputs"

def fisher(a,b,c,d):
    from scipy.stats import fisher_exact; return round(fisher_exact([[a,b],[c,d]])[1],4)
def fe(df,y):
    disc=df.groupby("patient_id").filter(lambda g: g.adv.nunique()==2 and len(g)>=2)
    try:
        m=ConditionalLogit(disc[y].values, disc[["adv"]].values.astype(float), groups=disc.patient_id.values).fit(disp=0)
        return f"OR {np.exp(m.params[0]):.2f} (95% CI {np.exp(m.conf_int()[0])[0]:.2f}-{np.exp(m.conf_int()[0])[1]:.2f}), p={m.pvalues[0]:.3f}  [{disc.patient_id.nunique()} disc pts]"
    except Exception as e: return f"FE failed: {str(e)[:80]}"

le=lighthouse("prod")
d=pd.read_csv(OUT/"bigN_distrust_outcomes.csv")          # has note_id, patient_id, adv, dist_strategies, enc_date
d["enc"]=pd.to_datetime(d.enc_date,format="mixed",errors="coerce")
d=d.dropna(subset=["enc"]).copy()
pids=[str(x) for x in d.patient_id.dropna().unique()]

msg=query(le,"""SELECT patient_id AS pid, created_at AS d, direction FROM public.messages
  WHERE patient_id=ANY(%(ids)s) AND direction IN ('INCOMING','OUTGOING')""",ids=pids)
msg["d"]=pd.to_datetime(msg.d,errors="coerce")
IN={k:sorted(v) for k,v in msg[msg.direction=='INCOMING'].groupby("pid")["d"].apply(list).to_dict().items()}
OUTG={k:sorted(v) for k,v in msg[msg.direction=='OUTGOING'].groupby("pid")["d"].apply(list).to_dict().items()}

def win(row,lo,hi):
    ds=IN.get(str(row.patient_id),[])
    a=row.enc+pd.Timedelta(days=lo); b=row.enc+pd.Timedelta(days=hi)
    return int(any(a < x <= b for x in ds if pd.notna(x)))
def unprompted(row,lo,hi):
    """INCOMING in window NOT within 24h after any OUTGOING (genuinely patient-initiated)."""
    ds=IN.get(str(row.patient_id),[]); outs=OUTG.get(str(row.patient_id),[])
    a=row.enc+pd.Timedelta(days=lo); b=row.enc+pd.Timedelta(days=hi)
    for x in ds:
        if pd.isna(x) or not (a < x <= b): continue
        prior_out=[o for o in outs if pd.notna(o) and o < x and (x-o)<=pd.Timedelta(hours=24)]
        if not prior_out: return 1
    return 0

d["inb_0_90"]=d.apply(lambda r:win(r,0,90),axis=1)
d["inb_15_90"]=d.apply(lambda r:win(r,15,90),axis=1)
d["inb_30_90"]=d.apply(lambda r:win(r,30,90),axis=1)
d["inb_unprompted_0_90"]=d.apply(lambda r:unprompted(r,0,90),axis=1)

print("="*70)
print("Advocacy vs not, across windows (tests mechanical same-episode artifact)")
print("="*70)
A=d[d.adv==1]; N=d[d.adv==0]
for y,lab in [("inb_0_90","INCOMING days 0-90 (original)"),
              ("inb_15_90","INCOMING days 15-90 (15d washout)"),
              ("inb_30_90","INCOMING days 30-90 (30d washout)"),
              ("inb_unprompted_0_90","INCOMING 0-90 NOT <=24h after OUTGOING (unprompted)"),
              ("retain6","retain6: encounter days 120-210 (far off-episode)")]:
    ka,na=int(A[y].sum()),len(A); kn,nn=int(N[y].sum()),len(N)
    print(f"  {lab:54s} adv {ka/na:.2f} vs not {kn/nn:.2f}  RD {ka/na-kn/nn:+.2f}  P={fisher(ka,na-ka,kn,nn-kn)}")

print("\n"+"="*70)
print("Within-patient FIXED EFFECTS on off-episode / retention outcomes")
print("  (a real effect persists once same-episode texting is washed out)")
print("="*70)
for y,lab in [("inb_0_90","inbound 0-90 (original)"),("inb_15_90","inbound 15-90"),
              ("inb_30_90","inbound 30-90"),("inb_unprompted_0_90","inbound unprompted 0-90"),
              ("retain6","retain6 (days 120-210)")]:
    print(f"  {lab:26s} {fe(d,y)}")

d[["note_id","patient_id","adv","inb_0_90","inb_15_90","inb_30_90","inb_unprompted_0_90","retain6"]].to_csv(OUT/"bigN_robustness_windows.csv",index=False)
print(f"\nwrote outputs/bigN_robustness_windows.csv")
