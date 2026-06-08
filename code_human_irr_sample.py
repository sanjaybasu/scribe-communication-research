"""
Build the human inter-rater-reliability (IRR) packet for 3 coders.

Design:
 - Part A (n=60): stratified RANDOM by keyword flags, INDEPENDENT of the LLM's
   decisions -> unbiased human-human presence kappa AND human-vs-LLM validation.
 - Part B (n=40): enriched from LLM-confirmed notes, oversampling the weak codes
   (validate_acknowledge_experience, vaccine "activation" moves) + advocacy ->
   enough positives to estimate strategy kappa. Clearly labeled enriched.
 Coders code all 100 with the same instrument, blind to each other and to the LLM.

Outputs (to ~/scribe_comm_research_cache/human_irr/  — PHI, secure, NOT in repo):
 - Coder_A.xlsx, Coder_B.xlsx, Coder_C.xlsx   (identical; blank code columns; dropdowns; Codebook sheet)
 - master_key.csv   (note_id, part, LLM codes — for SCORING ONLY; do NOT give to coders)
"""
import json, random
from pathlib import Path
import pandas as pd
from openpyxl import Workbook
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.utils import get_column_letter

CACHE = Path.home()/"scribe_comm_research_cache"
OUT = CACHE/"human_irr"; OUT.mkdir(exist_ok=True)
SEED = 20260608; random.seed(SEED)

# ---- allowed values ----
YN=["0","1"]
VDRV=["safety_sideeffects","distrust_govt_pharma","low_perceived_need_complacency","access_convenience","religious_personal","prior_reaction","misinformation","needs_more_info","fear_needles","other","unclear"]
VSTR=["presumptive_recommendation","participatory_recommendation","motivational_interviewing","announce_and_facilitate","address_specific_concern","information_education_only","personal_recommendation_endorsement","pursue_after_resistance","respect_defer_followup","elicit_and_validate_concern","other","none"]
VOUT=["accepted_administered","accepted_scheduled","agreed_future","declined","deferred_unresolved","unclear"]
DTGT=["this_provider","prior_provider","health_system_hospital","government","pharma","insurance_payer","research_medical_establishment","generalized","unclear"]
DRT=["prior_bad_experience","felt_dismissed_not_listened","racism_discrimination","cost_billing","misinformation","systemic_historical","privacy","unclear"]
TSTR=["validate_acknowledge_experience","nonjudgmental_stance","transparency_explain_reasoning","empathy_emotional_attunement","relationship_continuity","chw_peer_relationship","concrete_advocacy_help","shared_decision_autonomy","cultural_language_concordance","reliability_followthrough","connect_to_trusted_other","other","none"]
DENG=["re_engaged_accepted","agreed_followup","partial","declined_disengaged","unclear"]

# ---- load data ----
txt={}
for f in (CACHE/"batches").glob("batch_*.json"):
    for r in json.loads(f.read_text()): txt[r["note_id"]]=r["note_text"]
coded={}
for f in (CACHE/"coded").glob("batch_*.json"):
    for c in json.loads(f.read_text()): coded[c["note_id"]]=c
meta=pd.read_parquet(CACHE/"meta.parquet")
meta=meta[meta.note_id.isin(txt)].copy()
meta["stratum"]=meta.kw_vax_hesitancy.astype(int).astype(str)+meta.kw_distrust.astype(int).astype(str)

# Part A: 60 stratified random, independent of LLM (target mix: vax-ish, distrust-ish, negatives)
targets={"10":18,"01":27,"00":12,"11":3}  # kw_vax_hes only / kw_distrust only / neither / both
partA=[]
for s,k in targets.items():
    pool=meta[meta.stratum==s].note_id.tolist(); random.shuffle(pool); partA+=pool[:k]
partA=list(dict.fromkeys(partA))[:60]

# Part B: 40 enriched from LLM-confirmed, oversampling weak codes
def has_vax(c): return bool(c.get("is_vaccine_hesitancy")) and c.get("vaccine")
def has_dist(c): return bool(c.get("is_provider_distrust")) and c.get("distrust")
def vstrat(c): return set((c.get("vaccine") or {}).get("clinician_strategies") or [])
def tstrat(c): return set((c.get("distrust") or {}).get("trust_building_strategies") or [])
ACT={"announce_and_facilitate","presumptive_recommendation","motivational_interviewing","address_specific_concern","pursue_after_resistance","elicit_and_validate_concern"}
weak_validate=[n for n,c in coded.items() if has_dist(c) and "validate_acknowledge_experience" in tstrat(c)]
weak_activation=[n for n,c in coded.items() if has_vax(c) and (vstrat(c)&ACT)]
advocacy=[n for n,c in coded.items() if has_dist(c) and "concrete_advocacy_help" in tstrat(c)]
vax_any=[n for n,c in coded.items() if has_vax(c)]
for L in (weak_validate,weak_activation,advocacy,vax_any): random.shuffle(L)
partB=[]
for L,k in [(weak_validate,12),(weak_activation,12),(advocacy,10),(vax_any,10)]:
    for n in L:
        if n not in partA and n not in partB: partB.append(n)
        if sum(1 for x in partB if x in L[:k])>=k: pass
    partB=list(dict.fromkeys(partB))
partB=[n for n in partB if n not in partA][:40]

sample=[(n,"A") for n in partA]+[(n,"B") for n in partB]
random.shuffle(sample)
print(f"human IRR sample: {len(sample)} (Part A={len(partA)} random, Part B={len(partB)} enriched)")

# ---- master key (scoring only) ----
mk=[]
for n,part in sample:
    c=coded.get(n,{})
    mk.append({"note_id":n,"part":part,
               "llm_is_vax":int(bool(c.get("is_vaccine_hesitancy"))),
               "llm_is_dist":int(bool(c.get("is_provider_distrust"))),
               "llm_vax_strategies":";".join(sorted(vstrat(c))),
               "llm_trust_strategies":";".join(sorted(tstrat(c)))})
pd.DataFrame(mk).to_csv(OUT/"master_key.csv",index=False)

# ---- build a coder workbook ----
COLS=["note_id","note_text","is_vaccine_hesitancy","vaccine_driver","vaccine_strategies","vaccine_outcome",
      "is_provider_distrust","distrust_target","distrust_root","trust_strategies","engagement_signal","evidence_quote","coder_notes"]
LISTS={"is_vaccine_hesitancy":YN,"is_provider_distrust":YN,"vaccine_driver":VDRV,"vaccine_outcome":VOUT,
       "distrust_target":DTGT,"distrust_root":DRT,"engagement_signal":DENG}

def build(coder):
    wb=Workbook(); ws=wb.active; ws.title="coding"
    # Lists sheet for dropdown sources
    ls=wb.create_sheet("Lists")
    colmap={}
    for i,(name,vals) in enumerate(LISTS.items(),start=1):
        col=get_column_letter(i); colmap[name]=col
        ls[f"{col}1"]=name
        for j,v in enumerate(vals,start=2): ls[f"{col}{j}"]=v
    ls.sheet_state="hidden"
    # header
    hdr=PatternFill("solid",fgColor="1F4E79"); hf=Font(color="FFFFFF",bold=True)
    for i,col in enumerate(COLS,start=1):
        cc=ws.cell(1,i,col); cc.fill=hdr; cc.font=hf; cc.alignment=Alignment(wrap_text=True,vertical="top")
    ws.freeze_panes="A2"
    widths={"note_id":16,"note_text":90,"evidence_quote":30,"coder_notes":24,"vaccine_strategies":26,"trust_strategies":26}
    for i,col in enumerate(COLS,start=1): ws.column_dimensions[get_column_letter(i)].width=widths.get(col,16)
    # rows
    for r,(nid,part) in enumerate(sample,start=2):
        ws.cell(r,1,nid)
        tc=ws.cell(r,2,(txt.get(nid,"")[:30000])); tc.alignment=Alignment(wrap_text=True,vertical="top")
        ws.row_dimensions[r].height=90
    # dropdowns
    nrow=len(sample)+1
    for name,col in colmap.items():
        ci=COLS.index(name)+1; L=get_column_letter(ci)
        dv=DataValidation(type="list",formula1=f"=Lists!${col}$2:${col}${len(LISTS[name])+1}",allow_blank=True)
        ws.add_data_validation(dv); dv.add(f"{L}2:{L}{nrow}")
    # Codebook sheet
    cb=wb.create_sheet("Codebook"); cb.column_dimensions["A"].width=120
    lines=[
     "CODEBOOK — read before coding. Code ONLY what the note documents; do not infer beyond the text.",
     "These are clinician-written notes (documented practice), NOT verbatim transcripts.",
     "",
     "is_vaccine_hesitancy (0/1): did a patient/caregiver express reluctance, refusal, or an unresolved concern about ANY vaccine? Routine 'vaccine given, no issues' = 0.",
     "is_provider_distrust (0/1): did the patient express distrust/suspicion toward a provider, health system, government, pharma, insurer, or medicine generally (felt dismissed/unheard, prior bad experience, discrimination)? Pure logistics complaints = 0.",
     "",
     "If is_vaccine_hesitancy=1, fill: vaccine_driver (one), vaccine_strategies (one or MORE; separate with ';'), vaccine_outcome (one).",
     "If is_provider_distrust=1, fill: distrust_target (one), distrust_root (one), trust_strategies (one or MORE; ';'), engagement_signal (one).",
     "Leave the other block blank if that phenomenon is 0.",
     "evidence_quote: copy ONE short verbatim phrase from the note that supports your main code(s).",
     "",
     "VACCINE strategy definitions:",
     "  presumptive_recommendation = announces it's due ('you're due for your flu shot today').",
     "  participatory_recommendation = open-ended ('what would you like to do?').",
     "  motivational_interviewing = open questions / reflective listening / explicit autonomy support.",
     "  announce_and_facilitate = recommends AND removes a barrier (schedules, refers, arranges pharmacy/ride).",
     "  address_specific_concern = directly answers the named worry.",
     "  information_education_only = gives facts only, no other move.",
     "  personal_recommendation_endorsement = staff gives own recommendation/experience.",
     "  pursue_after_resistance = re-recommends after an initial no.",
     "  respect_defer_followup = accepts the no, plans to revisit.",
     "  elicit_and_validate_concern = draws out and validates the worry before informing.",
     "  none = hesitancy documented but no strategy described.",
     "",
     "TRUST-building strategy definitions:",
     "  validate_acknowledge_experience = names/validates the prior harm or feeling.",
     "  nonjudgmental_stance = explicitly non-judgmental / patient sets the pace.",
     "  transparency_explain_reasoning = explains the 'why'.",
     "  empathy_emotional_attunement = reflective, emotionally attuned support.",
     "  relationship_continuity = leverages an ongoing relationship / plans continued contact.",
     "  chw_peer_relationship = a CHW/peer's existing rapport is used.",
     "  concrete_advocacy_help = does a tangible thing (rides, med cost/delivery, benefits/SSDI, appointment prep or accompaniment).",
     "  shared_decision_autonomy = offers a real choice / shares control.",
     "  cultural_language_concordance = language/cultural match used to build trust.",
     "  reliability_followthrough = did what was previously promised.",
     "  connect_to_trusted_other = warm handoff to someone the patient trusts.",
     "  none = distrust documented but no trust-building move described.",
     "",
     "Allowed values for the single-select columns are enforced as dropdowns. For the two *_strategies columns, type one or more codes separated by ';' (e.g., concrete_advocacy_help;validate_acknowledge_experience).",
    ]
    for i,t in enumerate(lines,start=1):
        c=cb.cell(i,1,t); c.alignment=Alignment(wrap_text=True,vertical="top")
        if i==1: c.font=Font(bold=True,size=12)
    # banner
    ws.cell(nrow+2,1,"PHI — do not copy, email, or store outside approved Waymark storage. Code independently; do not confer until adjudication.").font=Font(color="C00000",bold=True)
    wb.save(OUT/f"Coder_{coder}.xlsx")

for c in ["A","B","C"]: build(c)
print(f"wrote Coder_A/B/C.xlsx + master_key.csv -> {OUT}")
