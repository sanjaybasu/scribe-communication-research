export const meta = {
  name: 'scribe-code-full-corpus',
  description: 'Code a range of full-corpus batches (max-N); resume-safe; pass args {start,end}',
  phases: [{ title: 'Code' }],
}
const DIR = '/Users/sanjaybasu/scribe_comm_research_cache'
const SET = (args && args.set) ? args.set : 'full'   // 'full' or 'triage'
const start = (args && Number.isInteger(args.start)) ? args.start : 0
const end   = (args && Number.isInteger(args.end))   ? args.end   : 1000   // exclusive; <=1000 batches/run (agent cap)

const CODEBOOK = `
You are coding Medicaid care-team CLINICAL NOTES (documentation written by a nurse, pharmacist, behavioral-health therapist, care coordinator, or community health worker — NOT verbatim transcripts) for a study of two phenomena. Code ONLY what the note documents; never infer beyond the text. Most notes will be about NEITHER phenomenon — that is expected; mark both false.

For EACH note decide two independent booleans:
- is_vaccine_hesitancy: did a patient/caregiver express hesitancy, reluctance, refusal, or an unresolved concern about ANY vaccine? (Routine "vaccine given, no issues" = false.)
- is_provider_distrust: did the patient express distrust/suspicion toward a provider, health system, government, pharma, insurer, or medicine generally (feeling dismissed/not listened to, prior bad experience, discrimination, "they don't care")? (Pure logistics frustration = false.)

If is_vaccine_hesitancy true, fill "vaccine" (else null):
  vaccine_type: one of [flu,covid,pneumococcal,tdap,shingles,rsv,hpv,childhood,other,unspecified]
  hesitancy_driver: one of [safety_sideeffects,distrust_govt_pharma,low_perceived_need_complacency,access_convenience,religious_personal,prior_reaction,misinformation,needs_more_info,fear_needles,other,unclear]
  clinician_strategies: array (subset) of [presumptive_recommendation,participatory_recommendation,motivational_interviewing,announce_and_facilitate,address_specific_concern,information_education_only,personal_recommendation_endorsement,pursue_after_resistance,respect_defer_followup,elicit_and_validate_concern,other]
  in_note_outcome: one of [accepted_administered,accepted_scheduled,agreed_future,declined,deferred_unresolved,unclear]
If is_provider_distrust true, fill "distrust" (else null):
  distrust_target: one of [this_provider,prior_provider,health_system_hospital,government,pharma,insurance_payer,research_medical_establishment,generalized,unclear]
  distrust_root: one of [prior_bad_experience,felt_dismissed_not_listened,racism_discrimination,cost_billing,misinformation,systemic_historical,privacy,unclear]
  trust_building_strategies: array (subset) of [validate_acknowledge_experience,nonjudgmental_stance,transparency_explain_reasoning,empathy_emotional_attunement,relationship_continuity,chw_peer_relationship,concrete_advocacy_help,shared_decision_autonomy,cultural_language_concordance,reliability_followthrough,connect_to_trusted_other,other]
  in_note_engagement_signal: one of [re_engaged_accepted,agreed_followup,partial,declined_disengaged,unclear]
  (concrete_advocacy_help = a tangible action: rides, medication cost/delivery, benefits/SSDI, appointment prep & accompaniment; validate_acknowledge_experience = names/validates the prior harm; announce_and_facilitate = recommends AND removes a barrier.)

evidence_quotes: array of {field, quote}; for every positive flag and each strategy/driver assigned, include >=1 quote copied as an EXACT VERBATIM SUBSTRING of the note_text; if no exact substring exists, OMIT that code. Do not paraphrase.
`

phase('Code')
const idxs = Array.from({ length: end - start }, (_, k) => start + k)
const summaries = await parallel(idxs.map((b) => () => {
  const bb = String(b).padStart(4, '0')
  const pin = `${DIR}/${SET}_batches/batch_${bb}.json`
  const pout = `${DIR}/${SET}_coded/batch_${bb}.json`
  return agent(
    `${CODEBOOK}

TASK:
1. If ${pout} already exists AND has the same number of objects as ${pin}, do NOT recode; read it and return its summary.
2. Otherwise Read ${pin} (JSON array of {note_id, note_text}); code EVERY note per the codebook.
3. Write a JSON array to ${pout} using Write. Each element: {"note_id":<str>,"is_vaccine_hesitancy":<bool>,"is_provider_distrust":<bool>,"vaccine":<obj|null>,"distrust":<obj|null>,"evidence_quotes":[{"field":<str>,"quote":<str>}]}. One element per input note, same order, every note_id present; output ONLY valid JSON (no markdown fences).
4. Return the summary.`,
    { label: `code:b${bb}`, phase: 'Code', schema: {
      type: 'object', additionalProperties: false,
      required: ['batch', 'n_in', 'n_coded', 'n_vax', 'n_dist', 'wrote'],
      properties: { batch: { type: 'integer' }, n_in: { type: 'integer' }, n_coded: { type: 'integer' },
        n_vax: { type: 'integer' }, n_dist: { type: 'integer' }, wrote: { type: 'boolean' } } } }
  )
})
)
const ok = summaries.filter(Boolean)
return {
  range: [start, end], batches_ok: ok.length,
  total_coded: ok.reduce((s, r) => s + (r.n_coded || 0), 0),
  total_vax: ok.reduce((s, r) => s + (r.n_vax || 0), 0),
  total_dist: ok.reduce((s, r) => s + (r.n_dist || 0), 0),
  incomplete: ok.filter(r => r.n_coded !== r.n_in).map(r => r.batch),
}
