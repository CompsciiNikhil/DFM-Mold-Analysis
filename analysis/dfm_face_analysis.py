import numpy as np

from geometry.normal_sampler import sample_face_normals

from analysis.accessibility import (
    face_accessibility,
)

from analysis.draft_analysis import (
    analyze_face_draft,
    classify_draft,
)

from analysis.parting_boundary import (
    classify_normal,
)


def analyze_face(
    face,
    direction,
    minimum_draft=3.0,
    samples_u=3,
    samples_v=3,
):
    """
    Perform face-level DFM analysis.

    This performs the local face analysis:

        1. Surface normal sampling
        2. Draft analysis
        3. Accessibility analysis
        4. Directional orientation analysis

    Geometric undercut detection is intentionally
    performed separately because it requires the
    complete B-Rep shape.

    Returns
    -------
    dict
        Face-level analysis result.
    """

    # -----------------------------------------------------
    # NORMAL SAMPLING
    # -----------------------------------------------------

    normals = sample_face_normals(
        face,
        samples_u,
        samples_v,
    )

    # -----------------------------------------------------
    # DRAFT
    # -----------------------------------------------------

    draft = analyze_face_draft(
        normals,
        direction,
    )

    # -----------------------------------------------------
    # ACCESSIBILITY
    # -----------------------------------------------------

    accessibility = face_accessibility(
        normals,
        direction,
    )

    # -----------------------------------------------------
    # SIGNED DIRECTION CLASSIFICATION
    # -----------------------------------------------------

    classifications = []

    for _, _, normal in normals:

        classification = classify_normal(
            normal,
            direction,
        )

        classifications.append(
            classification
        )

    classifications = np.asarray(
        classifications,
        dtype=int,
    )

    positive_ratio = 0.0
    neutral_ratio = 0.0
    negative_ratio = 0.0

    if len(classifications) > 0:

        positive_ratio = float(
            np.mean(
                classifications == 1
            )
        )

        neutral_ratio = float(
            np.mean(
                classifications == 0
            )
        )

        negative_ratio = float(
            np.mean(
                classifications == -1
            )
        )

    # -----------------------------------------------------
    # DRAFT STATUS
    # -----------------------------------------------------

    draft_status = None

    if draft["mean_draft"] is not None:

        draft_status = classify_draft(
            draft["mean_draft"],
            minimum_draft,
        )

    # -----------------------------------------------------
    # RESULT
    # -----------------------------------------------------

    return {

        "sample_count": len(normals),

        "draft": draft,

        "draft_status": draft_status,

        "accessibility": accessibility,

        "positive_ratio": positive_ratio,

        "neutral_ratio": neutral_ratio,

        "negative_ratio": negative_ratio,

        # -------------------------------------------------
        # ORIENTATION
        # -------------------------------------------------
        #
        # This identifies a candidate for geometric
        # undercut testing.
        #
        # It is NOT itself a confirmed undercut.

        "opposite_facing": (
            negative_ratio > 0.5
        ),

        # -------------------------------------------------
        # GEOMETRIC UNDERCUT
        # -------------------------------------------------
        #
        # These are populated later by
        # merge_undercut_result().
        #

        "geometric_undercut": False,

        "undercut_confidence": None,

        "undercut_blocked_ratio": 0.0,

        "undercut_accessible_ratio": 0.0,

        "undercut_blocked_samples": 0,

        "undercut_clear_samples": 0,
    }


def merge_undercut_result(
    face_result,
    undercut_result,
):
    """
    Merge the geometric undercut analysis into
    an existing face-level analysis result.

    Parameters
    ----------
    face_result:
        Result returned by analyze_face().

    undercut_result:
        Result returned by evaluate_face_undercut()
        or analyze_face_undercut().

    Returns
    -------
    dict
        Updated face-level analysis result.
    """

    if face_result is None:

        return face_result

    if undercut_result is None:

        return face_result

    undercut = undercut_result.get(
        "undercut",
        undercut_result,
    )

    face_result[
        "geometric_undercut"
    ] = bool(
        undercut.get(
            "geometric_undercut",
            False,
        )
    )

    face_result[
        "undercut_confidence"
    ] = undercut.get(
        "undercut_confidence"
    )

    face_result[
        "undercut_blocked_ratio"
    ] = float(
        undercut.get(
            "blocked_ratio",
            0.0,
        )
    )

    face_result[
        "undercut_accessible_ratio"
    ] = float(
        undercut.get(
            "accessible_ratio",
            0.0,
        )
    )

    face_result[
        "undercut_blocked_samples"
    ] = int(
        undercut.get(
            "blocked_samples",
            0,
        )
    )

    face_result[
        "undercut_clear_samples"
    ] = int(
        undercut.get(
            "clear_samples",
            0,
        )
    )

    return face_result


def classify_face_result(
    result,
):
    """
    Convert numerical face analysis into a
    high-level DFM classification.

    Classification priority:

        UNDERCUT
            Confirmed geometric undercut.

        NEUTRAL
            Face is predominantly perpendicular
            to the mold direction.

        LOW_DRAFT
            Face has insufficient draft.

        OPPOSITE_FACING
            Face predominantly faces opposite to
            the selected mold direction.

        OK
            Face otherwise satisfies the analysis.
    """

    if result["sample_count"] == 0:

        return "UNANALYZED"

    # -----------------------------------------------------
    # 1. TRUE GEOMETRIC UNDERCUT
    # -----------------------------------------------------

    if result.get(
        "geometric_undercut",
        False,
    ):

        return "UNDERCUT"

    # -----------------------------------------------------
    # 2. LOW DRAFT
    # -----------------------------------------------------

    if result["draft_status"] == "LOW":

        return "LOW_DRAFT"

    # -----------------------------------------------------
    # 3. NEUTRAL
    # -----------------------------------------------------

    if result["neutral_ratio"] > 0.5:

        return "NEUTRAL"

    # -----------------------------------------------------
    # 4. OPPOSITE FACING
    # -----------------------------------------------------

    if result.get(
        "opposite_facing",
        False,
    ):

        return "OPPOSITE_FACING"

    # -----------------------------------------------------
    # 5. OK
    # -----------------------------------------------------

    return "OK"