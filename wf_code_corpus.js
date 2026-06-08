export const meta = {
  name: 'scribe-communication-coding',
  description: 'Code 4,072 Medicaid encounter notes for vaccine-hesitancy & provider-distrust communicative practice',
  phases: [{ title: 'Code', detail: 'one subagent per 30-note batch -> writes coded/batch_NNN.json' }],
}

const DIR = '/Users/sanjaybasu/scribe_comm_research_cache'
const N_BATCHES = 136

const CODEBOOK = `
You are coding Medicaid care-team CLINICAL NOTES (documentation written by a nurse, pharmacist, social worker, or community health worker — NOT verbatim transcripts) for a qualitative health-services study on two phenomena. Code ONLY what the note documents; never infer beyond the text.

For EACH note decide two independent booleans:
- is_vaccine_hesitancy: did a patient/caregiver express hesitancy, reluctance, refusal, or an unresolved concern about ANY vaccine? (Routine "vaccine given, no issues" = false.)
- is_provider_distrust: did the patient express distrust/suspicion toward a provider, health system, government, pharma, insurer, or medicine generally (feeling dismissed/not listened to, prior bad experience, discrimination, "they don't care")? (Pure logistics frustration = false.)

If is_vaccine_hesitancy is true, fill "vaccine" (else null):
  vaccine_type: one of [flu,covid,pneumococcal,tdap,shingles,rsv,hpv,childhood,other,unspecified]
  hesitancy_driver: one of [safety_sideeffects,distrust_govt_pharma,low_perceived_need_complacency,access_convenience,religious_personal,prior_reaction,misinformation,needs_more_info,fear_needles,other,unclear]
  clinician_strategies: array (subset) of [presumptive_recommendation,participatory_recommendation,motivational_interviewing,announce_and_facilitate,address_specific_concern,information_education_only,personal_recommendation_endorsement,pursue_after_resistance,respect_defer_followup,elicit_and_validate_concern,other]
     presumptive_recommendation=announces it's due ("you're due for your flu shot today"); participatory_recommendation=open-ended ("what would you like to do?"); motivational_interviewing=elicit-provide-elicit/reflective/explicit autonomy; announce_and_facilitate=recommends AND removes a barrier (same-day, schedules, arranges pharmacy/transport); address_specific_concern=directly answers the named worry; information_education_only=facts only, no other move; personal_recommendation_endorsement=staff shares own recommendation/experience; pursue_after_resistance=re-recommends after initial no; respect_defer_followup=accepts no, plans to revisit; elicit_and_validate_concern=names+validates the concern before informing.
  in_note_outcome: one of [accepted_administered,accepted_scheduled,agreed_future,declined,deferred_unresolved,unclear]

If is_provider_distrust is true, fill "distrust" (else null):
  distrust_target: one of [this_provider,prior_provider,health_system_hospital,government,pharma,insurance_payer,research_medical_establishment,generalized,unclear]
  distrust_root: one of [prior_bad_experience,felt_dismissed_not_listened,racism_discrimination,cost_billing,misinformation,systemic_historical,privacy,unclear]
  trust_building_strategies: array (subset) of [validate_acknowledge_experience,nonjudgmental_stance,transparency_explain_reasoning,empathy_emotional_attunement,relationship_continuity,chw_peer_relationship,concrete_advocacy_help,shared_decision_autonomy,cultural_language_concordance,reliability_followthrough,connect_to_trusted_other,other]
     validate_acknowledge_experience=names/validates prior harm or feeling; transparency_explain_reasoning=explains the "why"; relationship_continuity=leverages an ongoing relationship; chw_peer_relationship=a CHW/peer's existing rapport; concrete_advocacy_help=solves a tangible problem (SDOH, ride, bill, appointment) to earn trust; shared_decision_autonomy=power-sharing; reliability_followthrough=did what was previously promised; connect_to_trusted_other=warm handoff to someone trusted.
  in_note_engagement_signal: one of [re_engaged_accepted,agreed_followup,partial,declined_disengaged,unclear]

evidence_quotes: array of {field, quote}. For every positive flag and every strategy/driver you assign, include >=1 quote copied as an EXACT VERBATIM SUBSTRING of that note's note_text (field names what it supports, e.g. "clinician_strategies:announce_and_facilitate"). If you cannot find an exact substring, OMIT that code. Do not paraphrase.
`

phase('Code')
const summaries = await parallel(
  Array.from({ length: N_BATCHES }, (_, b) => () => {
    const bb = String(b).padStart(3, '0')
    const pin = `${DIR}/batches/batch_${bb}.json`
    const pout = `${DIR}/coded/batch_${bb}.json`
    return agent(
      `${CODEBOOK}

TASK:
1. If the file ${pout} already exists AND contains the same number of objects as ${pin}, do NOT recode; just read it and return its summary counts.
2. Otherwise: Read ${pin} (a JSON array of {note_id, note_text}). Code EVERY note per the codebook above.
3. Write a JSON array to ${pout} using the Write tool. Each element MUST be:
   {"note_id": <str>, "is_vaccine_hesitancy": <bool>, "is_provider_distrust": <bool>, "vaccine": <obj|null>, "distrust": <obj|null>, "evidence_quotes": [{"field":<str>,"quote":<str>}]}
   One element per input note, SAME ORDER, every note_id present. Output ONLY valid JSON in that file (no markdown fences).
4. Return the summary.`,
      { label: `code:batch_${bb}`, phase: 'Code', schema: {
        type: 'object', additionalProperties: false,
        required: ['batch', 'n_in', 'n_coded', 'n_vax_hesitancy', 'n_distrust', 'wrote'],
        properties: {
          batch: { type: 'integer' }, n_in: { type: 'integer' }, n_coded: { type: 'integer' },
          n_vax_hesitancy: { type: 'integer' }, n_distrust: { type: 'integer' }, wrote: { type: 'boolean' },
        },
      } }
    )
  })
)

const ok = summaries.filter(Boolean)
const total_coded = ok.reduce((s, r) => s + (r.n_coded || 0), 0)
const total_vax = ok.reduce((s, r) => s + (r.n_vax_hesitancy || 0), 0)
const total_dist = ok.reduce((s, r) => s + (r.n_distrust || 0), 0)
const failed = summaries.map((r, i) => (r ? null : i)).filter(x => x !== null)
const incomplete = ok.filter(r => r.n_coded !== r.n_in).map(r => r.batch)
log(`coded ${total_coded} notes across ${ok.length}/${N_BATCHES} batches; vax_hesitancy=${total_vax} distrust=${total_dist}`)
return { batches_ok: ok.length, total_coded, total_vax_hesitancy: total_vax, total_distrust: total_dist, failed_batches: failed, incomplete_batches: incomplete }
