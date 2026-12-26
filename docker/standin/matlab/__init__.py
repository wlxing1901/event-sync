"""STAND-IN for the commercial MATLAB Engine API (not MathWorks code).

Only what src/esim_ssac.py uses: matlab.double and
matlab.engine.start_matlab().estimateFundamentalMatrix(p1, p2, 'NumTrials', n).
"""
import numpy as np


def double(values):
    """Return the values as a float array (MATLAB would copy them)."""
    return np.asarray(values, dtype=float)
