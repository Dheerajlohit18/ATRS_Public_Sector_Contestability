# Independent documentary validation

Revision proposed on 27 November 2026. Both reviewers independently assess all 153 frozen records. This full-corpus design expands the shared chat recommendation to sample flagged and unflagged cases. It includes both without a sampling-weight adjustment. The source_context.csv file contains archived text with no machine predictions. Keep machine results and the other reviewer file out of the independent coding workspace until both reviews are locked.

Pilot ten records to clarify the guide. Record every definition change in a dated log, freeze a version, and independently recode pilot records using the frozen guide. Retain the original pilot forms. Code the complete census after this step. Authors must attest that two distinct people actually completed independent reviews. Blank forms contain no completed judgments.

Each row requires value, reviewer_id, reviewed_date in YYYY-MM-DD format, source_url and rationale_note. For substantive judgments, copy an exact evidence excerpt from the archived record and use its section URL. For not_disclosed, missing or unclear, explain the search and uncertainty. External live guidance belongs in a separate contextual analysis. Do not use it to complete frozen-record codes.

## Eligibility and decision role

Eligibility include means the published description indicates that the system determines, recommends or prioritizes decisions about identifiable individuals. Exclude means internal productivity, general information or other use without that role. Unclear retains insufficient information. Keep every record in the lexical census. Use include records for the substantive documentary analysis and show excluded and unclear totals.

Decision role determine means the system sets the relevant outcome. Recommend means it advises a human decision maker. Prioritize means it ranks, triages or routes individual cases. Mixed means more than one role is documented. Internal_or_information covers clearly different uses. Unclear means the record does not support a role assignment. Do not infer a role from a keyword alone.

## Procedural states

Use present only when the record explicitly describes the relevant procedure for an affected person. Not_disclosed means the record gives insufficient procedural information. Explicitly_absent requires an express statement that the relevant procedure is unavailable. Not_applicable requires a documented reason and a rationale note explaining why it applies to this system. Unclear retains conflicting or ambiguous evidence. Absence of a keyword cannot determine a semantic code.

Channel is a specified method through which an affected person can initiate a challenge to an algorithm-assisted decision. A generic helpdesk address needs an explicit connection to that purpose.

Requirements identify what the person must submit, such as evidence, reasons, identification or a form, to initiate the challenge.

Reviewer identifies a person, role or body responsible for examining the affected person's challenge. Routine staff checking of outputs alone does not establish this indicator.

Scope identifies what that review can examine, such as the decision, evidence, eligibility assessment or use of algorithmic output.

Timing identifies a documented filing deadline or review response interval tied to the challenge procedure. Also code response_timing and filing_timing separately. A filing limit cannot be described as a promised response time. Record the interval and its trigger in rationale_note.

Remedy describes a possible corrective outcome of the challenge, such as amendment, reversal, reassessment or compensation. Generic accuracy improvements do not supply evidence.

Escalation identifies a further challenge route after initial review, such as an independent reviewer or tribunal. Retain the stated route without deciding its legal adequacy.

## Oversight and linked pathway

Routine_oversight concerns ordinary staff checking, supervision or override of outputs before or during decision making.

Citizen_review requires that an affected person can initiate a challenge or request review of the relevant decision. General user capability and phrases such as affordability challenges do not establish this status.

Traceable_pathway requires an explicit connection between an initiation channel, a reviewing actor and the scope of that review, for the same affected person and decision context. Mere co-occurrence of three unrelated passages is insufficient. Present describes a documented connection. It does not establish practical effectiveness. Explain linked passages in rationale_note and quote a representative exact passage in evidence. Timing, requirements, remedy and escalation remain separately coded.

## Appeals rationale and consistency

Rationale categories are human_final_decision, ordinary_process, procedure_described, explained_nonapplicability, unexplained_nonapplicability, missing and other_or_unclear. Use the main stated explanation and record any secondary explanation in notes. Generic claims that a human decides do not establish a citizen-initiated route.

Consistency is a documentary judgment about whether the record's appeals explanation fits its described decision role. Consistent requires a reasoned alignment, inconsistent requires a specific contradiction, unclear retains insufficient information and not_applicable applies when there is no nonapplicability explanation to assess. No legal-compliance conclusion follows.

## Agreement and adjudication

Lock both complete files before comparison. Save raw files with hashes. Run validation_review.py to produce per-variable raw agreement, Cohen kappa, the disagreement log and an adjudication template. Undefined kappa remains blank when both marginals are constant. Low agreement requires examining definitions and potential recoding. No cutoff guarantees validity.

Resolve every disagreement using a distinct adjudication record with identity, date, source excerpt and reason. The script produces adjudicated prevalence with applicable resolved denominators, explicit unclear and not-applicable counts, and lexical precision, recall and F1 for eligible resolved cases. Report all exclusions and confusion counts. An undefined metric remains blank. Sampling confidence intervals are unnecessary for the fully coded finite corpus. Coding uncertainty and selective register coverage remain substantive limitations.

For RQ2, compare adjudicated rationale and consistency with human-coded role using evidence cases. For RQ3, use human roles and show sparse groups and unclear totals. For RQ4, use validated element totals and applicability counts, keeping length correlations descriptive. For RQ5, distinguish routine_oversight from citizen_review and report traceable_pathway with source-linked cases. Keep validated tables distinct from lexical outputs through filenames and explicit captions.

## Running the analysis

The reviewer_forms directory contains separate Dheeraj and Faith Excel forms with 2,448 rows each and matching CSV inputs. The author confirmed completion for both reviewers on 27 November 2026. Both forms started with the same suggested codes, so their observed agreement describes the submitted forms. The original blank CSVs are retained in validation.

From the extracted project directory run the following command after both files are complete. Replace RESULTS_DIRECTORY with the actual dated result directory.

```bash
python validation_review.py --reviewer-a reviewer_forms/dheeraj_review.csv --reviewer-b reviewer_forms/faith_review.csv --machine RESULTS_DIRECTORY/audit/machine_candidates_NOT_HUMAN_CODES.csv --attest-independent-human-reviews --output validation_first_review
```

Resolve disagreement rows in the generated adjudication_template.csv. Run the same command with --adjudication validation_first_review/adjudication_template.csv and a fresh --output validation_resolved directory. Preserve both output directories. The software checks coverage and evidence traceability. Actual reviewer independence requires author attestation.
