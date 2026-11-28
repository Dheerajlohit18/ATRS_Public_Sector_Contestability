import argparse
import ast
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import validation_review as vr


class AdditionalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.context = pd.DataFrame([dict(record_id='synthetic', full_text='Synthetic evidence.',
                                         source_url='https://example.test/record', words='2',
                                         stage='test', version='test')])
        self.reference = self.context.set_index('record_id')
        self.expected = {('synthetic', v) for v in vr.CATEGORIES}
        self.a = pd.DataFrame([dict(record_id='synthetic', variable=v,
                                    value=('include' if v == 'eligibility' else 'missing' if v == 'rationale' else 'unclear'),
                                    evidence='Synthetic evidence.', source_url='https://example.test/record',
                                    rationale_note='Synthetic test only.', reviewer_id='Dheeraj',
                                    reviewed_date='2026-11-27', review_status='completed') for v in vr.CATEGORIES])
        self.machine = pd.DataFrame([dict(record_id='synthetic', **{f:'not_detected' for f in vr.MACHINE_FEATURES})])

    def write(self, frame, name):
        path = self.root / name
        frame.to_csv(path, index=False)
        return path

    def args(self, a=None, b=None, context=None, **extra):
        options = dict(context=self.write(self.context if context is None else context, 'context.csv'),
                       reviewer_a=self.write(self.a if a is None else a, 'a.csv'),
                       reviewer_b=self.write(self.a.assign(reviewer_id='faith') if b is None else b, 'b.csv'),
                       machine=self.write(self.machine, 'machine.csv'),
                       output=self.root / 'out', adjudication=None,
                       attest_independent_human_reviews=True)
        options.update(extra)
        return argparse.Namespace(**options)

    def test_pending_and_ai_draft_statuses_rejected(self):
        variants = [self.a.assign(review_status='pending'), self.a.assign(review_status='done'),
                    self.a.assign(review_type='AI-assisted draft'),
                    self.a.assign(human_verification_status='pending'),
                    self.a.assign(independent_human_review='false'),
                    self.a.assign(example_only='true')]
        for frame in variants:
            with self.subTest(columns=frame.columns.tolist()):
                with self.assertRaises(ValueError):
                    vr.read_codes(self.write(frame, 'review.csv'), self.expected, self.reference)

    def test_completed_assisted_human_review_can_be_labelled_transparently(self):
        frame=self.a.assign(review_type='human review with AI assistance',
                            human_verification_status='verified', independent_human_review='true')
        result=vr.read_codes(self.write(frame,'review.csv'),self.expected,self.reference)
        self.assertEqual(result.reviewer_id.unique().tolist(), ['dheeraj'])

    def test_equivalent_reviewer_identities_rejected(self):
        for name in [' DHEERAJ ', '\tdheeraj\n', 'ＤＨＥＥＲＡＪ']:
            with self.subTest(name=name):
                with self.assertRaisesRegex(ValueError,'distinct reviewers'):
                    vr.run(self.args(b=self.a.assign(reviewer_id=name)))
                self.assertFalse((self.root/'out').exists())

    def test_source_validation_rejects_missing_duplicate_empty_and_invalid_words(self):
        frames=[self.context.drop(columns='stage'),pd.concat([self.context,self.context]),
                self.context.assign(record_id=' '),self.context.assign(record_id=' synthetic '),
                self.context.assign(full_text=''),self.context.assign(source_url=''),self.context.iloc[:0]]
        frames += [self.context.assign(words=v) for v in ['NaN','inf','-1','1.5','words','9223372036854775808']]
        for frame in frames:
            with self.subTest(data=frame.to_dict('records')):
                with self.assertRaises(ValueError):
                    vr.run(self.args(context=frame))
                self.assertFalse((self.root/'out').exists())

    def test_duplicate_csv_headers_rejected(self):
        path=self.root/'duplicates.csv'
        path.write_text('record_id,record_id\nsynthetic,synthetic\n')
        with self.assertRaisesRegex(ValueError,'duplicate column'):
            vr.read_context(path)

    def test_attestation_is_required_and_does_not_create_output(self):
        with self.assertRaisesRegex(ValueError,'attest-independent-human-reviews'):
            vr.run(self.args(attest_independent_human_reviews=False))
        self.assertFalse((self.root/'out').exists())

    def test_invalid_adjudication_does_not_leave_output(self):
        b=self.a.assign(reviewer_id='faith'); b.loc[b.variable.eq('channel'),'value']='present'
        bad=self.a.loc[self.a.variable.eq('remedy')].copy()
        bad['value']='present'
        with self.assertRaisesRegex(ValueError,'exactly all disagreements'):
            vr.run(self.args(b=b,adjudication=self.write(bad,'adjudication.csv')))
        self.assertFalse((self.root/'out').exists())

    def test_write_failure_leaves_no_published_output(self):
        with patch.object(pd.DataFrame, 'to_csv', side_effect=OSError('Synthetic disk failure')):
            with self.assertRaisesRegex(OSError,'disk failure'):
                vr.run(self.args())
        self.assertFalse((self.root/'out').exists())
        self.assertEqual(list(self.root.glob('.validation-*')),[])

    def test_existing_output_is_preserved(self):
        args=self.args(); args.output.mkdir(); marker=args.output/'keep.txt'; marker.write_text('keep')
        with self.assertRaises(FileExistsError):
            vr.run(args)
        self.assertEqual(marker.read_text(),'keep')

    def test_successful_agreement_and_attestation_status(self):
        args=self.args()
        with contextlib.redirect_stdout(io.StringIO()): vr.run(args)
        agreement=pd.read_csv(args.output/'agreement_before_adjudication.csv')
        self.assertEqual(len(agreement),16)
        self.assertTrue(agreement.agreement.eq(1).all())
        status=json.loads((args.output/'validation_status.json').read_text())
        self.assertTrue(status['independence_attested_by_user'])
        self.assertFalse(status['independence_verified_by_software'])
        self.assertEqual(status['reviewer_a'],'dheeraj')

    def test_disagreement_then_successful_adjudication(self):
        a=self.a.copy(); a.loc[a.variable.eq('channel'),'value']='present'
        args=self.args(a=a)
        with contextlib.redirect_stdout(io.StringIO()): vr.run(args)
        self.assertFalse((args.output/'resolved_codes.csv').exists())
        template=pd.read_csv(args.output/'adjudication_template.csv',dtype=str,keep_default_na=False)
        self.assertEqual(len(template),1)
        self.assertEqual(template.review_status.iloc[0],'pending')
        with self.assertRaises(ValueError):
            vr.read_codes(args.output/'adjudication_template.csv',self.expected,self.reference,partial=True)
        template.loc[0,['value','evidence','rationale_note','reviewer_id','reviewed_date','review_status']]=[
            'present','Synthetic evidence.','Synthetic resolution.','adjudicator','2026-11-27','completed']
        args.adjudication=self.write(template,'adjudication.csv');args.output=self.root/'resolved'
        with contextlib.redirect_stdout(io.StringIO()): vr.run(args)
        resolved=pd.read_csv(args.output/'resolved_codes.csv')
        self.assertEqual(resolved.loc[resolved.variable.eq('channel'),'reviewer_id'].iloc[0],'adjudicator')
        metric=pd.read_csv(args.output/'semantic_performance.csv').set_index('variable')
        self.assertEqual(int(metric.loc['channel','fn']),1)

    def test_no_eligible_records_still_have_readable_role_table(self):
        a=self.a.copy();a.loc[a.variable.eq('eligibility'),'value']='exclude'
        args=self.args(a=a,b=a.assign(reviewer_id='faith'))
        with contextlib.redirect_stdout(io.StringIO()): vr.run(args)
        roles=pd.read_csv(args.output/'RQ3_validated_roles.csv')
        self.assertTrue(roles.empty)
        self.assertIn('role',roles.columns)

    def test_full_forms_include_two_distinct_supplied_rows_as_pending(self):
        context=Path(__file__).resolve().parents[1]/'validation/source_context.csv'
        with contextlib.redirect_stdout(io.StringIO()): vr.prepare_review_forms(context,self.root/'forms')
        frames={name:pd.read_csv(self.root/'forms'/f'{name}_review.csv',dtype=str,keep_default_na=False)
                for name in ['dheeraj','faith']}
        for name,frame in frames.items():
            self.assertEqual(len(frame),2448)
            self.assertEqual(frame.variable.nunique(),16)
            self.assertEqual(frame.record_id.nunique(),153)
            self.assertTrue(frame.review_status.eq('pending').all())
            self.assertEqual(frame.value.ne('').sum(),1)
            seed=frame.loc[frame.value.ne('')].iloc[0]
            self.assertEqual(seed.reviewer_id,name)
            self.assertEqual(seed.reviewed_date,'2026-11-27')
        self.assertNotEqual(frames['dheeraj'].loc[frames['dheeraj'].value.ne(''),'evidence'].iloc[0],
                            frames['faith'].loc[frames['faith'].value.ne(''),'evidence'].iloc[0])
        with self.assertRaises(FileExistsError): vr.prepare_review_forms(context,self.root/'forms')

    def test_no_duplicate_dict_keys_and_cli_output(self):
        script=Path(vr.__file__)
        for node in ast.walk(ast.parse(script.read_text())):
            if isinstance(node,ast.Dict):
                keys=[k.value for k in node.keys if isinstance(k,ast.Constant)]
                self.assertEqual(len(keys),len(set(keys)))
        result=subprocess.run([sys.executable,str(script),'--show-review-examples'],capture_output=True,text=True,check=True)
        rows=json.loads(result.stdout)
        self.assertEqual(rows['faith']['reviewed_date'],'2026-11-27')
        self.assertFalse(rows['faith']['independence_verified_by_software'])
        failed=subprocess.run([sys.executable,str(script),'--prepare-review-forms'],capture_output=True,text=True)
        self.assertEqual(failed.returncode,2)
        self.assertIn('--output is required',failed.stderr)


if __name__=='__main__': unittest.main()
