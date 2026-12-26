"""Table II of the preprint on own events: 5 angles x 3 offsets x several trajectories.

Usage: sweep.py <output folder> <seeds> <processes>; about 1.5 h with 3 seeds.
"""
import itertools
import os
import sys
from concurrent.futures import ThreadPoolExecutor

from experiment import run_case, write_rows


def main():
    """Run all cases, the two stress tests last."""
    out, seeds, workers = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    os.environ["EVENTSYNC_FAST"] = "1"
    cases = [("grid", s, a, o, {}) for s, a, o in
             itertools.product(range(seeds), (30.0, 60.0, 90.0, 120.0, 150.0), (5.0, 50.0, 500.0))]
    cases += [("late", s, 90.0, 50.0, {"drop_ms": 120.0}) for s in range(seeds)]
    cases += [("noise", s, 90.0, 50.0, {"noise_hz": 0.05}) for s in range(seeds)]

    def job(case):
        kind, seed, angle, offset, extra = case
        name = "%s_a%d_o%d_s%d" % (kind, angle, offset, seed)
        return kind, run_case(seed, angle, offset, os.path.join(out, name), released_search=False, **extra)

    with ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(job, cases))
    for kind in ("grid", "late", "noise"):
        write_rows(os.path.join(out, kind + ".csv"), [row for k, row in results if k == kind])


if __name__ == "__main__":
    main()
