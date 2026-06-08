# Coding codebook

The same codebook was applied by the language model (constrained to a fixed output schema) and by the human coders. Every assigned code required a verbatim evidence quote that had to match the source note as an exact substring or the code was discarded. Notes are clinician-authored documentation, not transcripts; coders coded only what a note documented and did not infer beyond the text.

## Phenomenon flags (per note)

- `is_vaccine_hesitancy` (0/1): a patient or caregiver expressed reluctance, refusal, or an unresolved concern about any vaccine. Routine vaccination with no concern is 0.
- `is_provider_distrust` (0/1): the patient expressed distrust or suspicion toward a provider, the health system, government, pharma, an insurer, or medicine generally (felt dismissed or unheard, a prior bad experience, discrimination). A logistics complaint alone is 0.

## Vaccine-hesitancy fields (when `is_vaccine_hesitancy` = 1)

- `vaccine_type`: flu, covid, pneumococcal, tdap, shingles, rsv, hpv, childhood, other, unspecified
- `hesitancy_driver`: safety_sideeffects, distrust_govt_pharma, low_perceived_need_complacency, access_convenience, religious_personal, prior_reaction, misinformation, needs_more_info, fear_needles, other, unclear
- `clinician_strategies` (one or more): presumptive_recommendation; participatory_recommendation; motivational_interviewing; announce_and_facilitate; address_specific_concern; information_education_only; personal_recommendation_endorsement; pursue_after_resistance; respect_defer_followup; elicit_and_validate_concern; other; none
- `in_note_outcome`: accepted_administered, accepted_scheduled, agreed_future, declined, deferred_unresolved, unclear

## Provider-distrust fields (when `is_provider_distrust` = 1)

- `distrust_target`: this_provider, prior_provider, health_system_hospital, government, pharma, insurance_payer, research_medical_establishment, generalized, unclear
- `distrust_root`: prior_bad_experience, felt_dismissed_not_listened, racism_discrimination, cost_billing, misinformation, systemic_historical, privacy, unclear
- `trust_building_strategies` (one or more): validate_acknowledge_experience; nonjudgmental_stance; transparency_explain_reasoning; empathy_emotional_attunement; relationship_continuity; chw_peer_relationship; concrete_advocacy_help; shared_decision_autonomy; cultural_language_concordance; reliability_followthrough; connect_to_trusted_other; other; none
- `in_note_engagement_signal`: re_engaged_accepted, agreed_followup, partial, declined_disengaged, unclear

## Strategy definitions (abbreviated)

Vaccine: presumptive_recommendation = announces it is due; participatory_recommendation = open-ended choice; motivational_interviewing = open questions, reflective listening, explicit autonomy support; announce_and_facilitate = recommends and removes a barrier (schedules, refers, arranges); address_specific_concern = answers the named worry; information_education_only = facts only, no other move; pursue_after_resistance = re-recommends after a no; respect_defer_followup = accepts the no and plans to revisit; elicit_and_validate_concern = draws out and validates the worry before informing.

Trust: concrete_advocacy_help = a tangible action (transportation, medication cost or delivery, benefits, appointment preparation or accompaniment); validate_acknowledge_experience = names and validates the prior harm or feeling; transparency_explain_reasoning = explains the reasoning; relationship_continuity = leverages an ongoing relationship; chw_peer_relationship = a community-health-worker or peer's existing rapport; reliability_followthrough = did what was previously promised; connect_to_trusted_other = warm handoff to someone the patient trusts.

The verbatim prompt that wrapped this codebook is in `wf_code_corpus.js` (harness coding path) and `code_extract_communication.py` (SDK path). The independent second coder used a reworded version of the same codebook (see `wf_irr_recode.js`).
