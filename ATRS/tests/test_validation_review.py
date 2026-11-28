"""Synthetic regression fixtures; these are not completed corpus reviews."""
import argparse
import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import validation_review as vr


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.sources = pd.DataFrame([{'record_id': 'synthetic', 'full_text': 'Synthetic evidence.',
                                     'source_url': 'https://example.test/record', 'words': '2',
                                     'stage': 'test', 'version': 'test'}]).set_index('record_id')
        self.expected = {('synthetic', v) for v in vr.CATEGORIES}
        self.codes = pd.DataFrame([{'record_id': 'synthetic', 'variable': v,
                                   'value': 'include' if v == 'eligibility' else ('missing' if v == 'rationale' else 'unclear'),
                                   'evidence': 'Synthetic evidence.', 'source_url': 'https://example.test/record',
                                   'rationale_note': 'Synthetic test only.', 'reviewer_id': 'A',
                                   'reviewed_date': '2026-11-27'} for v in vr.CATEGORIES])
        self.machine = pd.DataFrame([{'record_id': 'synthetic',
                                     **{v: 'not_detected' for v in vr.MACHINE_FEATURES}}])

    def read_review(self, frame):
        path = self.root / 'review.csv'
        frame.to_csv(path, index=False)
        return vr.read_codes(path, self.expected, self.sources)

    def read_machine(self, frame):
        path = self.root / 'machine.csv'
        frame.to_csv(path, index=False)
        return vr.read_machine(path, self.sources.index)

    def test_reject_invalid_dates(self):
        for value in ['', ' ', '\t', 'NaT', '2026-02-29', '2026-11-31', '2026-1-01',
                      '2026-11-27T00:00:00', '2026-11-27 ', '27/11/2026']:
            with self.subTest(value=value):
                frame = self.codes.copy()
                frame.loc[0, 'reviewed_date'] = value
                with self.assertRaisesRegex(ValueError, '[Dd]ate'):
                    self.read_review(frame)

    def test_accept_valid_dates(self):
        for value in ['2026-11-27', '2024-02-29']:
            with self.subTest(value=value):
                frame = self.codes.copy()
                frame['reviewed_date'] = value
                self.assertEqual(len(self.read_review(frame)), 16)

    def test_reject_invalid_labels_in_every_scored_column(self):
        for feature in vr.MACHINE_FEATURES:
            for label in ['', ' ', 'unknown', 'Detected', 'not detected', 'NaN', '0']:
                with self.subTest(feature=feature, label=label):
                    frame = self.machine.copy()
                    frame.loc[0, feature] = label
                    with self.assertRaisesRegex(ValueError, 'Invalid machine label'):
                        self.read_machine(frame)

    def test_accept_both_machine_labels(self):
        for label in ['detected', 'not_detected']:
            frame = self.machine.copy()
            frame[vr.MACHINE_FEATURES] = label
            self.assertEqual(len(self.read_machine(frame)), 1)

    def test_machine_structure(self):
        invalid_frames = [self.machine.drop(columns='channel'),
                          pd.concat([self.machine, self.machine]), self.machine.iloc[:0],
                          self.machine.assign(record_id='unexpected')]
        for frame in invalid_frames:
            with self.subTest(columns=list(frame.columns), rows=len(frame)):
                with self.assertRaises(ValueError):
                    self.read_machine(frame)

    def run_fixture(self, invalid=False, disagreement=False):
        a = self.codes.copy()
        a.loc[a.variable.eq('channel'), 'value'] = 'present'
        a.to_csv(self.root / 'a.csv', index=False)
        b = a.assign(reviewer_id='B')
        if disagreement:
            b.loc[b.variable.eq('channel'), 'value'] = 'not_disclosed'
        b.to_csv(self.root / 'b.csv', index=False)
        self.sources.to_csv(self.root / 'context.csv')
        machine = self.machine.copy()
        if invalid:
            machine.loc[0, 'channel'] = 'typo'
        machine.to_csv(self.root / 'machine.csv', index=False)
        args = argparse.Namespace(context=self.root / 'context.csv', reviewer_a=self.root / 'a.csv',
                                  reviewer_b=self.root / 'b.csv', machine=self.root / 'machine.csv',
                                  output=self.root / 'out', adjudication=None, attest_independent_human_reviews=True)
        with contextlib.redirect_stdout(io.StringIO()):
            vr.run(args)
        return self.root / 'out'

    def test_invalid_machine_rejected_before_outputs_even_with_disagreements(self):
        with self.assertRaisesRegex(ValueError, 'Invalid machine label'):
            self.run_fixture(invalid=True, disagreement=True)
        self.assertFalse((self.root / 'out').exists())

    def test_valid_run_preserves_confusion_counts(self):
        out = self.run_fixture()
        result = pd.read_csv(out / 'semantic_performance.csv').set_index('variable')
        self.assertEqual(result.loc['channel', ['tp', 'fp', 'fn', 'tn']].tolist(), [0, 0, 1, 0])


if __name__ == '__main__':
    unittest.main()
