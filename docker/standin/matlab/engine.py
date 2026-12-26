"""STAND-IN for matlab.engine: estimateFundamentalMatrix, default method LMedS.

Written from the public MathWorks documentation of the function:
  [p2 1] * F * [p1 1]' = 0; NumTrials times: draw 8 random pairs, compute F with
  the normalised 8-point algorithm, score it by the median Sampson distance over
  all pairs, keep the best.
The documentation does not say whether F is computed again from the inliers at
the end. EVENTSYNC_REFIT=1 (default) does so, with the pairs whose distance is not
above the median; EVENTSYNC_REFIT=0 returns the best 8-pair matrix.
EVENTSYNC_SEED fixes the random draws. Results are not bit-identical to MATLAB.
"""
import os

import numpy as np

BATCH = 500


def _normalise(points):
    """Homogeneous points with centroid 0 and mean distance sqrt(2), and T."""
    centre = points.mean(axis=-2, keepdims=True)
    dist = np.linalg.norm(points - centre, axis=-1).mean(axis=-1)
    scale = np.sqrt(2.0) / np.maximum(dist, 1e-12)
    transform = np.zeros(points.shape[:-2] + (3, 3))
    transform[..., 0, 0] = scale
    transform[..., 1, 1] = scale
    transform[..., 0, 2] = -scale * centre[..., 0, 0]
    transform[..., 1, 2] = -scale * centre[..., 0, 1]
    transform[..., 2, 2] = 1.0
    homogeneous = np.concatenate([points, np.ones(points.shape[:-1] + (1,))], axis=-1)
    return homogeneous @ np.swapaxes(transform, -1, -2), transform


def norm8point(pts1, pts2):
    """Normalised 8-point algorithm; accepts leading batch dimensions."""
    a, t1 = _normalise(pts1)
    b, t2 = _normalise(pts2)
    design = (b[..., :, None] * a[..., None, :]).reshape(a.shape[:-1] + (9,))
    # the smallest eigenvector of A'A would square the condition number: use SVD
    f = np.linalg.svd(design, full_matrices=True)[2][..., -1, :]
    f = f.reshape(f.shape[:-1] + (3, 3))
    u, s, vt = np.linalg.svd(f)
    s[..., 2] = 0.0
    f = (u * s[..., None, :]) @ vt
    f = np.swapaxes(t2, -1, -2) @ f @ t1
    return f / np.linalg.norm(f, axis=(-2, -1), keepdims=True)


def sampson(f, pts1, pts2):
    """Squared Sampson distances, shape (batch, points)."""
    ones = np.ones((len(pts1), 1))
    x1 = np.hstack([pts1, ones])
    x2 = np.hstack([pts2, ones])
    l2 = x1 @ np.swapaxes(f, -1, -2)
    l1 = x2 @ f
    num = np.sum(l2 * x2, axis=-1) ** 2
    den = l2[..., 0] ** 2 + l2[..., 1] ** 2 + l1[..., 0] ** 2 + l1[..., 1] ** 2
    return num / np.maximum(den, 1e-300)


class StandInEngine:
    """The one MATLAB function the authors call."""

    def __init__(self, seed=None, refit=None):
        if seed is None:
            seed = int(os.environ.get("EVENTSYNC_SEED", "0"))
        if refit is None:
            refit = os.environ.get("EVENTSYNC_REFIT", "1") == "1"
        self.rng = np.random.default_rng(seed)
        self.refit = refit

    def estimateFundamentalMatrix(self, points1, points2, *options):  # noqa: N802
        """Least median of squares; only the NumTrials option is supported."""
        names = dict(zip(options[0::2], options[1::2]))
        trials = int(names.pop("NumTrials", 500))
        if names:
            raise NotImplementedError("stand-in: unsupported options %s" % sorted(names))
        pts1 = np.asarray(points1, dtype=float)
        pts2 = np.asarray(points2, dtype=float)
        if len(pts1) < 16:
            raise ValueError("LMedS needs at least 16 pairs of points")
        best, best_f = np.inf, np.zeros((3, 3))
        for start in range(0, trials, BATCH):
            count = min(BATCH, trials - start)
            # 8 different indices per trial
            idx = np.argpartition(self.rng.random((count, len(pts1))), 8, axis=1)[:, :8]
            f = norm8point(pts1[idx], pts2[idx])
            score = np.median(sampson(f, pts1, pts2), axis=1)
            k = int(np.argmin(score))
            if score[k] < best:
                best, best_f = score[k], f[k]
        if self.refit:
            inliers = sampson(best_f, pts1, pts2) <= best
            best_f = norm8point(pts1[inliers], pts2[inliers])
        return best_f


def start_matlab(*_args, **_kwargs):
    """Same name as in the MATLAB Engine API."""
    print("[stand-in] matlab.engine is a NumPy stand-in, not MATLAB", flush=True)
    return StandInEngine()
