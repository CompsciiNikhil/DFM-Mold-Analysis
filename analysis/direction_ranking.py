import numpy as np

from analysis.mold_direction_score import score_direction


def rank_directions(normals, directions, top_k=10):
    """
    Score and rank candidate mold directions.

    Returns the best candidates first.
    """

    results = []

    for direction in directions:

        result = score_direction(
            normals,
            direction,
        )

        results.append({
            "direction": np.asarray(direction),
            **result,
        })

    results.sort(
        key=lambda item: item["score"],
        reverse=True,
    )

    return results[:top_k]