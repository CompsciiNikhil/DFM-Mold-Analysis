import numpy as np

from geometry.normal_sampler import sample_face_normals


def analyze_face_normals(face, direction):
    """
    Analyze sampled normals of one face against a mold direction.

    Returns:
        minimum dot product
        maximum dot product
        average absolute dot product
    """

    samples = sample_face_normals(face, 3, 3)

    if not samples:
        return None

    dots = np.array([
        float(np.dot(
            direction,
            np.array([normal.X(), normal.Y(), normal.Z()])
        ))
        for _, _, normal in samples
    ])

    return {
        "min_dot": float(dots.min()),
        "max_dot": float(dots.max()),
        "mean_abs_dot": float(np.mean(np.abs(dots))),
    }