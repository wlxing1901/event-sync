"""Checks on the files the authors recorded in output/test (no events needed)."""
import logging
import os
import sys

import cv2
import numpy as np
import scipy.io
import yaml
from matlab.engine import StandInEngine
from scipy.spatial.transform import Rotation

ROOT = os.environ.get("EVENTSYNC_ROOT", "/home/wlxing/Codes/ssac_github")


def report(name, what, value, limit, passed):
    """Print one criterion with its limit (fixed before the first run) and return it."""
    print("[criterion] %s %s: %s (limit: %s) %s" % (name, what, value, limit, "PASS" if passed else "FAIL"),
          flush=True)
    return bool(passed)


def mean_distance(fund, left, right):
    """d_avg of esim_ssac.py: left points to the epipolar lines of right points."""
    lines = cv2.computeCorrespondEpilines(right.reshape(-1, 1, 2), 2, fund).reshape(-1, 3)
    num = np.abs(np.sum(lines[:, :2] * left, axis=1) + lines[:, 2])
    return float(np.mean(num / np.hypot(lines[:, 0], lines[:, 1])))


def pose_errors(fund, k1, k2, left, right, rot, trans, swapped):
    """Same decomposition as esim_ssac.py (swapped=True is the authors' order)."""
    ln = cv2.undistortPoints(left.reshape(-1, 1, 2), k1, None)
    rn = cv2.undistortPoints(right.reshape(-1, 1, 2), k2, None)
    first, second = (rn, ln) if swapped else (ln, rn)
    good, r_est, t_est, _ = cv2.recoverPose(k2.T @ fund @ k1, first, second, focal=1.0, pp=(0.0, 0.0))
    r_err = np.degrees(np.linalg.norm(Rotation.from_matrix(r_est.T @ rot).as_rotvec()))
    cos = float(np.dot(t_est.ravel(), trans) / np.linalg.norm(trans))
    return r_err, np.degrees(np.arccos(np.clip(cos, -1, 1))), good


def curve_minimum(offsets, dist, width=0.05):
    """Crossing of two straight lines fitted to the sides of the recorded V curve."""
    k = int(np.argmin(dist))
    side = np.abs(offsets - offsets[k]) <= width + 1e-9
    lo = side & (np.arange(len(dist)) < k)
    hi = side & (np.arange(len(dist)) > k)
    a, b = np.polyfit(offsets[lo], dist[lo], 1), np.polyfit(offsets[hi], dist[hi], 1)
    return (b[1] - a[1]) / (a[0] - b[0])


def main():
    """Print every value and return True when part A of the criterion holds."""
    logging.basicConfig(level=logging.WARNING)
    with open(os.path.join(ROOT, "config/test/test.yaml"), encoding="utf-8") as handle:
        cfg = yaml.safe_load(handle)
    k1, k2, rot = (np.array(cfg[k], dtype=float) for k in ("K1", "K2", "R"))
    trans = np.array(cfg["t"], dtype=float).ravel()
    f_cal = np.linalg.inv(k1).T @ np.array(cfg["E"], dtype=float) @ np.linalg.inv(k2)
    out = os.path.join(ROOT, "output/test")
    est = np.loadtxt(os.path.join(out, "fundamental_distance.csv"), delimiter=",")
    cal = np.loadtxt(os.path.join(out, "fundamental_distance_calib_params.csv"), delimiter=",")
    names = {"fundamental_distance.csv": est, "fundamental_distance_calib_params.csv": cal}
    ok = True
    for name, curve in names.items():
        best = curve[0, np.argmin(curve[1])]
        print("A1 %s: minimum %.5f px at %.1f ms; two-line fit crosses at %.2f ms"
              % (name, curve[1].min(), best * 1e3, curve_minimum(*curve) * 1e3))
        ok &= report("A1", "minimum of the recorded curve", "%.1f ms" % (best * 1e3), "50 ms",
                     abs(best - cfg["real_time_diff"]) < 1e-9)
    mat = scipy.io.loadmat(os.path.join(out, "matched_points.mat"))
    left, right = mat["left_array"], mat["right_array"]
    d_cal = mean_distance(f_cal, left, right)
    recorded = sorted((est[1].min(), cal[1].min()))
    print("A2 %d pairs, distance to the calibrated F: %.7f px (recorded minima %.7f, %.7f)"
          % (len(left), d_cal, recorded[0], recorded[1]))
    ok &= report("A2", "distance to the calibrated F", "%.5f px" % d_cal, "0.41089 +- 0.001 px",
                 abs(d_cal - 0.41089) < 1e-3)
    for refit in (True, False):
        rows = []
        for seed in range(10):
            fund = StandInEngine(seed, refit).estimateFundamentalMatrix(left, right, "NumTrials", 12000)
            rows.append((mean_distance(fund, left, right),)
                        + pose_errors(fund, k1, k2, left, right, rot, trans, True)
                        + pose_errors(fund, k1, k2, left, right, rot, trans, False))
        rows = np.array(rows)
        med = np.median(rows, axis=0)
        print("A3 stand-in LMedS refit=%s, median of 10 seeds [min, max]: d %.4f px [%.4f, %.4f]; "
              "R error %.3f deg [%.3f, %.3f]; t error %.3f deg [%.3f, %.3f]; "
              "other point order: R %.3f, t %.3f; points in front %d / %d"
              % (refit, med[0], rows[:, 0].min(), rows[:, 0].max(), med[1], rows[:, 1].min(),
                 rows[:, 1].max(), med[2], rows[:, 2].min(), rows[:, 2].max(), med[4], med[5],
                 med[3], med[6]))
        if refit:
            ok &= report("A3", "stand-in LMedS, distance", "%.4f px" % med[0], "0.33297 px +- 15 %",
                         abs(med[0] / 0.33297 - 1) <= 0.15)
            ok &= report("A3", "stand-in LMedS, R and t error", "%.3f and %.3f deg" % (med[1], med[2]),
                         "<= 0.56 and 0.34 deg", med[1] <= 0.56 and med[2] <= 0.34)
    return bool(ok)


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
