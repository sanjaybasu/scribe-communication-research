"""
Analyze the LLM-coded corpus -> actionable findings on documented communicative
practice for (RQ1) vaccine-hesitancy counseling and (RQ2) engaging distrustful
patients. Applies the evidence-quote substring guard, joins staff role, and
computes strategy prevalence + strategy->outcome contrasts with Wilson CIs.

Associational + documentation-based; NOT causal. Confounding by indication and
documentation bias are real (see manuscript limitations).

Outputs (to notebooks/scribe-communication-research/outputs/):
  stats.json, vax_strategy_outcome.csv, distrust_strategy_engagement.csv,
  role_breakdown.csv, drivers.csv
"""
import sys, json, math
from pathlib import Path
from collections import Counter, defaultdict
import pandas as pd
sys.path.insert(0, str(Path.home() / ".claude/skills/waymark-data-access/scripts"))
from wm_conn import lighthouse, query

CACHE = Path.home() / "scribe_comm_research_cache"
OUT = Path(__file__).resolve().parent / "outputs"; OUT.mkdir(exist_ok=True)

def wilson(k, n, z=1.96):
    if n == 0: return (None, None, None)
    p = k / n; d = 1 + z*z/n
    c = (p + z*z/(2*n)) / d
    h = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / d
    return (round(p, 3), round(max(0, c-h), 3), round(min(1, c+h), 3))

# ---- load coded results + re-verify evidence quotes against original text ----
note_text = {}
for f in sorted((CACHE / "batches").glob("batch_*.json")):
    for r in json.loads(f.read_text()):
        note_text[r["note_id"]] = r["note_text"].lower()

rows = []
coded_files = sorted((CACHE / "coded").glob("batch_*.json"))
for f in coded_files:
    try:
        arr = json.loads(f.read_text())
    except Exception as e:
        print(f"  WARN unreadable {f.name}: {e}"); continue
    for c in arr:
        nid = c.get("note_id")
        lc = note_text.get(nid, "")
        # guard: keep only verbatim-substring quotes
        eqs = [q for q in (c.get("evidence_quotes") or [])
               if (q.get("quote") or "").strip() and q["quote"].strip().lower() in lc]
        fields = " ".join((q.get("field") or "").lower() for q in eqs)
        vax_sup = ("vaccine" in fields or "hesitan" in fields or "clinician_strategies" in fields)
        dist_sup = ("distrust" in fields or "trust_building" in fields)
        rows.append({
            "note_id": nid,
            "is_vax": bool(c.get("is_vaccine_hesitancy")) and vax_sup,   # require quote support
            "is_dist": bool(c.get("is_provider_distrust")) and dist_sup,
            "vaccine": c.get("vaccine") or {},
            "distrust": c.get("distrust") or {},
            "n_quotes": len(eqs),
        })
df = pd.DataFrame(rows)
print(f"coded notes loaded: {len(df)}  (from {len(coded_files)} batches)")
print(f"confirmed (quote-supported): vax_hesitancy={int(df.is_vax.sum())}  distrust={int(df.is_dist.sum())}")

# ---- join metadata + staff role ----
meta = pd.read_parquet(CACHE / "meta.parquet")
eng = lighthouse("prod")
wm = query(eng, 'SELECT id, title::text AS title FROM public."Waymarker"')
title_map = dict(zip(wm.id, wm.title))
def role_bucket(t):
    if not t: return "unknown"
    if "CHW" in t: return "CHW"
    if "CARE_COORDINATOR" in t: return "care_coordinator"
    if "THERAPIST" in t: return "therapist_bh"
    if "PHARMAC" in t: return "pharmacy"
    return "other"
meta["title"] = meta.author_id.map(title_map)
meta["role"] = meta.title.map(role_bucket)
df = df.merge(meta[["note_id","enc_date","encounter_type","contact_type","role","title","patient_id"]], on="note_id", how="left")
df["year"] = pd.to_datetime(df.enc_date, errors="coerce").dt.year

# ---- expand coded sub-objects ----
def g(d, k): return d.get(k) if isinstance(d, dict) else None
vax = df[df.is_vax].copy()
vax["driver"] = vax.vaccine.map(lambda d: g(d, "hesitancy_driver"))
vax["vtype"]  = vax.vaccine.map(lambda d: g(d, "vaccine_type"))
vax["outcome"]= vax.vaccine.map(lambda d: g(d, "in_note_outcome"))
vax["strategies"] = vax.vaccine.map(lambda d: g(d, "clinician_strategies") or [])

dist = df[df.is_dist].copy()
dist["target"] = dist.distrust.map(lambda d: g(d, "distrust_target"))
dist["root"]   = dist.distrust.map(lambda d: g(d, "distrust_root"))
dist["signal"] = dist.distrust.map(lambda d: g(d, "in_note_engagement_signal"))
dist["strategies"] = dist.distrust.map(lambda d: g(d, "trust_building_strategies") or [])

VAX_SUCCESS = {"accepted_administered","accepted_scheduled","agreed_future"}
VAX_FAIL    = {"declined","deferred_unresolved"}
DIST_SUCCESS= {"re_engaged_accepted","agreed_followup"}
DIST_FAIL   = {"declined_disengaged"}

def strategy_outcome(frame, success_set, fail_set, oc="outcome"):
    out = []
    allstr = sorted({s for lst in frame.strategies for s in lst})
    base = frame[frame[oc].isin(success_set | fail_set)]
    base_succ = base[oc].isin(success_set).mean() if len(base) else None
    for s in allstr:
        present = frame[frame.strategies.map(lambda L: s in L)]
        pe = present[present[oc].isin(success_set | fail_set)]
        absent = frame[frame.strategies.map(lambda L: s not in L)]
        ae = absent[absent[oc].isin(success_set | fail_set)]
        ks, ns = int(pe[oc].isin(success_set).sum()), len(pe)
        ka, na = int(ae[oc].isin(success_set).sum()), len(ae)
        p, lo, hi = wilson(ks, ns)
        pa = (ka/na) if na else None
        out.append({"strategy": s, "n_present": int((frame.strategies.map(lambda L: s in L)).sum()),
                    "success_rate": p, "ci_lo": lo, "ci_hi": hi, "n_eval": ns,
                    "success_rate_absent": round(pa,3) if pa is not None else None,
                    "risk_diff": round(p-pa,3) if (p is not None and pa is not None) else None})
    return pd.DataFrame(out).sort_values("n_present", ascending=False), base_succ

vox, vbase = strategy_outcome(vax, VAX_SUCCESS, VAX_FAIL, "outcome")
dox, dbase = strategy_outcome(dist, DIST_SUCCESS, DIST_FAIL, "signal")
vox.to_csv(OUT/"vax_strategy_outcome.csv", index=False)
dox.to_csv(OUT/"distrust_strategy_engagement.csv", index=False)

# role breakdown (esp CHW for trust)
role_tab = []
for r, sub in dist.groupby("role"):
    ev = sub[sub.signal.isin(DIST_SUCCESS|DIST_FAIL)]
    p,lo,hi = wilson(int(ev.signal.isin(DIST_SUCCESS).sum()), len(ev))
    role_tab.append({"role": r, "n_distrust": len(sub), "engage_success": p, "ci_lo":lo,"ci_hi":hi,"n_eval":len(ev)})
role_df = pd.DataFrame(role_tab).sort_values("n_distrust", ascending=False)
role_df.to_csv(OUT/"role_breakdown.csv", index=False)

# drivers / targets distributions
drivers = pd.DataFrame({
    "vax_driver": pd.Series(Counter(vax.driver.dropna())).sort_values(ascending=False),
})
pd.concat([
    pd.Series(Counter(vax.driver.dropna()), name="vax_driver"),
    pd.Series(Counter(dist.target.dropna()), name="distrust_target"),
    pd.Series(Counter(dist.root.dropna()), name="distrust_root"),
], axis=1).to_csv(OUT/"drivers.csv")

stats = {
    "n_coded": len(df), "n_vax_confirmed": int(df.is_vax.sum()), "n_dist_confirmed": int(df.is_dist.sum()),
    "vax_base_success_rate": round(vbase,3) if vbase else None,
    "dist_base_engage_rate": round(dbase,3) if dbase else None,
    "vax_outcome_dist": Counter(vax.outcome.dropna()),
    "dist_signal_dist": Counter(dist.signal.dropna()),
    "vax_by_year": Counter(vax.year.dropna().astype(int)),
    "dist_by_role": Counter(dist.role.dropna()),
    "vax_strategy_prevalence": Counter(s for L in vax.strategies for s in L),
    "dist_strategy_prevalence": Counter(s for L in dist.strategies for s in L),
}
(OUT/"stats.json").write_text(json.dumps(stats, indent=2, default=int))
print("\n=== VAX strategy -> acceptance (top) ==="); print(vox.head(12).to_string(index=False))
print("\n=== DISTRUST strategy -> engagement (top) ==="); print(dox.head(14).to_string(index=False))
print("\n=== DISTRUST by role ==="); print(role_df.to_string(index=False))
print(f"\nbase acceptance(vax)={vbase}  base engage(distrust)={dbase}")
print(f"outputs -> {OUT}")
