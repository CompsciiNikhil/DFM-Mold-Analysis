import numpy as np


def _normalize_direction(direction):
    """
    Normalize a mold direction vector.
    """

    direction = np.asarray(
        direction,
        dtype=float,
    )

    magnitude = np.linalg.norm(direction)

    if magnitude < 1e-12:
        raise ValueError(
            "Mold direction cannot be zero."
        )

    return direction / magnitude


def _normal_to_array(normal):
    """
    Convert an OpenCASCADE normal to NumPy.
    """

    return np.array(
        [
            normal.X(),
            normal.Y(),
            normal.Z(),
        ],
        dtype=float,
    )


def draft_angle_from_normal(normal, direction):
    """
    Calculate mold draft angle from a surface normal.

    The draft angle is measured between the surface
    itself and the mold pull direction.

    Therefore:

        normal parallel to mold direction
            -> 90 degree draft

        normal perpendicular to mold direction
            -> 0 degree draft

    Returns:
        Draft angle in degrees, in the range [0, 90].
    """

    direction = _normalize_direction(direction)

    n = _normal_to_array(normal)

    magnitude = np.linalg.norm(n)

    if magnitude < 1e-12:
        return 0.0

    n /= magnitude

    dot = float(
        np.dot(n, direction)
    )

    # Draft magnitude does not care whether the face
    # normal points with or against the mold direction.
    dot = np.clip(
        abs(dot),
        0.0,
        1.0,
    )

    normal_angle = np.degrees(
        np.arccos(dot)
    )

    draft_angle = 90.0 - normal_angle

    return float(
        np.clip(
            draft_angle,
            0.0,
            90.0,
        )
    )


def analyze_face_draft(
    normals,
    direction,
):
    """
    Analyze draft across one face.

    Parameters
    ----------
    normals:
        Output from sample_face_normals().

    direction:
        Mold pull direction.

    Returns
    -------
    Dictionary containing draft statistics.
    """

    if not normals:

        return {
            "sample_count": 0,
            "min_draft": None,
            "max_draft": None,
            "mean_draft": None,
            "below_1_deg": 0,
            "below_2_deg": 0,
            "below_3_deg": 0,
            "above_3_deg": 0,
        }

    draft_angles = []

    for _, _, normal in normals:

        angle = draft_angle_from_normal(
            normal,
            direction,
        )

        draft_angles.append(angle)

    draft_angles = np.asarray(
        draft_angles,
        dtype=float,
    )

    return {
        "sample_count": int(
            len(draft_angles)
        ),

        "min_draft": float(
            np.min(draft_angles)
        ),

        "max_draft": float(
            np.max(draft_angles)
        ),

        "mean_draft": float(
            np.mean(draft_angles)
        ),

        "below_1_deg": int(
            np.sum(
                draft_angles < 1.0
            )
        ),

        "below_2_deg": int(
            np.sum(
                draft_angles < 2.0
            )
        ),

        "below_3_deg": int(
            np.sum(
                draft_angles < 3.0
            )
        ),

        "above_3_deg": int(
            np.sum(
                draft_angles >= 3.0
            )
        ),
    }


def classify_draft(
    draft_angle,
    minimum_draft=3.0,
):
    """
    Classify draft magnitude.

    GOOD:
        Draft meets or exceeds the required value.

    LOW:
        Draft is below the required value.

    Undercut classification is intentionally
    handled separately.
    """

    if draft_angle >= minimum_draft:
        return "GOOD"

    return "LOW"