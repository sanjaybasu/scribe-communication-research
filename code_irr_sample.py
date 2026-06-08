"""
Prepare a stratified random sample for inter-coder reliability (IRR). A second,
INDEPENDENT coder (different prompt/temperature; same model family -> this is a
prompt-robustness / intra-method reliability check, NOT a true human gold
standard, which is flagged as the remaining gap) recodes these notes; we then
compute Cohen's kappa per field between coder 1 (coded/) and coder 2 (coded2/).
Sampling is independent of coder 1's decisions (stratified by keyword flags) so
kappa reflects both agreement and disagreement at natural prevalence.
"""
import json, math
from pathlib import Path
import pandas as pd
CACHE = Path.home()/"scribe_comm_research_cache"
(CACHE/"irr_batches").mkdir(exist_ok=True); (CACHE/"coded2").mkdir(exist_ok=True)
SEED=20260608; N=500; BS=30

txt={}
for f in (CACHE/"batches").glob("batch_*.json"):
    for r in json.loads(f.read_text()): txt[r["note_id"]]=r["note_text"]
meta=pd.read_parquet(CACHE/"meta.parquet")
# stratified random by keyword flags (independent of coder1)
meta["stratum"]=meta.kw_vax_hesitancy.astype(int).astype(str)+meta.kw_distrust.astype(int).astype(str)
frac=N/len(meta)
samp=meta.groupby("stratum",group_keys=False).apply(lambda g:g.sample(max(1,round(len(g)*frac)),random_state=SEED))
samp=samp[samp.note_id.isin(txt)].reset_index(drop=True)
print(f"IRR sample: {len(samp)} notes; strata:\n{samp.stratum.value_counts().to_string()}")
recs=[{"note_id":r.note_id,"note_text":txt[r.note_id][:16000]} for r in samp.itertuples()]
import math as _m
for b in range(_m.ceil(len(recs)/BS)):
    (CACHE/"irr_batches"/f"batch_{b:03d}.json").write_text(json.dumps(recs[b*BS:(b+1)*BS]))
print(f"wrote {_m.ceil(len(recs)/BS)} IRR batches")
samp[["note_id"]].to_csv(CACHE/"irr_sample_ids.csv",index=False)
