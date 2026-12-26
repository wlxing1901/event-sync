---
venue: IROS
year: 2025
repo: wlxing1901__event-sync
url: https://github.com/wlxing1901/event-sync
commit: 6426ac3
paper: "EventSync: Joint Recovery of Temporal Offsets and Relative Orientations for Wide-Baseline Event Cameras"
languages: Python
ros: none
upstream_docker: none
replication_files: Dockerfile, .dockerignore, docker/ (demo.py, check_recorded.py, experiment.py, sweep.py, simulate.py, run_authors_script.py, test_remarks.py, requirements.txt, patches, standin/matlab)
base_image: python:3.10-slim-bookworm
gpu_required: "no"
data: "bundled result files of the authors; own simulated events as a stand-in (the public link answered HTTP 503, and 404 one to two hours later)"
demo: checks the authors' recorded curves and matched points, then runs the unchanged esim_ssac.py on 5 simulated trajectories (90 deg, 50 ms, 20 s) with a coarse and a fine offset search
run_command: docker build -t eventsync:demo . && docker run --rm eventsync:demo
result: partial
result_detail: "Authors' files: both recorded curves have their minimum at the true 50 ms, matched points give 0.4108902 px to the calibrated F (recorded 0.4108902), stand-in LMedS R error 0.19 deg, t 0.09 deg; unchanged script on own events (90 deg, 50 ms, 5 runs): offset error 0.36 (0.20) ms, R 0.20 deg, t 0.07 deg, preprint Table II 0.31 (0.13) ms, 0.32, 0.16 deg; authors' events not downloaded and MATLAB replaced, so partial"
fixes: "matlab.engine replaced by a NumPy stand-in for estimateFundamentalMatrix (LMedS); own event simulator in place of the ESIM recordings; Open3D and Matplotlib windows disabled in a launcher; config path given by the launcher; fine 0.1 ms search added through the YAML only; pip packages of the 2023 conda environment"
image_size: 2.28 GB
build_minutes: 2
work_minutes: 90
date: "2026-12-25"
---

## Summary

EventSync finds the time offset between two event cameras, and their relative pose, from one
moving object: for each candidate offset it fits a fundamental matrix to the matched object
centres and keeps the offset with the smallest mean epipolar distance.

The recorded files of the authors are consistent: both curves have their minimum at the true 50 ms and
the matched points reproduce the recorded distance to seven digits. The unchanged script, run on our own
simulated events with the published geometry, finds the offset with a mean error of 0.36 ms (preprint:
0.31 ms) and the rotation within 0.20 deg (0.32 deg). Over 75 cases (5 angles, 3 offsets, 5 trajectories)
the 10 ms search was always right and the mean error of the fine search was 0.42 ms.

The result is **partial**, not success: the events are our own simulation (the authors' recordings
could not be downloaded) and MATLAB's `estimateFundamentalMatrix` is a stand-in. The small-scale
and outdoor experiments with real cameras were not reproduced (no data in the repository).

## Repository

- One commit (`6426ac3`), branch `master`, MIT licence, no issues or pull requests.
- `src/esim_ssac.py` is the method; `config/test/test.yaml` the only configuration; `output/test`
  holds the authors' recorded curves, ten pictures and `matched_points.mat` (348 pairs).
- The IROS paper is closed access. The numbers used here come from the authors' preprint of 2023
  with the same method, "Simultaneous Synchronization and Calibration for Wide-baseline Stereo
  Event Cameras" (arXiv 2309.16990). **The tables of the IROS version may differ.**
- `test.yaml` corresponds to Table II of the preprint (ESIM, 20 s), row 90 deg / 50 ms.

## Steps

1. **Pass criterion** written before the first run and not changed:
   A1 recorded curves have their minimum at 50 ms; A2 distance of the matched points to the calibrated
   F equals the recorded 0.41089 px within 0.001; A3 stand-in LMedS on the matched points: distance within
   15 % of the recorded 0.33297 px, R error <= 0.56 deg, t error <= 0.34 deg (median of 10 seeds);
   B1 released 10 ms search gives 50 ms for 5 own trajectories; B2 0.1 ms search: mean error <= 1.0 ms;
   B3 mean R and t errors <= 1.0 deg.
2. **Data.** One plain download of the OneDrive link returned HTTP 503 ("This is a temporary issue, so
   try again in a few minutes"). A second plain download later the same day returned HTTP 404 ("FILE NOT FOUND").
   Web, arXiv and Hugging Face searches found no other copy.
3. **MATLAB.** Not available. `docker/standin/matlab/engine.py` follows the public documentation
   (normalised 8-point algorithm on 8 random pairs, median Sampson distance, `NumTrials`). The
   documentation does not say if F is computed again from the inliers; both variants were
   tried and agree (0.318 and 0.319 px). On exact synthetic pairs it recovers F, R and t at five
   angles; with 0.3 px noise, with or without 30 % outliers, R stays within 0.8 deg and t within 0.9 deg.
4. **Events.** `docker/simulate.py`: a bright ball on a random spline, two 346 x 260 cameras with K, R, t of
   `test.yaml`, contrast threshold 0.3, frames every 0.5 ms with interpolated event times, no noise.
   ESIM was not built (it needs ROS). Before the authors' script was run on our events, the spline was made
   faster (knots every 0.5 s instead of 0.8 s), because the trajectory triangulated from the authors'
   matched points moves 9.9 px per 50 ms (median) and ours moved about 6.
5. **Script.** `src/esim_ssac.py` runs unchanged. A launcher closes the windows (Open3D and Matplotlib would wait
   for a person) and passes another YAML to `load_config()`, since the path
   `/home/wlxing/Codes/ssac_github/config/test/test.yaml` is fixed. For speed it can skip `is_sorted()`, a check that
   only logs and reads every event 1600 times per offset: the four curves are byte-identical with and without
   it (5 min against 54 s per case).
6. **Fine search.** The released configuration has 10 ms steps and the script has no refinement, so a
   sub-millisecond result needs a finer grid. We made a second call with +-5 ms around the first
   optimum in 0.1 ms steps, by configuration only. The paper does not state its step.
7. **Sweep** of Table II: 5 angles x 3 offsets x 5 trajectories (paper: 10 runs), coarse search over
   +-1000 ms as in the paper, in 10 ms steps, then the fine search; plus two stress tests.

## Result

Demo (the version of the fork branch, 5 min; case lines left out):

```
A1 fundamental_distance.csv: minimum 0.33297 px at 50.0 ms; two-line fit crosses at 49.44 ms
A1 fundamental_distance_calib_params.csv: minimum 0.41089 px at 50.0 ms; two-line fit crosses at 49.97 ms
A2 348 pairs, distance to the calibrated F: 0.4108902 px (recorded minima 0.3329690, 0.4108902)
A3 stand-in LMedS refit=True, median of 10 seeds [min, max]: d 0.3184 px [0.3131, 0.3322]; R error 0.186 deg [0.108, 0.236]; t error 0.092 deg [0.026, 0.167]; ...
A result: PASS
B own events, 5 trajectories, 90 deg, 50 ms, 20 s: 10 ms search exact in all: True; 0.1 ms search |td error| 0.36 (0.20) ms, R error 0.20 (0.09) deg, t error 0.07 (0.04) deg
Paper (preprint Table II, ESIM events): 0.31 (0.13) ms, 0.32 (0.12) deg, 0.16 (0.09) deg
[demo] RESULT: PASS
```

Sweep: mean (standard deviation) of 5 trajectories; paper = preprint
Table II, 10 runs on ESIM events. The same 5 trajectories are used in every row. The fine search spans +-5 ms.

| Angle [deg] | Offset [ms] | Offset error, paper [ms] | ours, own events | R error, paper [deg] | ours | t error, paper [deg] | ours |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 30 | 5 | 0.13 (0.05) | 0.36 (0.19) | 0.16 | 0.19 | 0.19 | 0.35 |
| 30 | 50 | 0.11 (0.05) | 0.26 (0.21) | 0.14 | 0.16 | 0.15 | 0.50 |
| 30 | 500 | 0.13 (0.09) | 0.22 (0.10) | 0.18 | 0.10 | 0.20 | 0.25 |
| 60 | 5 | 0.13 (0.10) | 0.38 (0.52) | 0.25 | 0.31 | 0.18 | 0.27 |
| 60 | 50 | 0.11 (0.07) | 0.36 (0.36) | 0.22 | 0.18 | 0.15 | 0.20 |
| 60 | 500 | 0.11 (0.07) | 1.28 (1.83) | 0.26 | 0.39 | 0.18 | 0.25 |
| 90 | 5 | 0.36 (0.20) | 0.28 (0.25) | 0.28 | 0.30 | 0.15 | 0.13 |
| 90 | 50 | 0.31 (0.13) | 0.36 (0.20) | 0.32 | 0.20 | 0.16 | 0.07 |
| 90 | 500 | 0.21 (0.14) | 0.50 (0.17) | 0.29 | 0.38 | 0.17 | 0.20 |
| 120 | 5 | 0.24 (0.22) | 0.48 (0.15) | 0.30 | 0.23 | 0.18 | 0.11 |
| 120 | 50 | 0.23 (0.17) | 0.40 (0.25) | 0.26 | 0.30 | 0.18 | 0.13 |
| 120 | 500 | 0.27 (0.12) | 0.50 (0.14) | 0.33 | 0.22 | 0.18 | 0.10 |
| 150 | 5 | 0.43 (0.39) | 0.40 (0.23) | 0.27 | 0.13 | 0.22 | 0.07 |
| 150 | 50 | 0.31 (0.23) | 0.30 (0.18) | 0.28 | 0.17 | 0.22 | 0.09 |
| 150 | 500 | 0.36 (0.18) | 0.28 (0.31) | 0.28 | 0.15 | 0.22 | 0.08 |

All 75 cases: mean offset error 0.42 ms, two above 1 ms (4.9 ms, explained by the first finding; 1.4 ms, of which
the first finding explains 0.5 ms); largest R error 0.83 deg, largest t error 0.76 deg. At 30, 60 and 120 deg our
offset errors are about 1.7 to 3.3 times the preprint's (1.28 against 0.11 ms in the row with the 4.9 ms case); at
90 and 150 deg they are mostly similar.


## Findings about the code

1. **Time zero is the first event, not the start of the window** (`fx_load.py:20`, `events_array[:, 2] -= events_array[0, 2]`).
   The script therefore returns the gap between the first events of the two windows. When the object is in both
   views at the start, the two agree within a fraction of a millisecond. When it enters one view later, the
   result is shifted by that delay: with the first 120 ms of right events removed, 5 of 5 runs gave 169.3 to
   171.0 ms for a true 50 ms, while R and t stayed right. It also explains the 4.9 ms case of the sweep
   (estimate 504.9 ms, first-event gap 504.9 ms). Measured against the first-event gap, the mean error of the 75
   cases is 0.25 ms and the largest 0.93 ms. The value is usable if the two first time stamps are added back;
   the script does not print them.
2. **The denoising of the paper is commented out** (`esim_ssac.py:57`). It is not needed for clean ESIM events. With
   uniform noise of 0.05 events per pixel and second on our events, the released script fails (R error 22 to
   33 deg, offset error up to 10.2 ms). With that line enabled in a scratch copy, and the released `nb_points` and `radius`,
   the same 5 runs give 0.36 ms and 0.29 deg.
3. **Resolution.** The released search has 10 ms steps, no refinement or fit, and the log prints whole milliseconds. The
   "sub-millisecond" of the README needs another `time_search_*` range in the YAML; it is then reached.
4. **Calibrated F with two different cameras** (`esim_ssac.py:104`): `inv(K1)' E inv(K2)` should have K1 and K2 exchanged
   for the convention used everywhere else (`right' F left = 0`, line 305). No effect here, since K1 = K2. With
   K2 = (210, 168, 135) exact points get 10.6 px instead of 0. It only touches the comparison curve and only with
   `import_params_from_yaml: 1`.
5. `recoverPose` gets right points first although E maps left to right (line 310). In all our tests the
   chosen solution was the same as with the other order, so this is **not** reported as a fault.
6. `config/draw_viewpoint.json` and `graph_renderoption.json` are not in the repository; Open3D only warns.
   The authors' drawing function was also run with a real window under Xvfb and finished.


## How to reproduce

```
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/wlxing1901__event-sync.git
cd wlxing1901__event-sync
docker build -t osrr/wlxing1901__event-sync:demo .
docker run --rm osrr/wlxing1901__event-sync:demo
# the whole table (about 60 minutes)
docker run --rm -e OPENBLAS_NUM_THREADS=1 \
  osrr/wlxing1901__event-sync:demo python /opt/eventsync/sweep.py /tmp/sweep 5 2
```

With the authors' event files in `<data>` (`left.txt`, `right.txt`), see the header of the Dockerfile.

## Limitations / notes

- Own events (a noise-free ball, not the authors' drone in ESIM) and a stand-in for MATLAB. The agreement
  with the preprint's table shows that the released method reaches this accuracy, not that the
  authors' numbers were reproduced.
- The true offsets lie on the 0.1 ms grid.
- Not run: the 10 s table, the ZNCC baselines (not in the repository), the real recordings.
- Containers ran with 2 CPU cores; the build uses only pip wheels. Times are indicative.

## Reviewer note (2026-12-25)

- Computed again with an own script: the 348 matched points give 0.4108902 px to the calibrated F; both recorded curves have their minimum at 50 ms; the means of all 15 rows of the sweep, the 75 correct coarse results, and the mean errors of 0.42 ms (against the true offset) and 0.25 ms (against the first-event gap) agree. The standard deviations of our columns are those of the population (n, not n - 1).
- Read in the source: the time shift at `fx_load.py:20`, the disabled filter at `esim_ssac.py:57`, and the exchanged K1 and K2 at line 104 (no effect with equal cameras).
- The fine search covers only 5 ms around the coarse optimum, so it cannot show a larger error by itself; the 10 ms search over 2 s was right in all 75 cases.
- The preprint describes a statistical outlier removal, and the disabled line is a radius outlier removal. Our noise test uses the line in the code.
- `partial` stays: own events, a stand-in for the MATLAB function, and the reference numbers are from the preprint, not from the IROS paper.

## Test of this branch (2026-12-25)

Written by the AI agent that prepared this branch. The branch is upstream `6426ac3` plus `Dockerfile`, `.dockerignore`
and `docker/`. Compared with the scripts used above: the demo prints each criterion with its (unchanged) limit
and accepts event files of a user, the patches and `test_remarks.py` are new, and the simulator can give the right camera
another K. The released code is what runs in the demo; the patches are applied only in `test_remarks.py`.

**Demo.** Same values as above: all criteria are met, exit code 0 (1 if one is missed).

**User files.** 22 s of our simulated events (a sixth trajectory, seed 7) were written as `left.txt` and `right.txt` in the
authors' format and mounted at `/data`: the released search gave 50.0 ms and
the fine search 50.1 ms for a true 50 ms, with 0.41 deg for R and 0.14 deg for t (1 min, exit code 0).
The authors' own files were not available, so this path was not tested with them.

**Tests of the remarks** (`test_remarks.py`, own events, 90 deg, 50 ms, 5 trajectories; mean, and largest in brackets).
"Noise" is 0.05 events per pixel and second; "late" means that the first 120 ms of right events are missing.

| Events | Code | Offset error [ms] | R error [deg] | t error [deg] |
| --- | --- | --- | --- | --- |
| normal | released | 0.36 (0.50) | 0.20 (0.32) | 0.07 (0.11) |
| normal | `time_zero.diff` | 0.22 (0.50) | 0.44 (1.03) | 0.22 (0.62) |
| late | released | 119.92 (121.00) | 0.25 (0.36) | 0.11 (0.15) |
| late | `time_zero.diff` | 0.36 (0.70) | 0.31 (0.46) | 0.14 (0.22) |
| normal | `denoise.diff`, switch off | 0.36 (0.50) | 0.20 (0.32) | 0.07 (0.11) |
| normal | `denoise.diff`, switch on | 0.34 (0.60) | 0.20 (0.30) | 0.14 (0.22) |
| noise | released | 10.40 (17.00) | 25.91 (34.89) | 12.99 (16.60) |
| noise | `denoise.diff`, switch on | 0.36 (0.60) | 0.29 (0.58) | 0.09 (0.14) |
| late and noise | `denoise.diff`, switch on | 0.40 (0.90) | 0.31 (0.66) | 0.19 (0.43) |
| late and noise | all three patches, switch on | 0.18 (0.40) | 0.37 (0.77) | 0.21 (0.39) |

- *Time zero.* Over the 75 cases of the sweep, `time_zero.diff` lowers the mean offset error from 0.42 to 0.24 ms and the
  largest from 4.9 to 0.7 ms (47 cases better, 12 equal, 16 worse, by 0.5 ms at most). The mean R error stays at 0.23 deg and the
  mean t error goes from 0.19 to 0.17 deg. The mean of the 15 rows of the preprint's Table II is 0.23 ms.
- *R error in the normal case.* The larger value with `time_zero.diff` comes from the random draws of our LMedS: over 20 seeds on the
  saved matched points, the mean R error is 0.25 deg (released) and 0.27 deg (patched), and t 0.13 and 0.13 deg. So the 0.20 deg
  of the demo is also one draw; single draws went from 0.05 to 0.87 deg.
- *When time zero matters.* ESIM (read in its source, not run) makes no background events, so the first event of a window is
  the first one of the moving object. With an object in both views the gap is a fraction of a millisecond. The recorded
  curve of the authors for the calibrated F crosses at 49.97 ms, so their example is not affected. With background noise
  the first event comes at once, and the late object does no harm (row "late and noise").
- *Denoising.* With the switch off, the curves are byte-identical to the released ones. The noise series of the first finding
  used another search range (+-1000 ms) and gave offset errors up to 10.2 ms; here, with +-200 ms, up to 17.0 ms.
  The text of the preprint (Section IV-A) describes this very filter ("insufficient nearby events within a given
  radius"); only the caption of its Fig. 3 calls it statistical.
- *K1 and K2.* The preprint defines F = K2^-T [t]x R K1^-1, as in `calibrated_f.diff`. Exact points give 10.5977 px with line 104 and
  0.0000 px with the patch for K2 = (210, 168, 135), and 0.0000 px with both for equal cameras. In the whole script, with our events
  from two such cameras (2 trajectories), the calibrated distance goes from 10.02 to 0.31 px; offset, R and t do not change.
- *More about the sweep.* The row 60 deg / 500 ms is 12 times the preprint's value because of the single 4.9 ms case, and the row 90 deg / 500 ms
  is 2.4 times. With `time_zero.diff`, the 15 rows are 0.5 to 3.1 times the preprint's (0.10 to 0.44 ms).
- The data link was tried once more by a plain download: HTTP 404, "FILE NOT FOUND".
- `matlabengineforpython` is in the authors' `config/ssac.yml`, and the README explains its installation: nothing is missing there. The README
  calls the file `ssac.yaml`.
