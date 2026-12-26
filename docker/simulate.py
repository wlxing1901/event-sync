"""Own event simulator (STAND-IN for the authors' ESIM recordings).

One bright ball moves on a random spline, seen by two fixed 346 x 260 cameras on a
circle around the scene centre, with K, R and t as in config/test/test.yaml
(X_right = R X_left + t). A pixel fires an event each time its log intensity
moves by the contrast threshold; times are interpolated between frames, as in ESIM.
No sensor noise. Output: "t x y polarity" text with one header line, as the
authors' loader expects.
"""
import argparse

import numpy as np
from scipy.interpolate import CubicSpline

WIDTH, HEIGHT = 346, 260
FOCAL, CX, CY = 200.0, 173.0, 130.0


def relative_pose(angle_deg, radius):
    """R and t of test.yaml for any angle between the lines of sight."""
    a = np.radians(angle_deg)
    rot = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    centre = np.array([0.0, 0.0, radius])
    return rot, centre - rot @ centre


def trajectory(rng, duration, knot, extent):
    """Random cubic spline around the origin; it starts at the scene centre."""
    knots = np.arange(-2 * knot, duration + 3 * knot, knot)
    points = rng.uniform(-1, 1, (len(knots), 3)) * np.asarray(extent)
    points[np.argmin(np.abs(knots - 1.0))] = 0.0
    return CubicSpline(knots, points)


def render(uv, radius_px):
    """Log intensity of an 8-bit-like image patch: soft-edged ball on grey."""
    half = int(np.ceil(radius_px + 3))
    x0, y0 = int(np.floor(uv[0])) - half, int(np.floor(uv[1])) - half
    xs = np.arange(x0, x0 + 2 * half + 2)
    ys = np.arange(y0, y0 + 2 * half + 2)
    dist = np.hypot(xs[None, :] - uv[0], ys[:, None] - uv[1])
    cover = np.clip(radius_px - dist + 0.5, 0.0, 1.0)
    return x0, y0, np.log(0.2 + 0.6 * cover)


def camera_events(points, times, ball, contrast, rng, camera=(FOCAL, CX, CY)):
    """Events of one camera (focal length, centre) for ball centres in its own frame."""
    focal, cx, cy = camera
    base = np.log(0.2)
    pad = 60  # room around the image, so that the ball can leave it
    ref = np.full((HEIGHT + 2 * pad, WIDTH + 2 * pad), base)
    ref += rng.uniform(-0.5, 0.5, ref.shape) * contrast  # random initial phase
    last = np.full(ref.shape, base)
    out = []
    old = None
    for k, (point, now) in enumerate(zip(points, times)):
        if point[2] < 0.5:
            box = None
        else:
            uv = np.array([focal * point[0] / point[2] + cx, focal * point[1] / point[2] + cy])
            x0, y0, img = render(uv, focal * ball / point[2])
            x0, y0 = x0 + pad, y0 + pad
            n = img.shape[0]
            inside = x0 >= 0 and y0 >= 0 and x0 + n <= ref.shape[1] and y0 + n <= ref.shape[0]
            box = (x0, y0, n, img) if inside else None
        boxes = [b for b in (old, box) if b is not None]
        old = box
        if not boxes:
            continue
        xa, ya = min(b[0] for b in boxes), min(b[1] for b in boxes)
        xb, yb = max(b[0] + b[2] for b in boxes), max(b[1] + b[2] for b in boxes)
        new = np.full((yb - ya, xb - xa), base)
        if box is not None:
            new[y0 - ya:y0 - ya + n, x0 - xa:x0 - xa + n] = img
        prev = last[ya:yb, xa:xb]
        level = ref[ya:yb, xa:xb]
        if k > 0:
            for sign in (1.0, -1.0):
                count = np.floor(np.maximum(sign * (new - level), 0) / contrast).astype(int)
                for step in range(1, count.max() + 1):
                    yy, xx = np.nonzero(count >= step)
                    cross = level[yy, xx] + sign * step * contrast
                    change = new[yy, xx] - prev[yy, xx]
                    frac = np.where(change == 0, 1.0, (cross - prev[yy, xx]) / np.where(change == 0, 1.0, change))
                    stamp = times[k - 1] + np.clip(frac, 0, 1) * (now - times[k - 1])
                    out.append(np.column_stack([stamp, xx + xa - pad, yy + ya - pad,
                                                np.full(len(xx), sign > 0)]))
                level += sign * count * contrast
        last[ya:yb, xa:xb] = new
    events = np.concatenate(out)
    keep = (events[:, 1] >= 0) & (events[:, 1] < WIDTH) & (events[:, 2] >= 0) & (events[:, 2] < HEIGHT)
    events = events[keep]
    return events[np.argsort(events[:, 0], kind="stable")]


def simulate(seed, angle, duration, radius=5.0, knot=0.5, extent=(2.5, 2.2, 2.5),
             ball=0.12, contrast=0.3, step=5e-4, right_camera=(FOCAL, CX, CY)):
    """Return left events, right events and the true R and t."""
    rng = np.random.default_rng(seed)
    times = np.arange(0.0, duration, step)
    world = trajectory(rng, duration, knot, extent)(times)
    rot, trans = relative_pose(angle, radius)
    left = world + np.array([0.0, 0.0, radius])
    right = left @ rot.T + trans
    return (camera_events(left, times, ball, contrast, rng),
            camera_events(right, times, ball, contrast, rng, right_camera), rot, trans)


def save(path, events):
    """Write the text format that read_events_from_txt() expects."""
    np.savetxt(path, events, fmt=["%.9f", "%d", "%d", "%d"],
               header="%d %d" % (WIDTH, HEIGHT), comments="")


def main():
    """Command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--angle", type=float, default=90.0)
    parser.add_argument("--duration", type=float, default=22.0)
    parser.add_argument("--left", required=True)
    parser.add_argument("--right", required=True)
    args = parser.parse_args()
    left, right, _, _ = simulate(args.seed, args.angle, args.duration)
    save(args.left, left)
    save(args.right, right)
    print("left events %d, right events %d" % (len(left), len(right)))


if __name__ == "__main__":
    main()
