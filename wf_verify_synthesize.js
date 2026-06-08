export const meta = {
  name: 'scribe-findings-verify',
  description: 'Adversarially verify the headline findings against the coded data; position vs literature',
  phases: [{ title: 'Verify' }, { title: 'Position' }],
}

const DATA = `Data on disk you MUST inspect before answering:
- /Users/sanjaybasu/waymark-local/notebooks/scribe-communication-research/outputs/  (stats.json, vax_strategy_outcome.csv, distrust_strategy_engagement.csv, role_breakdown.csv, drivers.csv)
- ~/scribe_comm_research_cache/coded/batch_*.json  (per-note codes + evidence_quotes)
- ~/scribe_comm_research_cache/batches/batch_*.json  (note_id + raw note_text, for checking quotes/context)
Use Bash/python + Read. The corpus = 4,072 Medicaid care-team CLINICAL NOTES (documentation, not verbatim transcripts), 2023-2026. Confirmed: 138 vaccine-hesitancy, 277 provider-distrust (quote-supported). Engagement/acceptance outcomes were coded FROM the same note by (often) the staff member who wrote it.`

const VERDICT = {
  type: 'object', additionalProperties: false,
  required: ['claim', 'holds_up', 'confidence', 'strongest_counterargument', 'evidence_for', 'recommended_caveat'],
  properties: {
    claim: { type: 'string' },
    holds_up: { type: 'string', enum: ['holds', 'holds_with_caveat', 'refuted'] },
    confidence: { type: 'string', enum: ['low', 'medium', 'high'] },
    strongest_counterargument: { type: 'string' },
    evidence_for: { type: 'string' },
    recommended_caveat: { type: 'string' },
  },
}

const claims = [
  `CLAIM 1 (RQ2): In distrustful-patient encounters, CONCRETE ADVOCACY (doing a tangible thing for the patient: medication cost/delivery, transportation, benefits/SSDI applications, appointment prep & accompaniment) is the most COMMON documented trust-building move (n=104 of 277) AND co-occurs with higher engagement (96.3% vs 86.2% absent; present in 45% of successful re-engagements vs 17% of failures). Try hardest to refute via tautology/documentation bias (a note documenting a favor is by construction an engaged contact).`,
  `CLAIM 2 (RQ2): Explanation/transparency ALONE does not rebuild trust (90.0% engagement present vs 90.5% absent, ~0 difference), while validate_acknowledge_experience, shared_decision_autonomy, relationship_continuity, and empathy each appear in ~10-12% of successes and 0% of the 18 disengagement failures. The dominant FAILURE mode is the absence of any active trust-building move (failures mostly empty-strategy or transparency/nonjudgmental-only). Refute via small failure n=18 and selection.`,
  `CLAIM 3 (RQ1): Documented vaccine-hesitancy counseling by the Medicaid care team is dominated by PASSIVE moves (information_education_only n=22, respect_defer_followup n=24) and rarely uses evidence-based moves (announce_and_facilitate n=7, presumptive_recommendation n=6, motivational_interviewing n=1, address_specific_concern n=6); outcomes are poor (102/138 declined, 3.6% any acceptance in-note). This is a practice-improvement gap. Refute via: the care team is not the vaccinator so in-note acceptance is the wrong outcome; underpowering.`,
  `CLAIM 4 (RQ2): Community health workers (CHWs) carry the LARGEST distrust caseload (117 of 277) at high engagement (92%), with care coordinators lowest (82.6%); supports a CHW-as-trust-broker model. Refute via role-attribution from note authorship and confounding.`,
]

phase('Verify')
const verdicts = await parallel(claims.map((c, i) => () =>
  agent(`${DATA}

You are an adversarial methodologist. ${c}

Independently RE-DERIVE the relevant numbers from the data on disk (do not trust the numbers in the claim — check them). Then try to break the claim. Return your verdict.`,
    { label: `verify:claim${i + 1}`, phase: 'Verify', schema: VERDICT })
))

phase('Position')
const positioning = await agent(
  `${DATA}

You are a health-services researcher positioning these findings against the published literature. Verified headline findings (adversarially checked): ${JSON.stringify(verdicts.filter(Boolean).map(v => ({ claim: v.claim, holds: v.holds_up, caveat: v.recommended_caveat })))}

Write a tight "Positioning vs literature" section (prose, ~400-600 words) stating for RQ1 (vaccine) and RQ2 (trust) whether each finding CONFIRMS, EXTENDS, or CHALLENGES:
- RQ1: Opel presumptive-vs-participatory (Pediatrics 2013/2015), Brewer 'announce-and-facilitate > persuade' (PSPI 2017), Gagneur MI (PromoVac), 3C/5C (MacDonald/Betsch).
- RQ2: Street 'how communication heals' (pathway via trust), Kangovi/IMPaCT CHW trials, medical-mistrust literature (Thompson GBMMS, LaVeist MMI).
Be specific about the novel contribution (real Medicaid documentation at scale; advocacy-as-trust-mechanism; the practice gap). Name the single most important caveat. Output prose only.`,
  { label: 'positioning', phase: 'Position' }
)

return { verdicts: verdicts.filter(Boolean), positioning }
