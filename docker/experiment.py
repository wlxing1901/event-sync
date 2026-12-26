"""Run the authors' script on own simulated events and compare with the truth.

One case = one trajectory (seed), angle and offset. Two calls of the unchanged
src/esim_ssac.py that differ only in the YAML configuration: a coarse search with
10 ms steps, then a fine search of +-5 ms around the coarse optimum in 0.1 ms steps.
"""
import csv
import os
import re
import subprocess
import sys

import numpy as np
import simulate
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("EVENTSYNC_ROOT", "/home/wlxing/Codes/ssac_github")
FIELDS = ("seed", "angle", "offset_ms", "coarse_ms", "fine_ms", "td_error_ms", "r_error_deg",
          "t_error_deg", "d_avg_px", "calib_fine_ms", "first_event_gap_ms", "left_events", "right_events")


def call_script(config, folder, name, src=None):
    """Write the configuration, run the authors' script (or a copy in src), return its log."""
    out = os.path.join(folder, name) + "/"
    os.makedirs(out, exist_ok=True)
    config = dict(config, output_dir=out)
    path = os.path.join(folder, name + ".yaml")
    with open(path, "w", encoding="utf-8") as handle:
        yaml.safe_dump(config, handle)
    env = dict(os.environ, EVENTSYNC_CONFIG=path)
    if src:
        env["EVENTSYNC_SRC"] = src
    run = subprocess.run([sys.executable, os.path.join(HERE, "run_authors_script.py")], env=env,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=False,
                         timeout=3000)
    with open(os.path.join(folder, name + ".log"), "w", encoding="utf-8") as handle:
        handle.write(run.stdout)
    if run.returncode:
        raise RuntimeError("the authors' script failed:\n" + run.stdout[-3000:])
    return run.stdout, out


def number(pattern, text):
    """Last number after a label in the log."""
    return float(re.findall(pattern + r"\s*([-\d.naif]+)", text)[-1])


def fine_search(config, folder, coarse, src=None):
    """Second call: +-5 ms around the first optimum (in s), 0.1 ms steps, by configuration only.

    Returns the log, the optimum in ms (the log line has only 1 ms resolution), the
    smallest distance, and the optimum in ms for the calibrated F.
    """
    config = dict(config, time_search_begin=coarse - 0.005, time_search_end=coarse + 0.005,
                  time_search_num=101, img_num=0, traj_num=10)
    log, out = call_script(config, folder, "fine", src)
    curve = np.loadtxt(out + "fundamental_distance.csv", delimiter=",")
    calib = np.loadtxt(out + "fundamental_distance_calib_params.csv", delimiter=",")
    return (log, curve[0, np.argmin(curve[1])] * 1e3, curve[1].min(),
            calib[0, np.argmin(calib[1])] * 1e3)


def add_noise(rng, events, rate_hz):
    """Uniform background activity, rate_hz events per pixel and second."""
    count = rng.poisson(rate_hz * simulate.WIDTH * simulate.HEIGHT * 22.0)
    noise = np.column_stack([rng.uniform(0, 22.0, count), rng.integers(0, simulate.WIDTH, count),
                             rng.integers(0, simulate.HEIGHT, count), rng.integers(0, 2, count)])
    merged = np.concatenate([events, noise])
    return merged[np.argsort(merged[:, 0], kind="stable")]


def run_case(seed, angle, offset_ms, folder, released_search=True, start=1.0,
             drop_ms=0.0, noise_hz=0.0, src=None, settings=None, right_camera=None):
    """Simulate, search twice and return one result row.

    drop_ms removes the first right events of the window (ball not yet in view);
    noise_hz adds uniform background events per pixel to both cameras.
    src is another copy of the authors' src folder, settings are extra YAML values, and
    right_camera is (focal length, cx, cy) of a right camera that differs from the left one.
    """
    os.makedirs(folder, exist_ok=True)
    left, right, rot, trans = simulate.simulate(seed, angle, 22.0, **(
        {"right_camera": right_camera} if right_camera else {}))
    offset = offset_ms / 1000.0
    if drop_ms:
        hidden = (right[:, 0] >= start + offset) & (right[:, 0] < start + offset + drop_ms / 1000.0)
        right = right[~hidden]
    if noise_hz:
        rng = np.random.default_rng(1000 + seed)
        left, right = (add_noise(rng, events, noise_hz) for events in (left, right))
    paths = [os.path.join(folder, n) for n in ("left.txt", "right.txt")]
    simulate.save(paths[0], left)
    simulate.save(paths[1], right)
    skew = np.array([[0, -trans[2], trans[1]], [trans[2], 0, -trans[0]], [-trans[1], trans[0], 0]])
    with open(os.path.join(ROOT, "config/test/test.yaml"), encoding="utf-8") as handle:
        cfg = yaml.safe_load(handle)
    cfg.update(left_data_dir=paths[0], right_data_dir=paths[1], real_time_diff=offset,
               left_begin_time=start, angle=str(angle), R=rot.tolist(), t=trans.reshape(3, 1).tolist(),
               E=(skew @ rot).tolist())
    if right_camera:
        focal, cx, cy = right_camera
        cfg.update(K2=[[focal, 0, cx], [0, focal, cy], [0, 0, 1]])
    cfg.update(settings or {})
    if not released_search:  # paper: +-1000 ms around the truth; no pictures
        cfg.update(time_search_begin=offset - 1.0, time_search_end=offset + 1.0, time_search_num=201,
                   img_num=0, traj_num=10)
    log, _ = call_script(cfg, folder, "coarse", src)
    coarse = number(r"optimal t_d:", log)
    log, fine, dist, calib_fine = fine_search(cfg, folder, coarse, src)
    first_l = left[np.searchsorted(left[:, 0], start), 0]
    first_r = right[np.searchsorted(right[:, 0], start + offset), 0]
    row = (seed, angle, offset_ms, coarse * 1e3, fine, fine - offset_ms,
           number(r"R and R_calib:", log), number(r"t and t_calib:", log), dist,
           calib_fine, (first_r - first_l) * 1e3, len(left), len(right))
    for path in paths:
        os.remove(path)
    print("[case] " + ", ".join("%s=%.4g" % pair for pair in zip(FIELDS, row)), flush=True)
    return dict(zip(FIELDS, row))


def write_rows(path, rows):
    """Save the result rows as CSV."""
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, FIELDS)
        writer.writeheader()
        writer.writerows(rows)
