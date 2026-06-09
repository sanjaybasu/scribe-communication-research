"""
Per-strategy adversarial robustness. For each trust-building strategy, test the
strategy -> patient-initiated-engagement association under:
  - inbound 0-90 (proximal; vulnerable to mechanical same-episode texting)
  - inbound 30-90 (washout: durable, off-episode)
  - retain6 (days 120-210: sustained engagement, fully off-episode)
  - within-patient FIXED EFFECTS on inbound 0-90 and inbound 30-90
The aim is to separate transactional strategies (advocacy: mechanical, collapses
under washout) from relational strategies (empathy, continuity), and identify any
strategy whose positive survives washout AND within-patient confounding control.
Read-only; counts only.
"""
import sys, math, ast
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path.home()/".claude/skills/waymark-data-access/scripts"))
from wm_conn import lighthouse, query
from statsmodels.discrete.conditional_models import ConditionalLogit
OUT=Path(__file__).resolve().parent/"outputs"

def fisher(a,b,c,d):
    from scipy.stats import fisher_exact; return round(fisher_exact([[a,b],[c,d]])[1],4)
def fe(df,treat,y):
    disc=df.groupby("patient_id").filter(lambda g: g[treat].nunique()==2 and len(g)>=2)
    if disc.patient_id.nunique()<10: return f"n/a ({disc.patient_id.nunique()} disc pts)"
    try:
        m=ConditionalLogit(disc[y].values, disc[[treat]].values.astype(float), groups=disc.patient_id.values).fit(disp=0)
        return f"OR {np.exp(m.params[0]):.2f} ({np.exp(m.conf_int()[0])[0]:.2f}-{np.exp(m.conf_int()[0])[1]:.2f}) p={m.pvalues[0]:.3f} [{disc.patient_id.nunique()}pt]"
    except Exception as e: return f"fail:{str(e)[:40]}"

le=lighthouse("prod")
d=pd.read_csv(OUT/"bigN_distrust_outcomes.csv")
d["enc"]=pd.to_datetime(d.enc_date,format="mixed",errors="coerce")
d=d.dropna(subset=["enc"]).copy()
d["strat"]=d.dist_strategies.fillna("[]").map(lambda s: ast.literal_eval(s) if isinstance(s,str) and s.startswith("[") else [])
w=pd.read_csv(OUT/"bigN_robustness_windows.csv")[["note_id","inb_0_90","inb_30_90"]]
d=d.merge(w,on="note_id",how="left")

STR=["concrete_advocacy_help","empathy_emotional_attunement","relationship_continuity",
     "validate_acknowledge_experience","shared_decision_autonomy","transparency_explain_reasoning",
     "connect_to_trusted_other","reliability_followthrough","nonjudgmental_stance"]
print("="*108)
print(f"{'strategy':32s} {'n':>4s} | inbound0-90 (adv|not RD,P)      | inbound30-90 washout         | retain6 (off-episode)")
print("="*108)
for s in STR:
    d[s]=d.strat.map(lambda L:int(s in L))
    sub=d[d[s]==1]; oth=d[d[s]==0]
    if len(sub)<10: continue
    def line(y):
        ks,no=int(sub[y].sum()),len(sub); ko,nn=int(oth[y].sum()),len(oth)
        return f"{ks/no:.2f}|{ko/nn:.2f} RD{ks/no-ko/nn:+.2f},P={fisher(ks,no-ks,ko,nn-ko)}"
    print(f"{s:32s} {len(sub):4d} | {line('inb_0_90'):30s} | {line('inb_30_90'):28s} | {line('retain6')}")

print("\n"+"="*108)
print("WITHIN-PATIENT FIXED EFFECTS per strategy (strategy varies within patient)")
print(f"{'strategy':32s} | inbound 0-90                          | inbound 30-90 (washout)")
print("="*108)
for s in STR:
    if d[s].sum()<10: continue
    print(f"{s:32s} | {fe(d,s,'inb_0_90'):37s} | {fe(d,s,'inb_30_90')}")
