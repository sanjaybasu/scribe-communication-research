"""
Comprehensive consistency check: cross-check every load-bearing number in
MANUSCRIPT.md against the canonical analysis outputs. Prints a discrepancy table
[item | canonical | in-manuscript? | status] and verifies internal arithmetic.
"""
import json, re, math
from pathlib import Path
HERE=Path(__file__).resolve().parent; CACHE=Path.home()/"scribe_comm_research_cache"
man=(HERE/"medicaid-trust-vaccine-communication_PEC-manuscript.md").read_text()
stats=json.loads((HERE/"outputs/stats.json").read_text())

def present(s): return s in man
# canonical (value_string_as_in_manuscript, human_label, source)
canon=[
 ("4,072","corpus size","keyword net pull"),
 ("138","vax-hesitancy confirmed",f"stats.json n_vax_confirmed={stats['n_vax_confirmed']}"),
 ("277","distrust confirmed",f"stats.json n_dist_confirmed={stats['n_dist_confirmed']}"),
 ("499","IRR sample","irr_sample_ids"),
 ("0.91","distrust presence kappa","IRR"),
 ("0.78","vax presence kappa","IRR"),
 ("0.19","validate code kappa","IRR"),
 ("0.60","advocacy code kappa","IRR"),
 ("59%","vax notes no strategy","138 cohort"),
 ("62%","vax driver undocumented","138 cohort"),
 ("3.6%","in-note acceptance","linkage"),
 ("2.9%","uptake 30d","4/138"),
 ("9.4%","uptake 90d","13/138"),
 ("12.3%","uptake 180d","17/138"),
 ("5.6","90d CI lo","Wilson"),("15.5","90d CI hi","Wilson"),
 ("7.8","180d CI lo","Wilson"),("18.8","180d CI hi","Wilson"),
 ("11.8%","uptake enrolled>=90d","12/102"),
 ("23.2%","uptake prior-yr-vax","propensity"),("4.9%","uptake no-prior/incident","4/82"),
 ("41%","prior-yr-vax prevalence","propensity"),
 ("22","activated n","propensity"),("116","not-activated n","propensity"),
 ("18%","activated uptake wtd","overlap"),("13%","not-activated uptake wtd","overlap"),
 ("1.38","activation RR","overlap"),("2.10","E-value","overlap"),
 ("7.6","WCV RCT pp","external"),
 ("104","advocacy count",f"stats dist prevalence advocacy={stats['dist_strategy_prevalence'].get('concrete_advocacy_help')}"),
 ("38%","advocacy share","104/277"),
 ("26","validate count",f"stats={stats['dist_strategy_prevalence'].get('validate_acknowledge_experience')}"),
 ("65%","validate inbound","RQ2"),("37%","no-validate inbound","RQ2"),(".006","validate p","Fisher"),
 ("45%","advocacy inbound","RQ2"),("36%","no-advocacy inbound","RQ2"),(".164","advocacy inbound p","Fisher"),
 ("39%","advocacy retention","RQ2"),("52%","no-advocacy retention","RQ2"),(".047","retention p","Fisher"),
 ("42%","advocacy disenroll","RQ2"),("31%","no-advocacy disenroll","RQ2"),(".070","disenroll p","Fisher"),
 ("40%","inbound base","RQ2"),("47%","retention base","RQ2"),("35%","disenroll@180 base","RQ2"),
 ("21%","disenroll 90d","churn"),("36%","disenroll 180d","churn"),("53%","disenroll 365d","churn"),
 ("93%","crosswalk procedure match","linkage"),("97%","crosswalk eligibility match","linkage"),
 # human IRR (3 coders, 100-note sample)
 ("0.80","human Fleiss vax presence","human IRR"),("0.98","human Fleiss distrust presence","human IRR"),
 ("0.97","model-vs-consensus vax presence","human IRR"),("0.09","validate human Fleiss (construct failure)","human IRR"),
 ("0.42","advocacy human Fleiss","human IRR"),("0.79","relationship-continuity human Fleiss","human IRR"),
 ("100-note","human IRR sample","human IRR"),
 ("6.7","vax cohort median age (pediatric)","eligibility birth_date query"),
 ("68%","vax cohort <18y","eligibility birth_date query"),
]
print(f"{'item':32s} {'canonical':10s} in-MS  source")
fails=0
for val,label,src in canon:
    ok=present(val);
    if not ok: fails+=1
    print(f"{label:32s} {val:10s} {'OK ' if ok else 'MISSING'}  {src}")

print("\n--- internal arithmetic checks ---")
def chk(name,a,b,tol=0.6):
    s="OK" if abs(a-b)<=tol else "MISMATCH"; print(f"  {name}: computed {a:.1f} vs stated {b} -> {s}")
chk("13/138 == 9.4%",13/138*100,9.4); chk("17/138 == 12.3%",17/138*100,12.3)
chk("4/138 == 2.9%",4/138*100,2.9); chk("4/82 == 4.9%",4/82*100,4.9)
chk("104/277 == 38%",104/277*100,38); chk("22+116 == 138",22+116,138,0)
# strategy prevalence vs stats.json
print("\n--- strategy prevalence vs stats.json (distrust) ---")
for k in ["concrete_advocacy_help","validate_acknowledge_experience","shared_decision_autonomy","transparency_explain_reasoning","relationship_continuity","empathy_emotional_attunement"]:
    print(f"  {k:34s} stats.json={stats['dist_strategy_prevalence'].get(k)}")
print(f"\nconfirmed counts vs stats.json: vax={stats['n_vax_confirmed']} dist={stats['n_dist_confirmed']}")
print(f"\nDISCREPANCY SUMMARY: {fails} canonical values not found verbatim in MANUSCRIPT.md (review each above).")
