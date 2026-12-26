"""Run the authors' src/esim_ssac.py unchanged, without windows.

The script reads a fixed path, /home/wlxing/Codes/ssac_github/config/test/test.yaml;
this launcher passes another file to the same load_config() when EVENTSYNC_CONFIG
is set. Open3D and Matplotlib windows are closed immediately.
"""
import os
import runpy
import sys

import matplotlib

SRC = os.environ.get("EVENTSYNC_SRC", "/home/wlxing/Codes/ssac_github/src")


class NoWindow:
    """Takes the place of open3d.visualization.Visualizer."""

    def __getattr__(self, _name):
        return lambda *args, **kwargs: self


def main():
    """Install the headless replacements and start the script."""
    sys.path.insert(0, SRC)
    matplotlib.use("Agg")
    matplotlib.use = lambda *args, **kwargs: None  # the script asks for TkAgg
    import matplotlib.pyplot as plt
    import open3d as o3d

    plt.show = lambda *args, **kwargs: plt.close("all")
    o3d.visualization.Visualizer = NoWindow

    import fx_utilities
    if os.environ.get("EVENTSYNC_FAST") == "1":
        # only a check that logs an error; it reads all events 1600 times per step
        fx_utilities.is_sorted = lambda _times: True
    config = os.environ.get("EVENTSYNC_CONFIG")
    if config:
        original = fx_utilities.load_config
        fx_utilities.load_config = lambda _path: original(config)
    runpy.run_path(os.path.join(SRC, "esim_ssac.py"), run_name="__main__")


if __name__ == "__main__":
    main()
