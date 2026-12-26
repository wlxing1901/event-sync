"""Demo: the authors' recorded results, then their script on event files.

Part A checks output/test. Part B runs the script on own simulated events. When the
folder EVENTSYNC_DATA (default /data) has left.txt and right.txt, part C runs the
script on them instead of part B (set EVENTSYNC_RUNS to run both).
"""
import os
import sys
import tempfile

import check_recorded
import numpy as np
import yaml
from check_recorded import report
from experiment import ROOT, call_script, fine_search, number, run_case, write_rows


def simulated(runs, out):
    """Part B: EVENTSYNC_RUNS trajectories, 90 deg, 50 ms, 20 s."""
    rows = [run_case(seed, 90.0, 50.0, os.path.join(out, "seed%d" % seed)) for seed in range(runs)]
    write_rows(os.path.join(out, "demo.csv"), rows)
    td = np.array([abs(r["td_error_ms"]) for r in rows])
    rot = np.array([r["r_error_deg"] for r in rows])
    trans = np.array([r["t_error_deg"] for r in rows])
    exact = sum(abs(r["coarse_ms"] - 50.0) < 1e-6 for r in rows)
    print("B own events, %d trajectories: mean (standard deviation) |td error| %.2f (%.2f) ms, "
          "R error %.2f (%.2f) deg, t error %.2f (%.2f) deg"
          % (runs, td.mean(), td.std(), rot.mean(), rot.std(), trans.mean(), trans.std()))
    print("Paper (preprint Table II, ESIM events): 0.31 (0.13) ms, 0.32 (0.12) deg, 0.16 (0.09) deg")
    return all([
        report("B1", "10 ms search gives 50 ms", "%d of %d" % (exact, runs), "all", exact == runs),
        report("B2", "0.1 ms search, mean offset error", "%.2f ms" % td.mean(), "<= 1.0 ms", td.mean() <= 1.0),
        report("B3", "mean R error and mean t error", "%.2f and %.2f deg" % (rot.mean(), trans.mean()),
               "<= 1.0 deg", rot.mean() <= 1.0 and trans.mean() <= 1.0)])


def user_files(data, out):
    """Part C: left.txt and right.txt of the user; test.yaml next to them is optional."""
    own = os.path.join(data, "test.yaml")
    path = own if os.path.exists(own) else os.path.join(ROOT, "config/test/test.yaml")
    with open(path, encoding="utf-8") as handle:
        cfg = yaml.safe_load(handle)
    cfg.update(left_data_dir=os.path.join(data, "left.txt"), right_data_dir=os.path.join(data, "right.txt"))
    folder = os.path.join(out, "data")
    os.makedirs(folder, exist_ok=True)
    print("C event files in %s, configuration %s" % (data, path), flush=True)
    log, _ = call_script(cfg, folder, "coarse")
    coarse = number(r"optimal t_d:", log)
    log, fine, dist, _ = fine_search(cfg, folder, coarse)
    print("C search of the configuration: %.1f ms; 0.1 ms search: %.1f ms (real_time_diff %.1f ms), "
          "distance %.4f px, R error %.3f deg, t error %.3f deg against the configuration"
          % (coarse * 1e3, fine, cfg["real_time_diff"] * 1e3, dist, number(r"R and R_calib:", log),
             number(r"t and t_calib:", log)), flush=True)


def main():
    """Exit code 0 when all criteria that were run are met (and part C ran to its end)."""
    data = os.environ.get("EVENTSYNC_DATA", "/data")
    has_data = all(os.path.exists(os.path.join(data, name)) for name in ("left.txt", "right.txt"))
    runs = int(os.environ.get("EVENTSYNC_RUNS", "0" if has_data else "5"))
    out = os.environ.get("EVENTSYNC_OUT") or tempfile.mkdtemp(prefix="eventsync_")
    passed = check_recorded.main()
    if has_data:
        user_files(data, out)
    if runs:
        passed = simulated(runs, out) and passed
    print("[demo] RESULT: %s" % ("PASS" if passed else "FAIL"), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
