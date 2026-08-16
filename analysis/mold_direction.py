import numpy as np

from analysis.direction_evaluator import (
    collect_face_normals,
)

from analysis.direction_ranking import (
    rank_directions,
)

from analysis.direction_stability import (
    stability_score,
)

from analysis.undercut_detection import (
    evaluate_direction_geometric,
)

from parting_line.directions import (
    fibonacci_directions,
)


# =========================================================
# LEGACY / DEFAULT MOLD DIRECTION
# =========================================================

MOLD_DIRECTION = np.array(
    [
        0.0,
        0.0,
        1.0,
    ],
    dtype=float,
)


# =========================================================
# CONFIGURATION
# =========================================================

DIRECTION_COUNT = 500

DEFAULT_TOP_K = 10

NORMAL_SAMPLES_U = 3
NORMAL_SAMPLES_V = 3

STABILITY_SAMPLES_U = 5
STABILITY_SAMPLES_V = 5

GEOMETRIC_SAMPLES_U = 3
GEOMETRIC_SAMPLES_V = 3

GEOMETRIC_RAY_LENGTH = 100.0

GEOMETRIC_OFFSET_DISTANCE = 0.01

GEOMETRIC_MINIMUM_HIT_DISTANCE = 0.05

GEOMETRIC_MINIMUM_DRAFT = 3.0


# =========================================================
# NORMALIZATION
# =========================================================

def normalize_direction(
    direction,
):
    """
    Normalize a direction vector.
    """

    direction = np.asarray(
        direction,
        dtype=float,
    )

    magnitude = np.linalg.norm(
        direction
    )

    if magnitude <= 1e-12:

        raise ValueError(
            "Direction cannot have zero length."
        )

    return direction / magnitude


# =========================================================
# LEGACY / AUTOMATIC API
# =========================================================

def get_mold_direction(
    shape=None,
):
    """
    Return the mold direction.

    If a B-Rep shape is supplied, automatically select
    the best mold direction.

    If no shape is supplied, return the legacy +Z
    direction for backwards compatibility.
    """

    if shape is not None:

        result = select_mold_direction(
            shape
        )

        return normalize_direction(
            result["direction"]
        )

    return normalize_direction(
        MOLD_DIRECTION.copy()
    )


# =========================================================
# AUTOMATIC MOLD-DIRECTION SELECTION
# =========================================================

def select_mold_direction(
    shape,
    direction_count=DIRECTION_COUNT,
    top_k=DEFAULT_TOP_K,
    samples_u=NORMAL_SAMPLES_U,
    samples_v=NORMAL_SAMPLES_V,
):
    """
    Automatically select the best mold direction.

    Pipeline
    --------

    Stage 1
        Collect face normals.

    Stage 2
        Generate candidate directions.

    Stage 3
        Perform fast normal-based ranking.

    Stage 4
        Geometrically validate the Top-K candidates
        using the actual B-Rep undercut engine.

    Stage 5
        Select the geometrically best candidate.

    Stage 6
        Validate stability using 3x3 and 5x5
        normal sampling.
    """

    if shape is None:

        raise ValueError(
            "shape cannot be None."
        )

    if direction_count < 6:

        raise ValueError(
            "direction_count must be at least 6."
        )

    if top_k < 1:

        raise ValueError(
            "top_k must be at least 1."
        )

    # -----------------------------------------------------
    # COLLECT NORMALS
    # -----------------------------------------------------

    normals = collect_face_normals(
        shape,
        samples_u,
        samples_v,
    )

    if normals.size == 0:

        raise RuntimeError(
            "No face normals could be collected."
        )

    # -----------------------------------------------------
    # GENERATE CANDIDATE DIRECTIONS
    # -----------------------------------------------------

    directions = fibonacci_directions(
        direction_count
    )

    # -----------------------------------------------------
    # STAGE 1:
    # FAST NORMAL-BASED RANKING
    # -----------------------------------------------------

    ranked = rank_directions(
        normals,
        directions,
        top_k=top_k,
    )

    if not ranked:

        raise RuntimeError(
            "No mold-direction candidates were generated."
        )

    # -----------------------------------------------------
    # STAGE 2:
    # GEOMETRIC VALIDATION
    # -----------------------------------------------------

    geometric_candidates = []

    for rank, candidate in enumerate(
        ranked,
        start=1,
    ):

        direction = normalize_direction(
            candidate["direction"]
        )

        geometric = (
            evaluate_direction_geometric(
                shape,
                direction,
                samples_u=GEOMETRIC_SAMPLES_U,
                samples_v=GEOMETRIC_SAMPLES_V,
                ray_length=GEOMETRIC_RAY_LENGTH,
                offset_distance=(
                    GEOMETRIC_OFFSET_DISTANCE
                ),
                minimum_hit_distance=(
                    GEOMETRIC_MINIMUM_HIT_DISTANCE
                ),
                minimum_draft=(
                    GEOMETRIC_MINIMUM_DRAFT
                ),
            )
        )

        geometric_candidates.append(
            {
                "normal_rank": rank,

                "direction": direction,

                "normal_score": float(
                    candidate["score"]
                ),

                "normal_undercut_ratio": float(
                    candidate[
                        "undercut_ratio"
                    ]
                ),

                "mean_abs_dot": float(
                    candidate[
                        "mean_abs_dot"
                    ]
                ),

                "opposite_face_count": int(
                    geometric[
                        "opposite_face_count"
                    ]
                ),

                "tested_face_count": int(
                    geometric[
                        "tested_face_count"
                    ]
                ),

                "geometric_undercut_count": int(
                    geometric[
                        "geometric_undercut_count"
                    ]
                ),

                "geometric_clear_count": int(
                    geometric[
                        "geometric_clear_count"
                    ]
                ),

                "geometric_undercut_ratio": float(
                    geometric[
                        "geometric_undercut_ratio"
                    ]
                ),

                "geometric_accessibility": float(
                    geometric[
                        "geometric_accessibility"
                    ]
                ),

                "undercut_faces": (
                    geometric[
                        "undercut_faces"
                    ]
                ),
            }
        )

    # -----------------------------------------------------
    # STAGE 2 SELECTION
    # -----------------------------------------------------
    #
    # Primary:
    #     lowest geometric undercut count
    #
    # Secondary:
    #     highest geometric accessibility
    #
    # Tertiary:
    #     highest normal-based score
    #
    # This keeps the actual B-Rep result as the
    # primary manufacturability criterion while
    # preserving the existing normal ranking as
    # a deterministic tie-breaker.
    # -----------------------------------------------------

    geometric_candidates.sort(
        key=lambda item: (
            item[
                "geometric_undercut_count"
            ],
            -item[
                "geometric_accessibility"
            ],
            -item[
                "normal_score"
            ],
        )
    )

    best = geometric_candidates[0]

    best_direction = normalize_direction(
        best["direction"]
    )

    # -----------------------------------------------------
    # STAGE 3:
    # STABILITY ANALYSIS
    # -----------------------------------------------------

    normals_3x3 = normals

    normals_5x5 = collect_face_normals(
        shape,
        STABILITY_SAMPLES_U,
        STABILITY_SAMPLES_V,
    )

    stability = stability_score(
        normals_3x3,
        normals_5x5,
        best_direction,
    )

    # -----------------------------------------------------
    # RETURN
    # -----------------------------------------------------

    return {
        "direction": best_direction,

        "score": float(
            best["normal_score"]
        ),

        "undercut_ratio": float(
            best[
                "normal_undercut_ratio"
            ]
        ),

        "mean_abs_dot": float(
            best[
                "mean_abs_dot"
            ]
        ),

        "ranking": ranked,

        "geometric_ranking": (
            geometric_candidates
        ),

        "geometric": {
            "opposite_face_count": int(
                best[
                    "opposite_face_count"
                ]
            ),

            "tested_face_count": int(
                best[
                    "tested_face_count"
                ]
            ),

            "geometric_undercut_count": int(
                best[
                    "geometric_undercut_count"
                ]
            ),

            "geometric_clear_count": int(
                best[
                    "geometric_clear_count"
                ]
            ),

            "geometric_undercut_ratio": float(
                best[
                    "geometric_undercut_ratio"
                ]
            ),

            "geometric_accessibility": float(
                best[
                    "geometric_accessibility"
                ]
            ),

            "undercut_faces": (
                best[
                    "undercut_faces"
                ]
            ),
        },

        "candidate_count": int(
            len(directions)
        ),

        "normal_count_3x3": int(
            len(normals_3x3)
        ),

        "normal_count_5x5": int(
            len(normals_5x5)
        ),

        "stability": stability,
    }


# =========================================================
# CONVENIENCE FUNCTION
# =========================================================

def get_best_mold_direction(
    shape,
):
    """
    Return only the automatically selected
    mold direction.
    """

    result = select_mold_direction(
        shape
    )

    return result[
        "direction"
    ]