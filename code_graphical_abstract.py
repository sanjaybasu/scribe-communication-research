"""Graphical abstract + supplementary reliability figure (real reported values)."""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import textwrap
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from pathlib import Path
FIG=Path(__file__).resolve().parent/"figures"; FIG.mkdir(exist_ok=True)
plt.rcParams.update({"font.family":"DejaVu Sans","figure.dpi":150,"axes.spines.top":False,"axes.spines.right":False})
CB={"blue":"#0072B2","orange":"#E69F00","green":"#009E73","red":"#D55E00","grey":"#7f7f7f"}

fig,ax=plt.subplots(figsize=(12,5.2)); ax.set_xlim(0,12); ax.set_ylim(0,5.2); ax.axis("off")
ax.text(6,5.0,"Does documented advocacy engage distrustful Medicaid patients?",ha="center",fontsize=13,fontweight="bold")
ax.text(6,4.62,"Schema-constrained, human-validated LLM coding of ~95,800 clinician notes, linked to claims and messaging",ha="center",fontsize=10,style="italic",color=CB["grey"])
def box(x,w,title,lines,c,y=2.5,h=1.9):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle="round,pad=0.06",fc=c,ec="black",alpha=0.18,lw=1.2))
    ax.text(x+w/2,y+h-0.28,title,ha="center",va="top",fontsize=10,fontweight="bold")
    ax.text(x+w/2,y+h-0.72,"\n".join(lines),ha="center",va="top",fontsize=8.6)
box(0.2,2.55,"Corpus",["~95,800 Medicaid","care-team notes coded","1,035 distrust +","127 vaccine"],CB["grey"])
box(3.05,2.7,"LLM coding +\nverification",["literature codebook","verbatim-quote guard","adversarial check","3 human coders"],CB["blue"])
box(6.05,2.7,"External outcomes +\nwithin-patient design",["messaging / claims /","eligibility (not the note)","within-patient fixed","effects + washout"],CB["orange"])
box(9.05,2.75,"Bounded positive",["advocacy initiates","participation:","within-patient","OR 4.77 (proximal)"],CB["green"])
for x in (2.78,5.8,8.83): ax.add_patch(FancyArrowPatch((x,3.45),(x+0.25,3.45),arrowstyle="-|>",mutation_scale=16,color="black"))
ax.add_patch(FancyBboxPatch((0.2,0.25),11.6,1.55,boxstyle="round,pad=0.06",fc=CB["red"],ec="black",alpha=0.12,lw=1))
ax.text(6,1.55,"Layered falsification separates a real proximal effect from artifact",ha="center",fontsize=10.5,fontweight="bold",color=CB["orange"])
_cap=("Within the same patient, documented advocacy was associated with markedly higher near-term patient-initiated "
      "contact (fixed-effects OR 4.77); washout windows localized this to the proximal window - advocacy INITIATES "
      "participation, while durable months-later engagement is unproven and trial-worthy. The larger, within-patient "
      "analysis dissolved an apparent harm seen at smaller scale as confounding by indication. The most relational trust "
      "construct could not be reliably coded even by three humans (Fleiss kappa = -0.09) - a property of the construct.")
ax.text(6,0.92,textwrap.fill(_cap,108),ha="center",va="center",fontsize=8.0)
fig.savefig(FIG/"graphical_abstract.png",bbox_inches="tight"); plt.close(fig)

codes=["distrust presence","vaccine presence","relationship continuity","respectful deferral","empathy",
       "shared decision","connect-to-other","announce+facilitate","address concern","transparency","advocacy","validate experience"]
human=[0.98,0.80,0.79,0.75,0.64,0.64,0.64,0.52,0.51,0.44,0.42,-0.09]
fig,ax=plt.subplots(figsize=(8,5))
cols=[CB["green"] if k>=0.6 else (CB["orange"] if k>=0.4 else CB["red"]) for k in human]
ax.barh(codes[::-1],human[::-1],color=cols[::-1])
ax.axvline(0.6,ls=":",color=CB["grey"],lw=1); ax.axvline(0.4,ls=":",color=CB["grey"],lw=1); ax.axvline(0,color="black",lw=0.8)
ax.set_xlabel("Three-coder human Fleiss kappa"); ax.set_xlim(-0.2,1.0)
ax.set_title("Figure S1. Human inter-coder reliability by code\n(presence validated; the validation construct fails even among humans)",fontsize=10)
for i,k in enumerate(human[::-1]): ax.text(k+(0.02 if k>=0 else -0.02),i,f"{k:.2f}",va="center",ha="left" if k>=0 else "right",fontsize=7.5)
fig.savefig(FIG/"figS1_reliability.png",bbox_inches="tight"); plt.close(fig)
print("wrote:", sorted(p.name for p in FIG.glob("*.png")))
