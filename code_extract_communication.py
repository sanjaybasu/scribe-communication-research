"""
Extract documented communicative practice for two phenomena from Waymark
EncounterNote text:
  RQ1 - vaccine-hesitancy counseling
  RQ2 - engaging patients who distrust providers / the health system

LLM-assisted DEDUCTIVE coding against a literature-grounded codebook, with the
evidence-quote substring hallucination guard (adapted from
automated-chart-reviews-main/extract_npr_action_items.py). Humans adjudicate the
output downstream; this is a scaled second-coder pass, not the final analyst.

Codebook grounding:
  Opel 2013/2015 (presumptive vs participatory; pursue-after-resistance);
  Brewer 2017 (announce-and-facilitate > persuade); Gagneur (motivational
  interviewing); MacDonald/Betsch 3C/5C drivers; Street 2009 (communication->
  trust pathway); Kangovi (CHW-mediated trust); Thompson/LaVeist (mistrust).

PHI handling: BAA with Anthropic in place; IRB waiver of consent granted.
Note text is sent ONLY to the Anthropic API. No note text written to logs.
Cache (with verbatim evidence quotes) lives in ~/scribe_comm_research_cache/
(home dir, OUTSIDE any git repo).

Run from a Vault-authenticated session on VPN.

Modes:
  python code_extract_communication.py --pilot 60     # deterministic stratified pilot
  python code_extract_communication.py --full         # full corpus (resumes via cache)
Env:
  ANTHROPIC_MODEL   (default claude-sonnet-4-6)
  MAX_NOTES         (cap per run; default 99999)
  INPUT_CHAR_CAP    (default 16000)
"""
from __future__ import annotations
import os, sys, json, re, time, argparse, datetime as dt, random
from pathlib import Path
import pandas as pd

_SK = Path.home() / ".claude/skills/waymark-data-access/scripts"
sys.path.insert(0, str(_SK))
from wm_conn import lighthouse, query  # noqa: E402

CACHE_DIR = Path.home() / "scribe_comm_research_cache"
CACHE_DIR.mkdir(exist_ok=True)
CACHE_FILE = CACHE_DIR / "communication_extractions.json"

MODEL          = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")
INPUT_CHAR_CAP = int(os.getenv("INPUT_CHAR_CAP", "16000"))
MAX_NOTES      = int(os.getenv("MAX_NOTES", "99999"))
SEED           = 20260606

HTML_TAG_RE   = re.compile(r"<[^>]+>")
WS_RE         = re.compile(r"\s+")

# ---- keyword filter (lower-bound recall net; LLM confirms presence) ----
VAX = ("(t ILIKE '%vaccin%' OR t ILIKE '%immuniz%' OR t ILIKE '%flu shot%' OR t ILIKE '%covid%' "
       "OR t ILIKE '%booster%' OR t ILIKE '%tdap%' OR t ILIKE '%pneumococc%' OR t ILIKE '%shingles%' "
       "OR t ILIKE '%rsv%')")
HES = ("(t ILIKE '%hesitan%' OR t ILIKE '%refus%' OR t ILIKE '%declin%' OR t ILIKE '%don%t want%' "
       "OR t ILIKE '%doesn%t want%' OR t ILIKE '%not safe%' OR t ILIKE '%side effect%' "
       "OR t ILIKE '%worried%' OR t ILIKE '%scared%' OR t ILIKE '%microchip%' OR t ILIKE '%against vaccin%')")
DIST = ("(t ILIKE '%don%t trust%' OR t ILIKE '%doesn%t trust%' OR t ILIKE '%trust issue%' "
        "OR t ILIKE '%bad experience%' OR t ILIKE '%they don%t care%' OR t ILIKE '%lied%' "
        "OR t ILIKE '%experiment%' OR t ILIKE '%won%t listen%' OR t ILIKE '%mistreat%' "
        "OR t ILIKE '%treated me%' OR t ILIKE '%judged%' OR t ILIKE '%disrespect%' "
        "OR t ILIKE '%gave up on%' OR t ILIKE '%racist%' OR t ILIKE '%dismiss%')")

SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["is_vaccine_hesitancy", "is_provider_distrust", "evidence_quotes"],
    "properties": {
        "is_vaccine_hesitancy": {"type": "boolean"},
        "is_provider_distrust": {"type": "boolean"},
        "vaccine": {
            "type": ["object", "null"], "additionalProperties": False,
            "required": ["vaccine_type", "hesitancy_driver", "clinician_strategies", "in_note_outcome"],
            "properties": {
                "vaccine_type": {"type": "string", "enum": ["flu","covid","pneumococcal","tdap","shingles","rsv","hpv","childhood","other","unspecified"]},
                "hesitancy_driver": {"type": "string", "enum": ["safety_sideeffects","distrust_govt_pharma","low_perceived_need_complacency","access_convenience","religious_personal","prior_reaction","misinformation","needs_more_info","fear_needles","other","unclear"]},
                "clinician_strategies": {"type": "array", "items": {"type": "string", "enum": ["presumptive_recommendation","participatory_recommendation","motivational_interviewing","announce_and_facilitate","address_specific_concern","information_education_only","personal_recommendation_endorsement","pursue_after_resistance","respect_defer_followup","elicit_and_validate_concern","other"]}},
                "in_note_outcome": {"type": "string", "enum": ["accepted_administered","accepted_scheduled","agreed_future","declined","deferred_unresolved","unclear"]},
            }},
        "distrust": {
            "type": ["object", "null"], "additionalProperties": False,
            "required": ["distrust_target", "distrust_root", "trust_building_strategies", "in_note_engagement_signal"],
            "properties": {
                "distrust_target": {"type": "string", "enum": ["this_provider","prior_provider","health_system_hospital","government","pharma","insurance_payer","research_medical_establishment","generalized","unclear"]},
                "distrust_root": {"type": "string", "enum": ["prior_bad_experience","felt_dismissed_not_listened","racism_discrimination","cost_billing","misinformation","systemic_historical","privacy","unclear"]},
                "trust_building_strategies": {"type": "array", "items": {"type": "string", "enum": ["validate_acknowledge_experience","nonjudgmental_stance","transparency_explain_reasoning","empathy_emotional_attunement","relationship_continuity","chw_peer_relationship","concrete_advocacy_help","shared_decision_autonomy","cultural_language_concordance","reliability_followthrough","connect_to_trusted_other","other"]}},
                "in_note_engagement_signal": {"type": "string", "enum": ["re_engaged_accepted","agreed_followup","partial","declined_disengaged","unclear"]},
            }},
        "evidence_quotes": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["field", "quote"],
            "properties": {"field": {"type": "string"}, "quote": {"type": "string"}}}},
    },
}

PROMPT = """You are a qualitative health-services researcher coding a Medicaid care-team clinical note against a fixed codebook. The note is documentation written by a Waymark staff member (nurse, pharmacist, social worker, or community health worker), NOT a verbatim transcript. Code only what the note documents; do not infer beyond the text.

Decide two things, each independently:
1. is_vaccine_hesitancy: did a patient/caregiver express hesitancy, reluctance, refusal, or unresolved concern about ANY vaccine in this encounter? (A routine "vaccine given, no issues" is NOT hesitancy.)
2. is_provider_distrust: did the patient express distrust/suspicion toward a provider, the health system, government, pharma, insurer, or medicine generally (e.g., feeling dismissed, prior bad experience, "they don't listen", discrimination)? (General frustration with logistics alone is NOT distrust.)

If is_vaccine_hesitancy, fill "vaccine" (else null):
 - hesitancy_driver: the patient's main reason (maps to 3C/5C model).
 - clinician_strategies: which communication moves the STAFF documented using. Definitions:
   presumptive_recommendation = announces it's due/recommended ("you're due for your flu shot today");
   participatory_recommendation = open-ended ("what would you like to do about the vaccine?");
   motivational_interviewing = elicit-provide-elicit, reflective listening, explicit autonomy support;
   announce_and_facilitate = recommends AND removes a barrier (offers same-day, schedules, arranges transport/pharmacy);
   address_specific_concern = directly answers the named worry; information_education_only = provides facts/risk info with no other move;
   personal_recommendation_endorsement = staff shares own recommendation/experience; pursue_after_resistance = re-recommends after an initial no;
   respect_defer_followup = accepts declination, plans to revisit; elicit_and_validate_concern = names and validates the concern before informing.
 - in_note_outcome: what happened by the end of the note.

If is_provider_distrust, fill "distrust" (else null):
 - distrust_target, distrust_root.
 - trust_building_strategies the STAFF documented using. Definitions:
   validate_acknowledge_experience = names/validates the prior harm or feeling; nonjudgmental_stance; transparency_explain_reasoning = explains the "why";
   empathy_emotional_attunement; relationship_continuity = leverages an ongoing relationship; chw_peer_relationship = a CHW/peer's existing rapport is used;
   concrete_advocacy_help = solves a tangible problem (SDOH, ride, bill, appointment) to earn trust; shared_decision_autonomy = power-sharing;
   cultural_language_concordance; reliability_followthrough = did what they previously promised; connect_to_trusted_other = warm handoff to someone trusted.
 - in_note_engagement_signal: did the patient re-engage/agree/decline by the end.

evidence_quotes: for EVERY positive flag and EACH strategy/driver you assign, include at least one quote copied VERBATIM (exact substring) from the note, with "field" naming what it supports (e.g., "is_vaccine_hesitancy", "clinician_strategies:announce_and_facilitate"). Quotes must be exact substrings of the note text. Do not paraphrase. If you cannot find a verbatim quote, do not assign that code.

Return ONLY the tool call. Empty/false flags with empty evidence_quotes is valid.

NOTE TEXT:
\"\"\"
{note_text}
\"\"\""""


def strip_html(t):
    if t is None or (isinstance(t, float) and pd.isna(t)):
        return ""
    return WS_RE.sub(" ", HTML_TAG_RE.sub(" ", str(t))).strip()


def backoff(client, **kw):
    import anthropic
    delay, last = 2.0, None
    for _ in range(6):
        try:
            return client.messages.create(**kw)
        except (anthropic.RateLimitError, anthropic.InternalServerError) as e:
            last = e; time.sleep(delay + random.uniform(0, 1)); delay = min(delay * 2, 30)
        except anthropic.APIStatusError as e:
            if getattr(e, "status_code", None) in (429, 529):
                last = e; time.sleep(delay + random.uniform(0, 1)); delay = min(delay * 2, 30); continue
            raise
    raise last


def cache_load():
    return json.loads(CACHE_FILE.read_text()) if CACHE_FILE.exists() else {}


def cache_save(c):
    tmp = CACHE_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(c, default=str))
    tmp.replace(CACHE_FILE)


def ckey(nid, upd):
    return f"{nid}|{upd}"


def guard_quotes(data, note_lc):
    """Keep only evidence quotes that are exact substrings of the note."""
    kept, dropped = [], 0
    for q in data.get("evidence_quotes") or []:
        quote = (q.get("quote") or "").strip()
        if quote and quote.lower() in note_lc:
            kept.append({"field": q.get("field", ""), "quote": quote[:400]})
        else:
            dropped += 1
    data["evidence_quotes"] = kept
    data["_dropped_quotes"] = dropped
    # require >=1 verified quote to trust a positive flag
    fields = " ".join(k["field"].lower() for k in kept)
    if data.get("is_vaccine_hesitancy") and "vaccine_hesitancy" not in fields and "clinician_strategies" not in fields and "hesitancy" not in fields:
        data["_vax_unsupported"] = True
    if data.get("is_provider_distrust") and "distrust" not in fields and "trust_building" not in fields:
        data["_distrust_unsupported"] = True
    return data


def extract(client, note_text, nid):
    prompt = PROMPT.replace("{note_text}", note_text[:INPUT_CHAR_CAP])
    try:
        msg = backoff(client, model=MODEL, max_tokens=2000,
                      tools=[{"name": "emit_codes", "description": "Emit the coded communicative-practice fields for this note.", "input_schema": SCHEMA}],
                      tool_choice={"type": "tool", "name": "emit_codes"},
                      messages=[{"role": "user", "content": prompt}])
        data = next((b.input for b in msg.content if getattr(b, "type", None) == "tool_use"), None)
        if data is None:
            raise ValueError("no tool_use block")
        data = guard_quotes(dict(data), note_text.lower())
        data.update(status="ok", model=MODEL,
                    input_tokens=msg.usage.input_tokens, output_tokens=msg.usage.output_tokens,
                    truncated=len(note_text) > INPUT_CHAR_CAP)
        return data
    except Exception as e:
        return {"status": "error", "error": str(e)[:200], "error_type": type(e).__name__,
                "is_vaccine_hesitancy": None, "is_provider_distrust": None, "evidence_quotes": []}


def discover(eng):
    sql = f"""
      WITH c AS (
        SELECT "id" AS note_id, "updatedAt" AS updated_at, "patientId" AS patient_id,
               "dateOfEncounter"::date AS enc_date, "encounterType"::text AS encounter_type,
               "metWith" AS met_with, "providerCbo" AS provider_cbo, "contactType"::text AS contact_type,
               "createdByWaymarkerId" AS author_id,
               COALESCE(NULLIF("noteV2",''),"note") AS t
        FROM public."EncounterNote"
        WHERE "dateOfEncounter" >= '2023-01-01' AND "dateOfEncounter" < '2026-06-07'
          AND "deleted" IS NOT TRUE AND "published" = true
      )
      SELECT note_id, updated_at, patient_id, enc_date, encounter_type, met_with,
             provider_cbo, contact_type, author_id, t AS note_html,
             (({VAX}) AND ({HES})) AS kw_vax_hesitancy, ({DIST}) AS kw_distrust
      FROM c
      WHERE (({VAX}) AND ({HES})) OR ({DIST})
    """
    return query(eng, sql)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot", type=int, default=0, help="deterministic stratified pilot of N notes")
    ap.add_argument("--full", action="store_true")
    args = ap.parse_args()

    import anthropic
    client = anthropic.Anthropic()
    eng = lighthouse("prod")

    print(f"[{dt.datetime.now():%H:%M:%S}] discovering candidate notes ...", flush=True)
    df = discover(eng)
    df["note_text"] = df["note_html"].map(strip_html)
    df = df[df["note_text"].str.len() >= 40].reset_index(drop=True)
    print(f"  candidates: {len(df)}  (kw_vax_hesitancy={int(df.kw_vax_hesitancy.sum())}, kw_distrust={int(df.kw_distrust.sum())})")

    if args.pilot:
        # deterministic stratified: half vax-hesitancy, half distrust
        vax = df[df.kw_vax_hesitancy].sample(min(args.pilot // 2, int(df.kw_vax_hesitancy.sum())), random_state=SEED)
        rest = df.drop(vax.index)
        dist = rest[rest.kw_distrust].sample(min(args.pilot - len(vax), int(rest.kw_distrust.sum())), random_state=SEED)
        work = pd.concat([vax, dist]).reset_index(drop=True)
        print(f"  PILOT: {len(work)} notes ({len(vax)} vax-hesitancy, {len(dist)} distrust)")
    else:
        work = df

    cache = cache_load()
    todo = [r for _, r in work.iterrows() if ckey(r.note_id, r.updated_at) not in cache]
    todo = todo[:MAX_NOTES]
    est_in = sum(min(len(r.note_text), INPUT_CHAR_CAP) for r in todo) / 3.5  # ~chars/token
    # sonnet pricing ~ $3/M in, $15/M out; assume ~400 out tokens/note
    est_cost = est_in / 1e6 * 3 + len(todo) * 400 / 1e6 * 15
    print(f"  to code: {len(todo)} (cached: {len(work) - len(todo)})  est_cost ~ ${est_cost:.2f}  model={MODEL}")
    if not todo:
        print("  nothing to do."); return

    t0 = time.time()
    for i, r in enumerate(todo, 1):
        res = extract(client, r.note_text, r.note_id)
        res.update(note_id=r.note_id, patient_id=r.patient_id, enc_date=str(r.enc_date),
                   encounter_type=r.encounter_type, met_with=r.met_with, provider_cbo=r.provider_cbo,
                   contact_type=r.contact_type, author_id=r.author_id,
                   kw_vax_hesitancy=bool(r.kw_vax_hesitancy), kw_distrust=bool(r.kw_distrust))
        cache[ckey(r.note_id, r.updated_at)] = res
        if i % 10 == 0 or i == len(todo):
            cache_save(cache)
            rate = i / (time.time() - t0)
            print(f"  [{i}/{len(todo)}] {rate:.1f}/s  ok={sum(1 for v in cache.values() if v.get('status')=='ok')}", flush=True)
    cache_save(cache)
    errs = sum(1 for v in cache.values() if v.get("status") == "error")
    print(f"[{dt.datetime.now():%H:%M:%S}] done. cache={len(cache)} errors={errs}  -> {CACHE_FILE}")


if __name__ == "__main__":
    main()
