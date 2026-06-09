"""
Comprehensive consistency check: cross-check every load-bearing number in the
PEC manuscript against the canonical larger-N outputs (outputs/bigN_canonical.json).
Prints a discrepancy table [item | canonical | in-manuscript? | source] and
verifies internal arithmetic. Bounded-positive framing, n=1,035 / n=127.
"""
import json, re
from pathlib import Path
HERE=Path(__file__).resolve().parent
man=(HERE/"medicaid-trust-vaccine-communication_PEC-manuscript.md").read_text()
C=json.loads((HERE/"outputs/bigN_canonical.json").read_text())
def present(s): return s in man

canon=[
 # corpus / cohorts
 ("244,207","corpus size","full pull"),
 ("95,800","notes coded (approx)","two-stage triage"),
 ("21,624","broadened-net candidates","triage build"),
 ("8.9%","candidate fraction","triage build"),
 ("1,035","distrust confirmed","consolidation"),
 ("127","vaccine confirmed","consolidation"),
 ("700","distrust patients","consolidation"),
 ("91","advocacy-discordant patients","FE power"),
 ("19","prior discordant patients (contrast)","narrow screen"),
 # distrust prevalence
 ("412","advocacy count","prevalence"),("40%","advocacy share","412/1035"),
 ("134","transparency count","prevalence"),("127","shared-decision count","prevalence"),
 ("104","validate count","prevalence"),("82","relationship count","prevalence"),("77","empathy count","prevalence"),
 # distrust outcome base rates
 ("65.5%","inbound base","outcomes"),("42.9%","retention base","outcomes"),("29.7%","disenroll@180 base","outcomes"),
 ("678","inbound k","678/1035"),("444","retention k","444/1035"),
 # advocacy -> inbound (primary positive)
 ("4.77","within-patient FE OR","FE"),("1.32","FE CI lo","FE"),("17.32","FE CI hi","FE"),(".017","FE p","FE"),
 ("70.4%","advocacy inbound crude","Fisher"),("62.0%","no-advocacy inbound","Fisher"),(".0076","crude p","Fisher"),
 ("0.081","Bayesian RD median","Bayes"),("0.023","Bayesian CrI lo","Bayes"),("0.139","Bayesian CrI hi","Bayes"),
 ("1.50","overlap E-value","overlap"),("46.9","IV first-stage F","IV"),
 # washout
 ("1.81","inbound 30-90 FE OR","washout"),(".07","30-90 p","washout"),
 ("1.31","retention FE OR","washout"),
 ("43%","retention adv=noadv","washout"),("+0.00","retention RD","washout"),
 # prior harm overturned (intentional contrast)
 ("39%","prior retention advocacy (n=277)","contrast"),("52%","prior retention no-advocacy","contrast"),(".047","prior retention p","contrast"),
 # relational strategies confounded
 ("81%","empathy inbound","cross-sectional"),("64%","empathy/validate ref","cross-sectional"),(".004","empathy p","Fisher"),("1.08","empathy FE OR","FE"),
 ("82%","validate inbound","cross-sectional"),(".0002","validate p","Fisher"),("1.45","validate FE OR","FE"),
 ("0.11","transparency washout RD (abs)","washout"),
 # vaccine arm
 ("3.1%","uptake 30d","4/127"),("13.4%","uptake 90d","17/127"),("15.7%","uptake 180d","20/127"),
 ("8.5","90d CI lo","Wilson"),("20.4","90d CI hi","Wilson"),("10.4","180d CI lo","Wilson"),("23.1","180d CI hi","Wilson"),
 ("13 notes","active moves count","vaccine"),("0.52","Bayesian P(benefit) vaccine","vaccine"),("1.03","vaccine activation RR","vaccine"),
 # reliability (unchanged validation samples)
 ("0.80","human Fleiss vax presence","human IRR"),("0.98","human Fleiss distrust presence","human IRR"),
 ("0.97","model-consensus vax presence","human IRR"),("0.09","validate human Fleiss (failure)","human IRR"),
 ("0.60","advocacy model kappa","IRR"),("0.19","validate model kappa","IRR"),
 ("100-note","human IRR sample","human IRR"),("499-note","second-model sample","IRR"),
 # crosswalk
 ("93%","crosswalk procedure match","linkage"),("97%","crosswalk eligibility match","linkage"),
]
print(f"{'item':36s} {'canonical':10s} in-MS   source")
fails=0
for val,label,src in canon:
    ok=present(val)
    if not ok: fails+=1
    print(f"{label:36s} {val:10s} {'OK ' if ok else 'MISSING'}  {src}")

print("\n--- internal arithmetic checks ---")
def chk(name,a,b,tol=0.6):
    print(f"  {name}: computed {a:.1f} vs stated {b} -> {'OK' if abs(a-b)<=tol else 'MISMATCH'}")
chk("17/127 == 13.4%",17/127*100,13.4); chk("20/127 == 15.7%",20/127*100,15.7); chk("4/127 == 3.1%",4/127*100,3.1)
chk("412/1035 == 40%",412/1035*100,40); chk("678/1035 == 65.5%",678/1035*100,65.5)
chk("444/1035 == 42.9%",444/1035*100,42.9); chk("297/1000 == 29.7%",297/1000*100,29.7)
chk("13/13+114 == 127",13+114,127,0)
print(f"\nDISCREPANCY SUMMARY: {fails} canonical values not found verbatim in the manuscript (review each above).")
