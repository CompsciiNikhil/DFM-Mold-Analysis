import numpy as np


DEFAULT_NORMAL_TOLERANCE = 0.05


def classify_face_normals(
    normals,
    direction,
    tolerance=DEFAULT_NORMAL_TOLERANCE,
):
    """
    Classify a face based on its sampled surface normals.

    Classification:

        +1 -> predominantly accessible from +direction
        -1 -> predominantly accessible from -direction
         0 -> neutral / perpendicular

    A dot product whose absolute value is below
    `tolerance` is treated as neutral.

    This prevents floating-point noise around zero
    from incorrectly classifying vertical faces.
    """

    if not normals:
        return 0

    direction = np.asarray(
        direction,
        dtype=float,
    )

    length = np.linalg.norm(direction)

    if length == 0:
        raise ValueError(
            "Direction cannot have zero length."
        )

    direction = direction / length

    positive = 0
    negative = 0

    for _, _, normal in normals:

        n = np.array([
            normal.X(),
            normal.Y(),
            normal.Z(),
        ], dtype=float)

        n_length = np.linalg.norm(n)

        if n_length == 0:
            continue

        n = n / n_length

        dot = float(
            np.dot(n, direction)
        )

        if dot > tolerance:

            positive += 1

        elif dot < -tolerance:

            negative += 1

        # Otherwise the sample is neutral.

    if positive > negative:
        return 1

    if negative > positive:
        return -1

    return 0


def find_candidate_parting_edges(
    face_edges,
    edge_faces,
    face_classifications,
):
    """
    Find edges whose two neighboring faces belong to
    opposite mold sides.

    Neutral faces are deliberately excluded.
    """

    candidate_edges = []

    for edge_id, faces in edge_faces.items():

        if len(faces) != 2:
            continue

        face_a, face_b = faces

        class_a = face_classifications.get(
            face_a,
            0,
        )

        class_b = face_classifications.get(
            face_b,
            0,
        )

        if class_a == 0 or class_b == 0:
            continue

        if class_a * class_b == -1:
            candidate_edges.append(
                edge_id
            )

    return candidate_edges