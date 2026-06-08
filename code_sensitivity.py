"""
Robustness/sensitivity re-analysis prompted by the adversarial verification pass.
Recomputes the claims that were challenged, under defensible alternative
definitions, from the coded data on disk. Reproducible (no agent claims trusted).
"""
import json, math
from pathlib import Path
from collections import Counter
CACHE = Path.home()/"scribe_comm_research_cache"
try:
    from scipy.stats import fisher_exact
    HAVE_SCIPY = True
except Exception:
    HAVE_SCIPY = False

def wilson(k,n,z=1.96):
    if not n: return (None,None,None)
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return round(p,3),round(max(0,c-h),3),round(min(1,c+h),3)
def fisher(a,b,c,d):
    if HAVE_SCIPY:
        try: return round(fisher_exact([[a,b],[c,d]])[1],3)
        except Exception: return None
    return None

txt={}
for f in (CACHE/"batches").glob("batch_*.json"):
    for r in json.loads(f.read_text()): txt[r["note_id"]]=r["note_text"].lower()
coded={}
for f in (CACHE/"coded").glob("batch_*.json"):
    for c in json.loads(f.read_text()): coded[c["note_id"]]=c
def supp(c):
    lc=txt.get(c["note_id"],"")
    return " ".join((q.get("field") or "").lower() for q in (c.get("evidence_quotes") or []) if (q.get("quote") or "").strip().lower() in lc)

dist=[c for c in coded.values() if c.get("is_provider_distrust") and c.get("distrust") and ("distrust" in supp(c) or "trust_building" in supp(c))]
def st(c): return c["distrust"].get("trust_building_strategies") or []
def sg(c): return c["distrust"].get("in_note_engagement_signal")
print(f"distrust confirmed: {len(dist)}")

print("\n--- A. ADVOCACY vs engagement under 3 outcome definitions ---")
A=lambda c:"concrete_advocacy_help" in st(c)
defs={
 "combined success {re_engaged, agreed_followup} (original)": (lambda c:sg(c) in {"re_engaged_accepted","agreed_followup"}, lambda c:sg(c)=="declined_disengaged"),
 "INDEPENDENT re_engaged_accepted only":                      (lambda c:sg(c)=="re_engaged_accepted", lambda c:sg(c) in {"declined_disengaged","agreed_followup","partial"}),
 "partial counted as FAILURE":                                (lambda c:sg(c) in {"re_engaged_accepted","agreed_followup"}, lambda c:sg(c) in {"declined_disengaged","partial"}),
}
for name,(succ,fail) in defs.items():
    pres=[c for c in dist if A(c) and (succ(c) or fail(c))]; ab=[c for c in dist if not A(c) and (succ(c) or fail(c))]
    ks,ns=sum(succ(c) for c in pres),len(pres); ka,na=sum(succ(c) for c in ab),len(ab)
    p=fisher(ks,ns-ks,ka,na-ka)
    print(f"  [{name}] adv {ks}/{ns}={ks/ns:.2f}  vs  no-adv {ka}/{na}={ka/na:.2f}  Fisher p={p}")

print("\n--- B. ANY active move (adv/validate/shared_decision/empathy) vs engagement ---")
ACT={"concrete_advocacy_help","validate_acknowledge_experience","shared_decision_autonomy","empathy_emotional_attunement"}
any_act=lambda c: bool(set(st(c))&ACT)
for name,(succ,fail) in [("combined success",(lambda c:sg(c) in {"re_engaged_accepted","agreed_followup"},lambda c:sg(c)=="declined_disengaged")),
                          ("partial=failure",(lambda c:sg(c) in {"re_engaged_accepted","agreed_followup"},lambda c:sg(c) in {"declined_disengaged","partial"}))]:
    s=[c for c in dist if succ(c)]; fl=[c for c in dist if fail(c)]
    a_s=sum(any_act(c) for c in s); a_f=sum(any_act(c) for c in fl)
    print(f"  [{name}] active in success {a_s}/{len(s)}  vs failure {a_f}/{len(fl)}  Fisher p={fisher(a_s,len(s)-a_s,a_f,len(fl)-a_f)}")
print("  transparency present vs absent (combined success):")
T=lambda c:"transparency_explain_reasoning" in st(c)
ev=[c for c in dist if sg(c) in {"re_engaged_accepted","agreed_followup","declined_disengaged"}]
tp=[c for c in ev if T(c)]; ta=[c for c in ev if not T(c)]
print(f"    {sum(sg(c)!='declined_disengaged' for c in tp)}/{len(tp)} vs {sum(sg(c)!='declined_disengaged' for c in ta)}/{len(ta)}")

print("\n--- C. ROLE: engagement under partial/unclear handling + enrichment ---")
import sys, pandas as pd
sys.path.insert(0, str(Path.home()/".claude/skills/waymark-data-access/scripts"))
from wm_conn import lighthouse, query
meta=pd.read_parquet(CACHE/"meta.parquet")
wm=query(lighthouse("prod"), 'SELECT id, title::text AS title FROM public."Waymarker"')
tmap=dict(zip(wm.id,wm.title))
def role(t):
    t=tmap.get(t)
    if not t: return "unknown"
    if "CHW" in t: return "CHW"
    if "CARE_COORDINATOR" in t: return "care_coordinator"
    if "THERAPIST" in t: return "therapist_bh"
    if "PHARMAC" in t: return "pharmacy"
    return "other"
# enrichment: role share of ALL candidate notes vs share of distrust notes
all_roles=Counter(role(a) for a in meta.author_id)
dist_roles=Counter(role(c.get("author_id")) for c in dist) if all("author_id" in c for c in dist) else None
# author_id isn't on coded objects; map via note_id->meta
nid2auth=dict(zip(meta.note_id, meta.author_id))
dist_roles=Counter(role(nid2auth.get(c["note_id"])) for c in dist)
print(f"  {'role':16s} {'all_notes%':>10s} {'distrust%':>10s} {'enrich':>7s}  engage(combined / partial=fail / partial+unclear=fail)")
for r in ["CHW","therapist_bh","care_coordinator","pharmacy"]:
    sub=[c for c in dist if role(nid2auth.get(c["note_id"]))==r]
    n=len(sub)
    comb_ev=[c for c in sub if sg(c) in {"re_engaged_accepted","agreed_followup","declined_disengaged"}]
    comb=sum(sg(c)!="declined_disengaged" for c in comb_ev)/len(comb_ev) if comb_ev else 0
    pf=sum(sg(c) in {"re_engaged_accepted","agreed_followup"} for c in sub)/n  # partial+unclear+declined = non-success share complement
    pf_fail=sum(sg(c) in {"re_engaged_accepted","agreed_followup"} for c in sub)/max(sum(sg(c) in {"re_engaged_accepted","agreed_followup","declined_disengaged","partial"} for c in sub),1)
    allp=100*all_roles[r]/sum(all_roles.values()); dp=100*n/len(dist)
    print(f"  {r:16s} {allp:9.1f}% {dp:9.1f}% {dp/allp:6.2f}x  {comb:.2f} / {pf_fail:.2f} / {pf:.2f}")

print("\n--- D. VAX navigator-relevant endpoint ---")
vax=[c for c in coded.values() if c.get("is_vaccine_hesitancy") and c.get("vaccine") and ("hesitan" in supp(c) or "vacc" in supp(c) or "clinician_strategies" in supp(c))]
oc=Counter(c["vaccine"].get("in_note_outcome") for c in vax)
print(f"  vax confirmed={len(vax)}  outcomes={dict(oc)}")
strict=sum(c["vaccine"].get("in_note_outcome") in {"accepted_administered","accepted_scheduled","agreed_future"} for c in vax)
navrel=sum(c["vaccine"].get("in_note_outcome") in {"accepted_administered","accepted_scheduled","agreed_future","deferred_unresolved"} for c in vax)
print(f"  strict acceptance (acc/sched/agreed): {strict}/{len(vax)} = {strict/len(vax):.3f}  Wilson={wilson(strict,len(vax))}")
print(f"  navigator-relevant (incl deferred/open-door): {navrel}/{len(vax)} = {navrel/len(vax):.3f}")
print(f"  notes with NO strategy coded: {sum(not (c['vaccine'].get('clinician_strategies') or []) for c in vax)}/{len(vax)}")
