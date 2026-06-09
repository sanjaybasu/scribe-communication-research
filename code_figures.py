"""
Publication figures (larger-N, bounded-positive framing). Real reported values;
all numbers trace to outputs/bigN_canonical.json and the code_bigN_*.py scripts.
Colorblind-safe palette, Wilson CIs where applicable. Outputs to figures/.
"""
import math
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np
FIG = Path(__file__).resolve().parent/"figures"; FIG.mkdir(exist_ok=True)
plt.rcParams.update({"font.size":10,"font.family":"DejaVu Sans","axes.spines.top":False,"axes.spines.right":False,"figure.dpi":150})
CB={"blue":"#0072B2","orange":"#E69F00","green":"#009E73","red":"#D55E00","grey":"#999999","purple":"#CC79A7"}
def wlo(k,n,z=1.96):
    p=k/n;d=1+z*z/n;c=(p+z*z/(2*n))/d;h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d;return p,max(0,c-h),min(1,c+h)

# ---------- Figure 1: STROBE-style flow (two-stage triage) ----------
fig,ax=plt.subplots(figsize=(7.2,5.6)); ax.axis("off")
steps=[("244,207 published encounter notes (2023–2026)",CB["grey"]),
       ("Two-stage triage: 80,000 notes coded exhaustively +\nbroadened-net screen of full corpus (21,624 candidates, 8.9%)\n→ ~95,800 quote-verified coded notes",CB["blue"]),
       ("Schema-constrained LLM coding vs literature-grounded codebook\n(verbatim evidence-quote substring guard) + adversarial verification",CB["purple"]),
       ("Quote-supported cohorts:\n127 vaccine-hesitancy   |   1,035 provider-distrust (700 patients)",CB["green"]),
       ("Crosswalk patientId → Medicaid number → claims/eligibility,\nplus secure messaging channel → outcomes independent of the note",CB["orange"])]
y=0.94
for i,(t,c) in enumerate(steps):
    h=0.135 if "\n\n" in t or t.count("\n")>=2 else 0.115
    ax.add_patch(FancyBboxPatch((0.05,y-h),0.90,h-0.012,boxstyle="round,pad=0.01",fc=c,ec="black",alpha=0.22,lw=1))
    ax.text(0.5,y-h/2-0.006,t,ha="center",va="center",fontsize=8.6)
    if i<len(steps)-1: ax.add_patch(FancyArrowPatch((0.5,y-h),(0.5,y-h-0.028),arrowstyle="-|>",mutation_scale=13,color="black"))
    y-=h+0.05
ax.text(0.5,0.99,"Figure 1. Study flow (two-stage triage)",ha="center",fontsize=11,fontweight="bold")
fig.savefig(FIG/"fig1_strobe_flow.png",bbox_inches="tight"); plt.close(fig)

# ---------- Figure 2: distrust — the bounded positive (PRIMARY) ----------
fig,axs=plt.subplots(1,3,figsize=(13,4.3),constrained_layout=True)
# (a) within-patient FE forest across washout windows
labels=["inbound\n0–90d","inbound\n30–90d\n(washout)","retention\n120–210d\n(off-episode)"]
ors=[4.77,1.81,1.31]; lo=[1.32,0.95,0.59]; hi=[17.32,3.43,2.91]; ps=["P=.017","P=.07","ns"]
ypos=np.arange(len(labels))[::-1]
cols=[CB["green"],CB["orange"],CB["grey"]]
for yi,o,l,h,c in zip(ypos,ors,lo,hi,cols):
    axs[0].plot([l,h],[yi,yi],color=c,lw=2.2,zorder=2)
    axs[0].scatter([o],[yi],s=70,color=c,zorder=3)
axs[0].axvline(1.0,ls="--",color="black",lw=1)
axs[0].set_xscale("log"); axs[0].set_xlim(0.4,22)
axs[0].set_xticks([0.5,1,2,5,10,20]); axs[0].set_xticklabels(["0.5","1","2","5","10","20"])
axs[0].set_yticks(ypos); axs[0].set_yticklabels(labels,fontsize=8.5); axs[0].set_ylim(-0.55,2.5)
for yi,o,p in zip(ypos,ors,ps): axs[0].text(o,yi-0.26,f"OR {o:.2f} ({p})",ha="center",va="top",fontsize=7.6)
axs[0].set_xlabel("within-patient odds ratio (advocacy → patient-initiated contact)")
axs[0].set_title("(a) Advocacy initiates participation,\nbut the effect is proximal (washout)",fontsize=9.5,pad=12)
# (b) documented trust-building moves prevalence + kappa color
strat=["advocacy","transparency","shared-dec.","validate","continuity","empathy"]; cnt=[412,134,127,104,82,77]
kap=[0.60,0.45,0.72,0.19,0.48,0.72]
cols2=[CB["green"] if k>=0.6 else (CB["orange"] if k>=0.4 else CB["red"]) for k in kap]
axs[1].barh(strat[::-1],cnt[::-1],color=cols2[::-1],alpha=.9)
axs[1].set_title("(b) Documented trust-building moves (n=1,035)\nbar color = inter-coder κ (green≥.6, orange≥.4, red<.4)",fontsize=9.5); axs[1].set_xlabel("notes")
for i,(c,k) in enumerate(zip(cnt[::-1],kap[::-1])): axs[1].text(c+4,i,f"κ={k:.2f}",va="center",fontsize=7)
# (c) de-confounding: apparent harm vanished
x=np.arange(2); w=0.38
axs[2].bar(x-w/2,[39,43],w,label="advocacy",color=CB["blue"],alpha=.9)
axs[2].bar(x+w/2,[52,43],w,label="no advocacy",color=CB["grey"],alpha=.9)
axs[2].set_xticks(x); axs[2].set_xticklabels(["keyword cohort\n(n=277)\nP=.047","powered cohort\n(n=1,035)\nRD +0.00"],fontsize=8)
axs[2].set_ylabel("% retained (days 120–210)"); axs[2].set_ylim(0,60); axs[2].legend(fontsize=7.5,loc="upper right")
axs[2].set_title("(c) Apparent harm was confounding:\nit vanishes with power + within-patient control",fontsize=9.5)
fig.suptitle("Figure 2. Engaging provider-distrustful patients (primary): a bounded, confounding-robust positive",fontweight="bold",fontsize=11)
fig.savefig(FIG/"fig2_distrust_primary.png",dpi=150); plt.close(fig)

# ---------- Figure 3: vaccine arm (SECONDARY) ----------
fig,axs=plt.subplots(1,2,figsize=(9.5,4.0),constrained_layout=True)
wins=["30d","90d","180d"]; kk=[(4,127),(17,127),(20,127)]
psv=[wlo(k,n) for k,n in kk]
axs[0].bar(wins,[p[0]*100 for p in psv],color=CB["blue"],alpha=.85,
           yerr=[[(p[0]-p[1])*100 for p in psv],[(p[2]-p[0])*100 for p in psv]],capsize=4)
axs[0].set_title("(a) Independent claims-based uptake (n=127)",fontsize=9.5); axs[0].set_ylabel("% vaccinated"); axs[0].set_ylim(0,30)
for i,p in enumerate(psv): axs[0].text(i,p[0]*100+1.2,f"{p[0]*100:.1f}%",ha="center",fontsize=8)
axs[1].bar(["passive / none\n(n=114)","active move\n(n=13)"],[16,15],color=[CB["grey"],CB["green"]],alpha=.9)
axs[1].set_title("(b) No detectable activation benefit\n(180d uptake; Bayesian P(benefit)=0.52)",fontsize=9.5); axs[1].set_ylabel("% vaccinated@180d"); axs[1].set_ylim(0,30)
for i,v in enumerate([16,15]): axs[1].text(i,v+1.2,f"{v}%",ha="center",fontsize=8)
fig.suptitle("Figure 3. Vaccine-hesitancy counseling (secondary): rare active moves, low uptake, null activation effect",fontweight="bold",fontsize=10.5)
fig.savefig(FIG/"fig3_vaccine_secondary.png",bbox_inches="tight"); plt.close(fig)

# remove stale old-named figures if present
for old in ["fig2_rq1_vaccine.png","fig3_rq2_distrust.png"]:
    p=FIG/old
    if p.exists(): p.unlink()
print("wrote figures:", sorted(p.name for p in FIG.glob('*.png')))
