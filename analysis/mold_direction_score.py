import numpy as np


def score_direction(normals, direction):
    """
    Calculate a basic mold-direction score.

    Higher score = better candidate.
    """

    direction = np.asarray(direction, dtype=float)
    direction /= np.linalg.norm(direction)

    dots = normals @ direction

    mean_abs_dot = float(np.mean(np.abs(dots)))
    undercut_ratio = float(np.mean(dots < 0.0))

    score = (
        0.6 * mean_abs_dot
        + 0.4 * (1.0 - undercut_ratio)
    )

    return {
        "score": score,
        "mean_abs_dot": mean_abs_dot,
        "undercut_ratio": undercut_ratio,
    }