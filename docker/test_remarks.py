"""Tests of the three small patches in docker/patches, on own simulated events.

Usage: test_remarks.py <output folder> [grid]
  default  90 deg, 50 ms, 5 trajectories: each patch alone and all together (about 25 min)
  grid     the 75 cases of sweep.py with patches/time_zero.diff only (about 35 min)
EVENTSYNC_RUNS sets the number of trajectories. The coarse search is the released one (41 steps of 10 ms, -200 to +200 ms around the offset).
"""
import csv
import itertools
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from check_recorded import mean_distance
from experiment import ROOT, run_case, write_rows
from simulate import relative_pose

HERE = os.path.dirname(os.path.abspath(__file__))
SEEDS = range(int(os.environ.get("EVENTSYNC_RUNS", "5")))
OTHER_K = (210.0, 168.0, 135.0)


def patched_source(out, names):
    """Copy of the authors' src with the named patches applied; None = released files."""
    if not names:
        return None
    folder = os.path.join(out, "code_" + "_".join(names))
    shutil.copytree(os.path.join(ROOT, "src"), os.path.join(folder, "src"), dirs_exist_ok=True)
    for name in names:
        subprocess.run(["patch", "-p1", "-d", folder, "-i", os.path.join(HERE, "patches", name + ".diff")],
                       check=True)
    return os.path.join(folder, "src")


def exact_points():
    """Distance of exact projections to the calibrated F, both orders of K1 and K2."""
    rot, trans = relative_pose(90.0, 5.0)
    skew = np.array([[0, -trans[2], trans[1]], [trans[2], 0, -trans[0]], [-trans[1], trans[0], 0]])
    left = np.random.default_rng(0).uniform(-1.5, 1.5, (400, 3)) + [0, 0, 5]
    right = left @ rot.T + trans
    k1 = np.array([[200.0, 0, 173], [0, 200, 130], [0, 0, 1]])
    for focal, cx, cy in ((200.0, 173.0, 130.0), OTHER_K):
        k2 = np.array([[focal, 0, cx], [0, focal, cy], [0, 0, 1]])
        p, q = left @ k1.T, right @ k2.T
        p, q = p[:, :2] / p[:, 2:], q[:, :2] / q[:, 2:]
        released = np.linalg.inv(k1).T @ skew @ rot @ np.linalg.inv(k2)
        exchanged = np.linalg.inv(k2).T @ skew @ rot @ np.linalg.inv(k1)
        print("[exact points] K2 = (%g, %g, %g): line 104 as released %.4f px, K1 and K2 exchanged %.4f px"
              % (focal, cx, cy, mean_distance(released, p, q), mean_distance(exchanged, p, q)))


def main():
    """Run the groups with two processes and print one summary line for each."""
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    late, noise, switch = {"drop_ms": 120.0}, {"noise_hz": 0.05}, {"settings": {"denoise": 1}}
    every = ["time_zero", "denoise", "calibrated_f"]
    if sys.argv[2:] == ["grid"]:
        groups = [("grid_time_zero", ["time_zero"], {},
                   list(itertools.product(SEEDS, (30.0, 60.0, 90.0, 120.0, 150.0), (5.0, 50.0, 500.0))))]
    else:
        exact_points()
        usual = [(seed, 90.0, 50.0) for seed in SEEDS]
        groups = [("normal_released", [], {}, usual),
                  ("normal_time_zero", ["time_zero"], {}, usual),
                  ("late_released", [], late, usual),
                  ("late_time_zero", ["time_zero"], late, usual),
                  ("normal_denoise_off", ["denoise"], {}, usual),
                  ("normal_denoise_on", ["denoise"], switch, usual),
                  ("noise_released", [], noise, usual),
                  ("noise_denoise_on", ["denoise"], {**noise, **switch}, usual),
                  ("late_noise_denoise_on", ["denoise"], {**late, **noise, **switch}, usual),
                  ("late_noise_all_patches", every, {**late, **noise, **switch}, usual),
                  ("normal_all_patches", every, {}, usual),
                  ("other_k2_released", [], {"right_camera": OTHER_K}, usual[:2]),
                  ("other_k2_calibrated_f", ["calibrated_f"], {"right_camera": OTHER_K}, usual[:2])]
    jobs = []
    for name, names, extra, cases in groups:
        src = patched_source(out, names)
        jobs += [(name, dict(extra, src=src), case) for case in cases]

    def job(item):
        name, extra, (seed, angle, offset) = item
        settings = {"time_search_begin": offset / 1000 - 0.2, "time_search_end": offset / 1000 + 0.2,
                    "img_num": 0, **extra.get("settings", {})}
        folder = os.path.join(out, "%s_a%d_o%d_s%d" % (name, angle, offset, seed))
        row = run_case(seed, angle, offset, folder, **{**extra, "settings": settings})
        calib = np.loadtxt(os.path.join(folder, "fine", "fundamental_distance_calib_params.csv"), delimiter=",")
        return name, row, calib[1].min()

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(job, jobs))
    with open(os.path.join(out, "summary.csv"), "w", newline="", encoding="utf-8") as handle:
        table = csv.writer(handle)
        table.writerow(("group", "cases", "mean_td", "max_td", "mean_r", "max_r", "mean_t", "max_t", "d_calib"))
        for name, *_ in groups:
            rows = [row for group, row, _ in results if group == name]
            write_rows(os.path.join(out, name + ".csv"), rows)
            values = [np.abs([row[key] for row in rows]) for key in ("td_error_ms", "r_error_deg", "t_error_deg")]
            calib = np.mean([d for group, _, d in results if group == name])
            stats = [f(v) for v in values for f in (np.mean, np.max)]
            table.writerow([name, len(rows)] + stats + [calib])
            print("[summary] %-24s %2d cases: |td error| mean %.2f max %.2f ms; R mean %.2f max %.2f deg; "
                  "t mean %.2f max %.2f deg; distance to the calibrated F %.2f px"
                  % ((name, len(rows)) + tuple(stats) + (calib,)), flush=True)


if __name__ == "__main__":
    main()
