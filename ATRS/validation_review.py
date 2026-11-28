"""Prepare review forms, compare completed independent reviews and score resolved codes.

Prepare forms (supplied DVLA rows are prefilled, pending confirmation):
  python validation_review.py --prepare-review-forms --output reviewer_forms
Display the two supplied rows:
  python validation_review.py --show-review-examples
Analyze completed forms (use actual file paths and a fresh output directory):
  python validation_review.py --reviewer-a reviewer_forms/dheeraj_review.csv \
    --reviewer-b reviewer_forms/faith_review.csv --machine RESULTS/audit/machine_candidates_NOT_HUMAN_CODES.csv \
    --attest-independent-human-reviews --output validation_first_review

Each reviewer completes all record-variable rows, confirms their actual dates,
and changes review_status from pending to completed after reviewing each row.
The attestation flag is the user's declaration, not software proof of independence.
Do not use it for copied, AI-only or unfinished reviews. Supplied rows are drafts,
not evidence that either full independent review has been completed.
"""
import argparse
from contextlib import contextmanager
import csv
from datetime import date
import json
import math
from pathlib import Path
import re
import tempfile
import unicodedata

import pandas as pd

FEATURES = ['channel', 'requirements', 'reviewer', 'scope', 'timing', 'remedy', 'escalation']
STATES = ['present', 'not_disclosed', 'explicitly_absent', 'not_applicable', 'unclear']
CATEGORIES = {
    **{name: STATES for name in FEATURES + ['routine_oversight', 'citizen_review', 'traceable_pathway', 'response_timing', 'filing_timing']},
    'eligibility': ['include', 'exclude', 'unclear'],
    'decision_role': ['determine', 'recommend', 'prioritize', 'mixed', 'internal_or_information', 'unclear'],
    'rationale': ['human_final_decision', 'ordinary_process', 'procedure_described', 'explained_nonapplicability', 'unexplained_nonapplicability', 'missing', 'other_or_unclear'],
    'consistency': ['consistent', 'inconsistent', 'unclear', 'not_applicable'],
}
KEY = ['record_id', 'variable']
MACHINE_FEATURES = FEATURES + ['routine_oversight', 'citizen_review']

# Names/date used to prepare forms; confirm the actual date of each judgment.
REVIEWER_A_ID = 'dheeraj'
REVIEWER_B_ID = 'faith'
REVIEW_DATE = '2026-11-27'

# Supplied AI-assisted draft rows; user-reported statuses are retained as provenance.
# No duplicate keys and no automatic assertion of independent human completion.
DHEERAJ_DVLA_REVIEW = {'record_id': '00de9758-2f8c-4adb-9c9a-ff57cb2d50a0',
 'variable': 'channel',
 'value': 'present',
 'evidence': 'If a licence holder has extra medical evidence thats not been considered as part of '
             'the licensing decision they can appeal in writing directly to DVLA for further '
             'consideration.',
 'source_url': 'https://www.gov.uk/algorithmic-transparency-records/dvla-drivers-medical-casework-system',
 'rationale_note': 'The record explicitly allows licence holders to challenge the licensing '
                   'decision by writing directly to DVLA when they have additional medical '
                   'evidence. This identifies a written channel for initiating reconsideration, so '
                   'I coded channel as present. This passage does not establish a filing deadline '
                   'or response time.',
 'reviewer_id': 'dheeraj',
 'reviewed_date': '2026-11-27',
 'user_reported_independence': 'success',
 'user_reported_status': 'user_adopted_ai_assisted_draft',
 'review_status': 'pending_confirmation',
 'independence_verified_by_software': False}

FAITH_DVLA_REVIEW = {'record_id': '00de9758-2f8c-4adb-9c9a-ff57cb2d50a0',
 'variable': 'channel',
 'value': 'present',
 'evidence': 'they must contact their local magistrate court in England and Wales, or Sheriff’s '
             'court in Scotland',
 'source_url': 'https://www.gov.uk/algorithmic-transparency-records/dvla-drivers-medical-casework-system',
 'reviewer_id': 'faith',
 'reviewed_date': '2026-11-27',
 'rationale_note': 'The record gives drivers a way to challenge a licensing decision even when '
                   'they have no new medical evidence. It identifies the court they should contact '
                   'based on where they live and tells them to notify DVLA. This provides a '
                   'concrete step for starting an appeal, so I coded channel as present.',
 'user_reported_independence': 'success',
 'user_reported_status': 'done',
 'review_status': 'pending_confirmation',
 'independence_verified_by_software': False}

def normalize(text):
    return ' '.join(str(text).split())


def reviewer_identity(text):
    return normalize(unicodedata.normalize('NFKC', str(text))).casefold()


def read_csv_strings(path):
    # pandas otherwise silently renames repeated column headers with .1 suffixes.
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        columns = next(csv.reader(stream), [])
    if not columns or len(columns) != len(set(columns)):
        raise ValueError(f'{path} has missing or duplicate column headers')
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding='utf-8-sig')


def validate_date(value, context):
    if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', value):
        raise ValueError(f'Review date must be a nonblank YYYY-MM-DD date for {context}')
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f'Invalid review date for {context}: {value!r}') from exc


def read_context(path):
    reference = read_csv_strings(path)
    required = {'record_id', 'source_url', 'full_text', 'words', 'stage', 'version'}
    missing = sorted(required - set(reference.columns))
    if missing:
        raise ValueError(f'Context is missing required columns: {missing}')
    if reference.empty:
        raise ValueError('Context must contain at least one record')
    for column in ['record_id', 'source_url', 'full_text']:
        if reference[column].str.strip().eq('').any():
            raise ValueError(f'Context {column} must be nonblank')
    if reference.record_id.ne(reference.record_id.str.strip()).any():
        raise ValueError('Context record IDs must not have surrounding whitespace')
    if reference.record_id.duplicated().any():
        raise ValueError('Context contains duplicate record IDs')
    counts = pd.to_numeric(reference.words, errors='coerce')
    if any(pd.isna(n) or not math.isfinite(float(n)) or n < 0 or n > 2**63 - 1 or n != int(n) for n in counts):
        raise ValueError('Context words must contain finite nonnegative integer counts')
    reference['words'] = counts.astype('int64')
    return reference.set_index('record_id')


def check_review_status(codes, path, partial):
    # Legacy files without status columns remain supported, with explicit run-level attestation.
    if 'review_status' in codes:
        status = codes.review_status.map(reviewer_identity)
        if not status.isin(['completed', 'complete']).all():
            raise ValueError(f'{path} contains pending/draft review_status; confirm each human-reviewed row as completed')
    if 'review_type' in codes:
        if codes.review_type.str.contains(r'draft|training|example', case=False, regex=True).any():
            raise ValueError(f'{path} contains draft or training review_type labels')
    if 'human_verification_status' in codes:
        status = codes.human_verification_status.map(reviewer_identity)
        if not status.isin(['verified', 'confirmed', 'completed', 'complete']).all():
            raise ValueError(f'{path} has pending human verification')
    if not partial and 'independent_human_review' in codes:
        status = codes.independent_human_review.map(reviewer_identity)
        if not status.isin(['true', 'yes', 'attested']).all():
            raise ValueError(f'{path} is not labelled as an attested independent human review')
    if 'example_only' in codes:
        if codes.example_only.map(reviewer_identity).isin(['true', 'yes', '1']).any():
            raise ValueError(f'{path} contains example-only rows')


def read_codes(path, expected, sources, partial=False):
    codes = read_csv_strings(path)
    required = KEY + ['value', 'evidence', 'source_url', 'rationale_note', 'reviewer_id', 'reviewed_date']
    if not set(required).issubset(codes.columns):
        raise ValueError(f'{path} is missing required columns')
    if codes.duplicated(KEY).any():
        raise ValueError(f'{path} contains duplicate record and variable pairs')
    keys = set(map(tuple, codes[KEY].to_numpy()))
    if (not partial and keys != expected) or not keys.issubset(expected):
        raise ValueError(f'{path} has incomplete or unexpected review coverage')
    check_review_status(codes, path, partial)
    codes['reviewer_id'] = codes.reviewer_id.map(reviewer_identity)
    for row in codes.itertuples():
        if row.value not in CATEGORIES[row.variable]:
            raise ValueError(f'Invalid or unfinished code for {row.record_id} {row.variable}')
        if not row.reviewer_id or not row.rationale_note.strip():
            raise ValueError('Every code requires a reviewer identity and rationale')
        validate_date(row.reviewed_date, f'{row.record_id} {row.variable}')
        if row.evidence and normalize(row.evidence) not in normalize(sources.loc[row.record_id, 'full_text']):
            raise ValueError('Evidence must be an exact excerpt from the archived record')
        if row.value not in ['not_disclosed', 'missing', 'unclear'] and not row.evidence.strip():
            raise ValueError('Substantive judgments require source evidence')
        source_url = sources.loc[row.record_id, 'source_url']
        if row.source_url != source_url and not row.source_url.startswith(source_url + '#'):
            raise ValueError('Source URL must identify the matching record or its section')
    return codes


def read_machine(path, expected_records):
    machine = read_csv_strings(path)
    required = ['record_id'] + MACHINE_FEATURES
    if not set(required).issubset(machine.columns):
        raise ValueError(f'{path} is missing required machine columns')
    if machine.record_id.duplicated().any():
        raise ValueError(f'{path} contains duplicate machine record IDs')
    if set(machine.record_id) != set(expected_records):
        raise ValueError(f'{path} has incomplete or unexpected machine record coverage')
    for feature in MACHINE_FEATURES:
        invalid = ~machine[feature].isin(['detected', 'not_detected'])
        if invalid.any():
            row = machine.loc[invalid].iloc[0]
            raise ValueError(f'Invalid machine label for {row.record_id} {feature}: {row[feature]!r}; expected detected or not_detected')
    return machine.set_index('record_id')


@contextmanager
def new_output_directory(output):
    """Publish a new output directory only after all files have been written."""
    destination = Path(output)
    if destination.exists():
        raise FileExistsError(f'Output already exists: {destination}; use a new directory')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.validation-', dir=destination.parent) as temporary:
        staged = Path(temporary) / 'results'
        staged.mkdir()
        yield staged
        if destination.exists():
            raise FileExistsError(f'Output already exists: {destination}; use a new directory')
        staged.rename(destination)


def prepare_review_forms(context, output):
    """Prepare complete form structures; supplied DVLA judgments remain pending."""
    reference = read_context(context)
    validate_date(REVIEW_DATE, 'configured form date')
    names = [reviewer_identity(REVIEWER_A_ID), reviewer_identity(REVIEWER_B_ID)]
    if not all(names) or len(set(names)) != 2:
        raise ValueError('Configure two distinct nonblank reviewer identities')
    supplied = {reviewer_identity(row['reviewer_id']): row
                for row in [DHEERAJ_DVLA_REVIEW, FAITH_DVLA_REVIEW]}
    forms = []
    for reviewer_id in names:
        seed = supplied.get(reviewer_id)
        if seed and seed['record_id'] in reference.index:
            record = reference.loc[seed['record_id']]
            if normalize(seed['evidence']) not in normalize(record.full_text):
                raise ValueError('Supplied DVLA evidence does not match the archived record')
            if seed['source_url'] != record.source_url:
                raise ValueError('Supplied DVLA URL does not match the context record')
            validate_date(seed['reviewed_date'], f'supplied {reviewer_id} row')
        rows = []
        for record_id, record in reference.iterrows():
            for variable, allowed in CATEGORIES.items():
                row = {
                    'record_id': record_id, 'title': record.get('title', ''),
                    'variable': variable, 'allowed_values': ' | '.join(allowed),
                    'value': '', 'evidence': '', 'source_url': record.source_url,
                    'rationale_note': '', 'reviewer_id': reviewer_id,
                    'reviewed_date': REVIEW_DATE, 'review_status': 'pending',
                    'ai_assistance': '',
                }
                if seed and (record_id, variable) == (seed['record_id'], seed['variable']):
                    for field in ['value', 'evidence', 'source_url', 'rationale_note', 'reviewed_date']:
                        row[field] = seed[field]
                    row['ai_assistance'] = 'user-supplied AI-assisted draft; verify independently'
                rows.append(row)
        forms.append((reviewer_id, pd.DataFrame(rows)))
    with new_output_directory(output) as destination:
        for reviewer_id, form in forms:
            form.to_csv(destination / f'{reviewer_id}_review.csv', index=False, encoding='utf-8-sig')
        (destination / 'HOW_TO_COMPLETE.txt').write_text(
            'Each reviewer must assess every record-variable row independently.\n'
            'The two supplied DVLA channel rows are prefilled drafts, pending confirmation.\n'
            'Fill value, exact evidence when required and rationale_note; confirm the actual reviewed_date.\n'
            'After reviewing each row, set review_status to completed. Keep original drafts for provenance.\n'
            'A prefilled date is not proof that a review happened on that date.\n'
            'Preserve genuine AI-assistance disclosure. Do not copy one reviewer file to make the other.\n'
            'Only use --attest-independent-human-reviews when both full reviews really are complete and independent.\n',
            encoding='utf-8')
    print(f'Forms prepared in {output}: {len(reference) * len(CATEGORIES)} rows per reviewer.')
    print('Supplied DVLA rows are prefilled; all rows remain pending human confirmation.')


def run(args):
    reference = read_context(args.context)
    expected = {(rid, var) for rid in reference.index for var in CATEGORIES}
    a = read_codes(args.reviewer_a, expected, reference)
    b = read_codes(args.reviewer_b, expected, reference)
    if len(set(a.reviewer_id)) != 1 or len(set(b.reviewer_id)) != 1 or set(a.reviewer_id) & set(b.reviewer_id):
        raise ValueError('Use two distinct reviewers, each consistently identified')
    machine = read_machine(args.machine, reference.index)
    if not getattr(args, 'attest_independent_human_reviews', False):
        raise ValueError('Analysis requires --attest-independent-human-reviews: confirm both full reviews were completed independently by people')
    joined = a.merge(b, on=KEY, suffixes=('_a', '_b'), validate='one_to_one')
    disagreements = joined[joined.value_a.ne(joined.value_b)]
    required = set(map(tuple, disagreements[KEY].to_numpy()))
    unresolved = len(required)
    final = a.copy()
    if args.adjudication:
        decisions = read_codes(args.adjudication, expected, reference, partial=True)
        if set(map(tuple, decisions[KEY].to_numpy())) != required:
            raise ValueError('Adjudication must resolve exactly all disagreements')
        final = final.set_index(KEY)
        final.update(decisions.set_index(KEY))
        final = final.reset_index()
        unresolved = 0
    with new_output_directory(args.output) as destination:
        agreement = []
        for variable, group in joined.groupby('variable'):
            observed = group.value_a.eq(group.value_b).mean()
            pa = group.value_a.value_counts(normalize=True)
            pb = group.value_b.value_counts(normalize=True)
            chance = sum(pa.get(k, 0) * pb.get(k, 0) for k in CATEGORIES[variable])
            agreement.append({'variable': variable, 'n': len(group), 'agreement': observed,
                              'cohen_kappa': (observed - chance) / (1 - chance) if chance < 1 else None})
        pd.DataFrame(agreement).to_csv(destination / 'agreement_before_adjudication.csv', index=False)
        disagreements = joined[joined.value_a.ne(joined.value_b)]
        disagreements.to_csv(destination / 'disagreements.csv', index=False)
        required = set(map(tuple, disagreements[KEY].to_numpy()))
        template = a.merge(disagreements[KEY], on=KEY)
        template[['value', 'evidence', 'rationale_note', 'reviewer_id', 'reviewed_date']] = ''
        template['review_status'] = 'pending'
        for column in ['human_verification_status', 'independent_human_review']:
            if column in template.columns:
                template[column] = 'pending'
        template.to_csv(destination / 'adjudication_template.csv', index=False)
        if unresolved == 0:
            final.to_csv(destination / 'resolved_codes.csv', index=False)
            wide = final.pivot(index='record_id', columns='variable', values='value')
            metrics = []
            for feature in MACHINE_FEATURES:
                valid = wide.eligibility.eq('include') & wide[feature].isin(['present', 'not_disclosed', 'explicitly_absent'])
                y = wide.loc[valid, feature].eq('present')
                pred = machine.loc[y.index, feature].eq('detected')
                tp, fp, fn, tn = int((y & pred).sum()), int((~y & pred).sum()), int((y & ~pred).sum()), int((~y & ~pred).sum())
                metrics.append({'variable': feature, 'evaluated_records': len(y), 'excluded_or_unresolved_records': len(wide) - len(y),
                                'tp': tp, 'fp': fp, 'fn': fn, 'tn': tn,
                                'precision': tp / (tp + fp) if tp + fp else None,
                                'recall': tp / (tp + fn) if tp + fn else None,
                                'f1': 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None})
            pd.DataFrame(metrics).to_csv(destination / 'semantic_performance.csv', index=False)
            prevalence = []
            for feature in FEATURES + ['traceable_pathway', 'response_timing', 'filing_timing']:
                eligible = wide[wide.eligibility.eq('include')]
                applicable = eligible[feature].isin(['present', 'not_disclosed', 'explicitly_absent'])
                numerator = int(eligible.loc[applicable, feature].eq('present').sum())
                denominator = int(applicable.sum())
                prevalence.append({'variable': feature, 'eligible': len(eligible), 'applicable_resolved_n': denominator,
                                   'present_n': numerator, 'percent': 100 * numerator / denominator if denominator else None,
                                   'unclear_n': int(eligible[feature].eq('unclear').sum()),
                                   'not_applicable_n': int(eligible[feature].eq('not_applicable').sum())})
            pd.DataFrame(prevalence).to_csv(destination / 'validated_prevalence.csv', index=False)
            # Every substantive comparison uses human eligibility and human-coded variables.
            eligible = wide[wide.eligibility.eq('include')].copy()
            eligible['present_elements'] = eligible[FEATURES].eq('present').sum(axis=1)
            eligible['applicable_resolved_elements'] = eligible[FEATURES].isin(['present', 'not_disclosed', 'explicitly_absent']).sum(axis=1)
            eligible.join(reference[['words', 'stage', 'version']]).to_csv(destination / 'validated_records.csv')
            wide.eligibility.value_counts().rename_axis('eligibility').reset_index(name='records').to_csv(destination / 'screening_counts.csv', index=False)
            eligible.groupby(['decision_role', 'rationale', 'consistency'], dropna=False).size().reset_index(name='records').to_csv(destination / 'RQ2_validated_rationales.csv', index=False)
            role_rows = []
            for role, group in eligible.groupby('decision_role'):
                for feature in FEATURES:
                    applicable = group[feature].isin(['present', 'not_disclosed', 'explicitly_absent'])
                    denominator = int(applicable.sum())
                    numerator = int(group.loc[applicable, feature].eq('present').sum())
                    role_rows.append({'role': role, 'variable': feature, 'role_n': len(group),
                                      'applicable_resolved_n': denominator, 'present_n': numerator,
                                      'percent': 100 * numerator / denominator if denominator else None})
            pd.DataFrame(role_rows, columns=['role', 'variable', 'role_n', 'applicable_resolved_n', 'present_n', 'percent']).to_csv(destination / 'RQ3_validated_roles.csv', index=False)
            length_data = eligible.join(reference[['words']])
            length_data['words'] = pd.to_numeric(length_data.words, errors='raise')
            complete = length_data[length_data.applicable_resolved_elements.eq(7)]
            rho = complete.words.rank().corr(complete.present_elements.rank()) if len(complete) >= 5 and complete.words.nunique() > 1 and complete.present_elements.nunique() > 1 else None
            pd.DataFrame([{'eligible_n': len(eligible), 'all_seven_applicable_resolved_n': len(complete),
                           'spearman_rho': rho, 'interpretation': 'Descriptive complete-case association with average ranks and no causal interpretation'}]).to_csv(destination / 'RQ4_validated_length.csv', index=False)
            eligible.groupby(['routine_oversight', 'citizen_review', 'traceable_pathway'], dropna=False).size().reset_index(name='records').to_csv(destination / 'RQ5_validated_review_states.csv', index=False)
        (destination / 'validation_status.json').write_text(json.dumps({
            'two_completed_review_files': True,
            'reviewer_a': a.reviewer_id.iloc[0], 'reviewer_b': b.reviewer_id.iloc[0],
            'independence_attested_by_user': True,
            'independence_verified_by_software': False,
            'unresolved_disagreements': unresolved,
            'resolved_codes_exported': unresolved == 0,
            'journal_readiness': 'Requires author interpretation, literature assessment and manuscript review',
        }, indent=2), encoding='utf-8')
    print(f'Analysis saved to {args.output}. Unresolved disagreements {unresolved}.')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--prepare-review-forms', action='store_true')
    modes.add_argument('--show-review-examples', action='store_true')
    parser.add_argument('--reviewer-a')
    parser.add_argument('--reviewer-b')
    parser.add_argument('--context', default='validation/source_context.csv')
    parser.add_argument('--machine')
    parser.add_argument('--adjudication')
    parser.add_argument('--output')
    parser.add_argument('--attest-independent-human-reviews', action='store_true',
                        help='Declare that both complete files are genuine independent human reviews')
    args = parser.parse_args()
    if args.show_review_examples:
        print(json.dumps({'dheeraj': DHEERAJ_DVLA_REVIEW, 'faith': FAITH_DVLA_REVIEW}, indent=2))
        return
    if not args.output:
        parser.error('--output is required for form preparation or analysis')
    try:
        if args.prepare_review_forms:
            prepare_review_forms(args.context, args.output)
        else:
            if not all([args.reviewer_a, args.reviewer_b, args.machine]):
                parser.error('--reviewer-a, --reviewer-b and --machine are required for analysis')
            run(args)
    except (ValueError, OSError) as exc:
        parser.exit(2, f'Error: {exc}\n')


if __name__ == '__main__':
    main()
