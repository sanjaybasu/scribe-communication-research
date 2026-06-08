export const meta = {
  name: 'scribe-irr-recode',
  description: 'Independent second-coder pass (reworded codebook) on the IRR sample for inter-coder kappa',
  phases: [{ title: 'Recode' }],
}
const DIR = '/Users/sanjaybasu/scribe_comm_research_cache'
const N = 17

// Deliberately reworded / reordered codebook (independence from coder 1's exact wording).
const CB = `You are an independent qualitative coder. These are Medicaid care-team CLINICAL NOTES (written documentation, not transcripts). Be conservative: code a phenomenon ONLY if the text clearly documents it. For each note output the fields below.

is_provider_distrust (bool): did the patient voice suspicion/lack of confidence toward a clinician, the health system, government, pharma, an insurer, or medicine generally (e.g., felt unheard/dismissed, a prior bad experience, discrimination)? Logistics complaints alone do NOT count.
is_vaccine_hesitancy (bool): did the patient/caregiver voice reluctance, refusal, or an unresolved worry about any vaccine? A routine vaccination with no concern does NOT count.

If is_vaccine_hesitancy: "vaccine" = {
  vaccine_type in [flu,covid,pneumococcal,tdap,shingles,rsv,hpv,childhood,other,unspecified],
  hesitancy_driver in [safety_sideeffects,distrust_govt_pharma,low_perceived_need_complacency,access_convenience,religious_personal,prior_reaction,misinformation,needs_more_info,fear_needles,other,unclear],
  clinician_strategies = subset of [presumptive_recommendation,participatory_recommendation,motivational_interviewing,announce_and_facilitate,address_specific_concern,information_education_only,personal_recommendation_endorsement,pursue_after_resistance,respect_defer_followup,elicit_and_validate_concern,other],
  in_note_outcome in [accepted_administered,accepted_scheduled,agreed_future,declined,deferred_unresolved,unclear] }  else null.
  (presumptive=states it's due & will be done; participatory=open-ended choice; motivational_interviewing=open questions/reflective/explicit autonomy; announce_and_facilitate=recommends AND removes a barrier i.e. schedules/refers/arranges; address_specific_concern=answers the stated worry; information_education_only=gives facts only; personal_recommendation_endorsement=worker gives own recommendation; pursue_after_resistance=re-recommends after a no; respect_defer_followup=accepts no & plans to revisit; elicit_and_validate_concern=draws out & validates the worry first.)

If is_provider_distrust: "distrust" = {
  distrust_target in [this_provider,prior_provider,health_system_hospital,government,pharma,insurance_payer,research_medical_establishment,generalized,unclear],
  distrust_root in [prior_bad_experience,felt_dismissed_not_listened,racism_discrimination,cost_billing,misinformation,systemic_historical,privacy,unclear],
  trust_building_strategies = subset of [validate_acknowledge_experience,nonjudgmental_stance,transparency_explain_reasoning,empathy_emotional_attunement,relationship_continuity,chw_peer_relationship,concrete_advocacy_help,shared_decision_autonomy,cultural_language_concordance,reliability_followthrough,connect_to_trusted_other,other],
  in_note_engagement_signal in [re_engaged_accepted,agreed_followup,partial,declined_disengaged,unclear] }  else null.
  (concrete_advocacy_help=does a tangible thing: rides, med cost/delivery, benefits, appointment prep/accompaniment; validate_acknowledge_experience=names/validates the prior harm; transparency_explain_reasoning=explains the why; relationship_continuity=uses an ongoing relationship; chw_peer_relationship=a CHW/peer's rapport; reliability_followthrough=did what was promised.)

evidence_quotes = array of {field, quote}; each quote MUST be an exact verbatim substring of the note; if none exists for a code, drop that code.`

phase('Recode')
const sum = await parallel(Array.from({length:N},(_,b)=>()=>{
  const bb=String(b).padStart(3,'0')
  const pin=`${DIR}/irr_batches/batch_${bb}.json`, pout=`${DIR}/coded2/batch_${bb}.json`
  return agent(`${CB}

TASK: If ${pout} already exists with the same count as ${pin}, just return its summary. Else Read ${pin} (array of {note_id,note_text}), code EVERY note, and Write to ${pout} a JSON array where each element is {"note_id":str,"is_vaccine_hesitancy":bool,"is_provider_distrust":bool,"vaccine":obj|null,"distrust":obj|null,"evidence_quotes":[{"field":str,"quote":str}]} — one per note, same order, valid JSON only. Return the summary.`,
    {label:`irr:batch_${bb}`,phase:'Recode',schema:{type:'object',additionalProperties:false,
      required:['batch','n_in','n_coded'],properties:{batch:{type:'integer'},n_in:{type:'integer'},n_coded:{type:'integer'}}}})
}))
const ok=sum.filter(Boolean)
return {batches_ok:ok.length, total:ok.reduce((s,r)=>s+(r.n_coded||0),0)}
