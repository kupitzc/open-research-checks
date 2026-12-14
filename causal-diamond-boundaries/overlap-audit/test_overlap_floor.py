"""Cross-check accelerated membership against an explicit spatial Lorentz boost."""
import sys
import unittest
from pathlib import Path

import numpy as np

import overlap_floor as study

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))

class GeometryChecks(unittest.TestCase):
    def test_counts_and_intersections(self):
        directions = np.array([[1.0, 0, 0, 0], [5/3, -4/3, 0, 0], [5/3, 0, -4/3, 0]])
        points = np.random.default_rng(27).uniform(-study.BOX, study.BOX, (25000, 4))
        by_frame = []
        for gamma, *signed in directions:
            spatial = -np.array(signed)
            projection = points[:, 1:] @ spatial
            t = gamma * points[:, 0] - projection
            x = points[:, 1:] + np.outer(projection / (1+gamma) - points[:,0], spatial)
            r = np.linalg.norm(x, axis=1)
            by_frame.append([np.abs(t)+r <= study.ELL] +
                            [(np.abs(t) <= w*study.ELL) & (np.abs(r-study.ELL) <= w*study.ELL)
                             for w in study.WIDTHS])
        expected = np.asarray(by_frame).transpose(1,0,2)
        for direct, accelerated in zip(expected, study.masks(points, directions), strict=True):
            first = direct.astype(np.int64)
            second = accelerated.astype(np.int64)
            np.testing.assert_array_equal(first @ first.T, second @ second.T)

    def test_metric_direction_is_a_common_readout(self):
        from causal_diamond_iteration3 import design_row
        signed = study.frame_design()
        signed[:,1:] *= -1
        x = np.array([design_row(u) for u in signed])
        v = np.array([1, -1, -1, -1] + [0]*6)
        np.testing.assert_allclose(x @ v, np.ones(study.M), atol=2e-14)
        np.testing.assert_allclose(np.linalg.pinv(x) @ np.ones(study.M), v, atol=2e-14)


if __name__ == "__main__":
    unittest.main()
