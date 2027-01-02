import json
import unittest
from pathlib import Path
import numpy as np
from render import Renderer

ROOT = Path(__file__).resolve().parents[1]

class ProjectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.analysis = json.loads((ROOT / 'analysis.json').read_text())
        cls.renderer = Renderer(ROOT / 'analysis.json')

    def test_analysis_data_structure(self):
        a = self.analysis
        self.assertIn('source', a)
        self.assertIn('rms_envelope', a)
        self.assertIn('bands', a)
        self.assertIn('onsets', a)
        self.assertIn('segments', a)
        n = a['frame']['count']
        self.assertEqual(len(a['rms_envelope']['times']), n)
        self.assertEqual(len(a['rms_envelope']['values']), n)
        for band in ('low', 'mid', 'high'):
            self.assertEqual(len(a['bands'][band]['values']), n)

    def test_bpm_range(self):
        self.assertGreaterEqual(self.analysis['bpm'], 70)
        self.assertLessEqual(self.analysis['bpm'], 200)

    def test_segments_cover_full_duration(self):
        segs = self.analysis['segments']
        self.assertAlmostEqual(segs[0]['start'], 0.0, places=5)
        self.assertAlmostEqual(segs[-1]['end'], self.analysis['source']['duration'], delta=0.1)
        for prev, cur in zip(segs, segs[1:]):
            self.assertAlmostEqual(prev['end'], cur['start'], places=5)
            self.assertGreater(cur['end'], cur['start'])

    def test_frame_generation_deterministic(self):
        one = self.renderer.frame_array(12.345)
        two = self.renderer.frame_array(12.345)
        self.assertEqual(one.shape, (540, 960, 3))
        self.assertTrue(np.array_equal(one, two))

    def test_sync_mapping_monotonicity(self):
        ts = np.linspace(0.0, self.renderer.duration, 30)
        vals = [self.renderer.features(float(t))['env'] for t in ts]
        self.assertTrue(all(0.0 <= x <= 1.0 for x in vals))
        self.assertTrue(np.isfinite(vals).all())
        low_radii = [self.renderer.body_radius(x) for x in np.linspace(0, 1, 8)]
        mid_lengths = [self.renderer.bar_extension(x, 0.5, 1.0) for x in np.linspace(0, 1, 8)]
        self.assertTrue(np.all(np.diff(low_radii) > 0))
        self.assertTrue(np.all(np.diff(mid_lengths) > 0))

    def test_edge_frames_are_valid(self):
        for t in (0.0, self.renderer.duration, self.renderer.duration + 5.0):
            frame = self.renderer.frame_array(t)
            self.assertEqual(frame.dtype, np.uint8)
            self.assertGreater(int(frame.max()), 0)

    def test_onsets_are_sorted_and_in_range(self):
        onset = self.analysis['onsets']['times']
        self.assertEqual(onset, sorted(onset))
        self.assertTrue(all(0.0 <= t <= self.renderer.duration for t in onset))

    def test_no_nan_analysis_values(self):
        for key in ('rms_envelope',):
            self.assertTrue(np.isfinite(self.analysis[key]['values']).all())
        for band in ('low', 'mid', 'high'):
            self.assertTrue(np.isfinite(self.analysis['bands'][band]['values']).all())

if __name__ == '__main__':
    unittest.main()
