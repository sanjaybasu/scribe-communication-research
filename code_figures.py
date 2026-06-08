"""
Publication figures for the manuscript (real reported values; provenance in
comments). Colorblind-safe palette, Wilson CIs where applicable. Outputs to figures/.
All numbers trace to: outputs/stats.json, code_outcome_linkage.py, code_propensity_churn.py,
code_sensitivity.py, and the IRR kappa computation.
"""
import math
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
FIG = Path(__file__).resolve().parent/"figures"; FIG.mkdir(exist_ok=True)
plt.rcParams.update({"font.size":10,"font.family":"DejaVu Sans","axes.spines.top":False,"axes.spines.right":False,"figure.dpi":150})
CB={"blue":"#0072B2","orange":"#E69F00","green":"#009E73","red":"#D55E00","grey":"#999999","purple":"#CC79A7"}
def wlo(k,n,z=1.96):
    p=k/n;d=1+z*z/n;c=(p+z*z/(2*n))/d;h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d;return p,max(0,c-h),min(1,c+h)

# ---------- Figure 1: STROBE-style flow ----------
fig,ax=plt.subplots(figsize=(7,5.2)); ax.axis("off")
steps=[("4,072 published encounter notes\n(2023–2026) matching high-recall\nvaccine OR distrust keyword net",CB["grey"]),
       ("LLM coding vs literature-grounded codebook\n(schema-constrained; verbatim evidence-quote\nsubstring guard) + adversarial verification",CB["blue"]),
       ("Quote-supported cohorts:\n138 vaccine-hesitancy   |   277 provider-distrust",CB["green"]),
       ("Inter-coder reliability (independent 2nd LLM coder,\n499-note stratified sample): presence κ 0.78 / 0.91",CB["purple"]),
       ("Crosswalk patientId → Medicaid number → claims\n(93% procedures, 97% eligibility) → independent outcomes",CB["orange"])]
y=0.93
for i,(t,c) in enumerate(steps):
    ax.add_patch(FancyBboxPatch((0.07,y-0.135),0.86,0.12,boxstyle="round,pad=0.01",fc=c,ec="black",alpha=0.22,lw=1))
    ax.text(0.5,y-0.075,t,ha="center",va="center",fontsize=9)
    if i<len(steps)-1: ax.add_patch(FancyArrowPatch((0.5,y-0.135),(0.5,y-0.17),arrowstyle="-|>",mutation_scale=14,color="black"))
    y-=0.185
ax.text(0.5,0.985,"Figure 1. Study flow",ha="center",fontsize=11,fontweight="bold")
fig.savefig(FIG/"fig1_strobe_flow.png",bbox_inches="tight"); plt.close(fig)

# ---------- Figure 2: RQ1 vaccine ----------
fig,axs=plt.subplots(1,3,figsize=(11,3.6))
# (a) uptake by window (independent claims)
wins=["30d","90d","180d"]; kk=[(4,138),(13,138),(17,138)]
ps=[wlo(k,n) for k,n in kk]
axs[0].bar(wins,[p[0]*100 for p in ps],color=CB["blue"],alpha=.85,
           yerr=[[ (p[0]-p[1])*100 for p in ps],[(p[2]-p[0])*100 for p in ps]],capsize=4)
axs[0].axhline(3.6,ls="--",color=CB["red"],lw=1); axs[0].text(2.4,3.9,"in-note 3.6%\n(wrong endpoint)",fontsize=7,color=CB["red"])
axs[0].set_title("(a) Independent claims-based\nvaccine uptake (n=138)"); axs[0].set_ylabel("% vaccinated"); axs[0].set_ylim(0,30)
# (b) prior-vaccination confounding
axs[1].bar(["no prior-yr\nvaccine\n(n=82)","prior-yr\nvaccine\n(n=56)"],[4.9,23.2],color=[CB["grey"],CB["orange"]],alpha=.9)
axs[1].set_title("(b) Prior-year vaccination =\ndominant confounder (uptake@180d)"); axs[1].set_ylabel("% vaccinated@180d"); axs[1].set_ylim(0,30)
# (c) activated vs not (overlap-weighted)
axs[2].bar(["not activated\n(n=116)","activated\n(n=22)"],[13,18],color=[CB["grey"],CB["green"]],alpha=.9)
axs[2].set_title("(c) Activated vs not, overlap-weighted\n(RD +0.05; underpowered, ns; κ≤0.35)"); axs[2].set_ylabel("% vaccinated@180d"); axs[2].set_ylim(0,30)
fig.suptitle("Figure 2. RQ1 — vaccine-hesitancy counseling and claims-linked uptake",fontweight="bold",y=1.04)
fig.savefig(FIG/"fig2_rq1_vaccine.png",bbox_inches="tight"); plt.close(fig)

# ---------- Figure 3: RQ2 distrust ----------
fig,axs=plt.subplots(1,2,figsize=(11,3.8))
strat=["advocacy","validate","shared-dec.","transparency","continuity","empathy"]; cnt=[104,26,24,21,13,11]
kap=[0.60,0.19,0.72,0.45,0.48,0.72]
cols=[CB["green"] if k>=0.6 else (CB["orange"] if k>=0.4 else CB["red"]) for k in kap]
axs[0].barh(strat[::-1],cnt[::-1],color=cols[::-1],alpha=.9)
axs[0].set_title("(a) Documented trust-building moves (n=277)\nbar color = inter-coder κ (green≥.6, orange≥.4, red<.4)"); axs[0].set_xlabel("notes")
for i,(c,k) in enumerate(zip(cnt[::-1],kap[::-1])): axs[0].text(c+1,i,f"κ={k:.2f}",va="center",fontsize=7)
days=[0,90,180,365]; cif=[0,21,36,53]
axs[1].plot(days,cif,marker="o",color=CB["red"]); axs[1].fill_between(days,cif,alpha=.12,color=CB["red"])
axs[1].set_title("(b) Medicaid disenrollment — competing risk\n(cumulative incidence)"); axs[1].set_xlabel("days after index"); axs[1].set_ylabel("% disenrolled"); axs[1].set_ylim(0,60)
for d,c in zip(days[1:],cif[1:]): axs[1].text(d,c+2,f"{c}%",ha="center",fontsize=8)
fig.suptitle("Figure 3. RQ2 — trust-building practice and Medicaid churn",fontweight="bold",y=1.04)
fig.savefig(FIG/"fig3_rq2_distrust.png",bbox_inches="tight"); plt.close(fig)
print("wrote figures:", sorted(p.name for p in FIG.glob("*.png")))
