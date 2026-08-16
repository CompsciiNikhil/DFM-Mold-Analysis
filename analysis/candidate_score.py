import numpy as np


def score_candidate(
    mean_abs_dot,
    undercut_ratio,
    accessibility,
):
    """
    Combined preliminary mold-direction score.

    Higher is better.
    """

    score = (
        0.4 * mean_abs_dot
        + 0.3 * (1.0 - undercut_ratio)
        + 0.3 * accessibility
    )

    return float(score)