import numpy as np


def evaluate_undercuts(normals, direction, threshold=0.0):
    """
    Estimate undercut-facing samples for a candidate direction.
    """

    direction = np.asarray(direction, dtype=float)
    direction /= np.linalg.norm(direction)

    dots = normals @ direction

    undercut_mask = dots < threshold

    return {
        "undercut_samples": int(np.sum(undercut_mask)),
        "total_samples": int(len(dots)),
        "undercut_ratio": float(np.mean(undercut_mask)),
        "min_dot": float(np.min(dots)),
        "max_dot": float(np.max(dots)),
    }