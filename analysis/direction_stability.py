import numpy as np

from analysis.mold_direction_score import score_direction


def stability_score(normals_3x3, normals_5x5, direction):
    result_3 = score_direction(normals_3x3, direction)
    result_5 = score_direction(normals_5x5, direction)

    score_difference = abs(
        result_3["score"] - result_5["score"]
    )

    return {
        "score_3x3": result_3["score"],
        "score_5x5": result_5["score"],
        "difference": score_difference,
    }