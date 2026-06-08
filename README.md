# scribe-communication-research

Analysis code for an observational study that uses a large language model (LLM) to code clinician-authored encounter notes from a Medicaid value-based-care organization, characterizing trust-building communication with provider-distrustful patients (primary) and vaccine-hesitancy counseling (secondary), and links coded practice to claims- and eligibility-based outcomes measured outside the note.

This repository contains code only. It is provided so that a reader can inspect the full analysis pipeline, the coding schema, and the prompts.

## Data availability

Patient-level data are not available. The source notes and claims are protected health information held by a Medicaid care-delivery organization and cannot be shared under HIPAA and contractual constraints. No patient data, note text, evidence quotes, or identifiers are included in this repository. The scripts read from internal databases and a local cache that are not public; they are published for transparency and cannot be run end to end without that protected access.

## What the code does

- Pulls candidate notes via a high-recall keyword screen and writes them to a local cache.
- Codes each note against a literature-grounded codebook (see `CODEBOOK.md`) using an LLM constrained to a fixed schema, requiring a verbatim evidence quote that must pass an exact-substring guard before a code is retained.
- Runs an adversarial-verification step in which independent agents re-derive each headline claim from the coded data.
- Assesses reliability against a second, independently reworded LLM coder and against three human coders (Fleiss kappa; majority-vote reference standard; model-versus-consensus Cohen kappa).
- Links notes to claims and eligibility through a patient-identifier-to-Medicaid-number-to-claims crosswalk and computes outcomes external to the note.
- Estimates associations with confounding controls: a new-user/incident design with a prior-year washout, overlap weighting on a prior preventive-care profile, an E-value, and a competing-risk framing for disenrollment.

## File map

| File | Role |
|------|------|
| `code_prep_batches.py` | Pull candidate notes; write coding batches + metadata |
| `code_extract_communication.py` | Schema-constrained LLM extraction (SDK path) with backoff, atomic cache/resume, substring evidence-quote guard |
| `wf_code_corpus.js` | Workflow: code the full corpus via harness subagents (embeds the codebook prompt) |
| `code_analyze.py` | Evidence-quote guard, staff-role join, strategy prevalence, strategy-to-outcome contrasts (Wilson CIs) |
| `wf_verify_synthesize.js` | Workflow: adversarial verification of headline claims + literature positioning |
| `code_sensitivity.py` | Robustness re-analysis under alternative outcome definitions |
| `code_outcome_linkage.py` | Crosswalk + claims-based vaccine uptake + lighthouse re-engagement outcomes |
| `code_propensity_churn.py` | Prior-vaccination confounding; activated-vs-not overlap weighting; disenrollment competing-risk |
| `code_irr_sample.py` / `wf_irr_recode.js` | Inter-LLM reliability sample + independent second-coder pass |
| `code_human_irr_sample.py` | Build the three-human-coder packet (stratified sample; coder workbooks) |
| `code_human_irr_score.py` | Score human IRR: Fleiss kappa per field; majority-vote reference standard; human-vs-LLM Cohen kappa |
| `code_figures.py` | Publication figures from aggregate values |
| `code_consistency_check.py` | Cross-check every reported number against canonical analysis outputs |

## Dependencies

See `requirements.txt`. Python 3.10+. Database access uses an internal credential-broker connector that is not included.

## Reproducibility notes

Model name, version, access date, decoding temperature, the exact-substring evidence-quote guard, the second-model-coder rewording, the three-human-coder sample size and adjudication rule, the crosswalk match rates, the vaccine procedure code set, the outcome windows, the claims censor date, the overlap-weighting covariates, the E-value, and the competing-risk recommendation are documented in the manuscript Methods and Supplement.

## License

MIT (see `LICENSE`). Applies to the code only.
