"""
Score the human IRR once Coder_A/B/C.xlsx are returned to
~/scribe_comm_research_cache/human_irr/. Computes:
  - Fleiss' kappa (3 raters) for presence (is_vaccine_hesitancy, is_provider_distrust)
  - Fleiss' kappa per strategy (binary present/absent), among notes any coder flagged the parent
  - Categorical Fleiss kappa for driver/target/root/outcome/engagement (parent-positive notes)
  - Majority-vote reference standard (>=2 of 3) for every field -> gold_standard.csv
  - Human-consensus vs LLM (Cohen kappa) on presence + strategies, using master_key.csv
Outputs: outputs/reliability_human.csv, human_irr/gold_standard.csv
Run: python code_human_irr_score.py
"""
import math
from pathlib import Path
from collections import Counter
import numpy as np, pandas as pd
CACHE=Path.home()/"scribe_comm_research_cache"; HIR=CACHE/"human_irr"
OUT=Path(__file__).resolve().parent/"outputs"; OUT.mkdir(exist_ok=True)

VSTR=["presumptive_recommendation","participatory_recommendation","motivational_interviewing","announce_and_facilitate","address_specific_concern","information_education_only","personal_recommendation_endorsement","pursue_after_resistance","respect_defer_followup","elicit_and_validate_concern"]
TSTR=["validate_acknowledge_experience","nonjudgmental_stance","transparency_explain_reasoning","empathy_emotional_attunement","relationship_continuity","chw_peer_relationship","concrete_advocacy_help","shared_decision_autonomy","cultural_language_concordance","reliability_followthrough","connect_to_trusted_other"]

def fleiss(rows):  # rows: list of category-count vectors (each sums to n raters)
    m=np.array(rows,float); N=len(m); n=m[0].sum()
    if N==0 or n<2: return None
    pj=m.sum(0)/(N*n); Pi=((m**2).sum(1)-n)/(n*(n-1)); Pbar=Pi.mean(); Pe=(pj**2).sum()
    return round((Pbar-Pe)/(1-Pe),3) if Pe<1 else 1.0
def cohen(pairs):
    cats=sorted({x for p in pairs for x in p}); n=len(pairs)
    if not n: return None
    po=sum(a==b for a,b in pairs)/n
    ca=Counter(a for a,_ in pairs); cb=Counter(b for _,b in pairs)
    pe=sum((ca[c]/n)*(cb[c]/n) for c in cats)
    return round((po-pe)/(1-pe),3) if pe<1 else 1.0
def parse(cell):
    if pd.isna(cell): return set()
    return {s.strip() for s in str(cell).replace(",",";").split(";") if s.strip() and s.strip().lower()!="none"}
def b(x):
    try: return int(float(x))
    except Exception: return 0

coders={}
for c in ["A","B","C"]:
    f=HIR/f"Coder_{c}.xlsx"
    if not f.exists(): print(f"MISSING {f.name} — run after all three returned."); raise SystemExit
    coders[c]=pd.read_excel(f,sheet_name="coding").dropna(subset=["note_text"]).set_index("note_id")
ids=[i for i in coders["A"].index if all(i in coders[c].index for c in coders)]
print(f"scoring {len(ids)} notes across 3 coders")

rows=[]
# presence
for fld in ["is_vaccine_hesitancy","is_provider_distrust"]:
    fr=[]
    for i in ids:
        vals=[b(coders[c].loc[i,fld]) for c in coders]; fr.append([vals.count(0),vals.count(1)])
    k=fleiss(fr); agree=np.mean([max(r)/sum(r) for r in fr])
    rows.append({"field":fld,"type":"presence","n":len(ids),"fleiss_kappa":k,"pct_agree":round(agree,3)})

# strategies (binary per code, among notes any coder flagged parent positive)
def strat_block(parent,col,codes,label):
    pos=[i for i in ids if any(b(coders[c].loc[i,parent])==1 for c in coders)]
    for code in codes:
        fr=[]
        for i in pos:
            vals=[1 if code in parse(coders[c].loc[i,col]) else 0 for c in coders]
            fr.append([vals.count(0),vals.count(1)])
        prev=np.mean([r[1] for r in fr])/3 if fr else 0
        if pos: rows.append({"field":f"{label}:{code}","type":"strategy","n":len(pos),"fleiss_kappa":fleiss(fr),"prevalence":round(prev,3)})
strat_block("is_vaccine_hesitancy","vaccine_strategies",VSTR,"vax")
strat_block("is_provider_distrust","trust_strategies",TSTR,"trust")
# categoricals
for parent,fld in [("is_vaccine_hesitancy","vaccine_driver"),("is_vaccine_hesitancy","vaccine_outcome"),
                   ("is_provider_distrust","distrust_target"),("is_provider_distrust","distrust_root"),("is_provider_distrust","engagement_signal")]:
    pos=[i for i in ids if any(b(coders[c].loc[i,parent])==1 for c in coders)]
    cats=sorted({str(coders[c].loc[i,fld]) for c in coders for i in pos if pd.notna(coders[c].loc[i,fld])})
    fr=[]
    for i in pos:
        vals=[str(coders[c].loc[i,fld]) for c in coders if pd.notna(coders[c].loc[i,fld])]
        if len(vals)==3: fr.append([vals.count(cat) for cat in cats])
    if fr: rows.append({"field":fld,"type":"categorical","n":len(fr),"fleiss_kappa":fleiss(fr)})

rel=pd.DataFrame(rows); rel.to_csv(OUT/"reliability_human.csv",index=False)
print(rel.to_string(index=False))

# majority-vote reference standard + human-vs-LLM
gold=[]
for i in ids:
    g={"note_id":i}
    for fld in ["is_vaccine_hesitancy","is_provider_distrust"]:
        g[fld]=1 if sum(b(coders[c].loc[i,fld]) for c in coders)>=2 else 0
    for col,codes in [("vaccine_strategies",VSTR),("trust_strategies",TSTR)]:
        maj=[code for code in codes if sum(code in parse(coders[c].loc[i,col]) for c in coders)>=2]
        g[col]=";".join(maj)
    gold.append(g)
gold=pd.DataFrame(gold); gold.to_csv(HIR/"gold_standard.csv",index=False)

mk=pd.read_csv(HIR/"master_key.csv").set_index("note_id")
G=gold.set_index("note_id")
print("\n=== HUMAN CONSENSUS vs LLM (Cohen kappa) ===")
for fld,llm in [("is_vaccine_hesitancy","llm_is_vax"),("is_provider_distrust","llm_is_dist")]:
    pairs=[(int(G.loc[i,fld]),int(mk.loc[i,llm])) for i in G.index if i in mk.index]
    print(f"  {fld}: Cohen kappa = {cohen(pairs)}  (n={len(pairs)})")
for col,llmcol,codes,lab in [("vaccine_strategies","llm_vax_strategies",VSTR,"vax"),("trust_strategies","llm_trust_strategies",TSTR,"trust")]:
    for code in codes:
        pairs=[]
        for i in G.index:
            if i not in mk.index: continue
            h=1 if code in parse(G.loc[i,col]) else 0
            l=1 if code in parse(mk.loc[i,llmcol]) else 0
            pairs.append((h,l))
        k=cohen(pairs); prev=np.mean([p[0] or p[1] for p in pairs])
        if prev>0.02: print(f"  {lab}:{code}: human-vs-LLM kappa = {k}")
print(f"\nwrote outputs/reliability_human.csv and human_irr/gold_standard.csv")
print("Interpretation (Landis-Koch): <0.0 poor, 0.01-0.20 slight, 0.21-0.40 fair, 0.41-0.60 moderate, 0.61-0.80 substantial, 0.81-1.00 almost perfect.")
