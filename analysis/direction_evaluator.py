import numpy as np

from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer

from geometry.normal_sampler import sample_face_normals


def collect_face_normals(shape, samples_u=3, samples_v=3):
    """Collect all sampled face normals."""

    explorer = TopExp_Explorer(shape, TopAbs_FACE)

    normals = []

    while explorer.More():

        face = explorer.Current()

        samples = sample_face_normals(
            face,
            samples_u,
            samples_v,
        )

        for _, _, normal in samples:

            normals.append([
                normal.X(),
                normal.Y(),
                normal.Z(),
            ])

        explorer.Next()

    return np.asarray(normals, dtype=float)


def evaluate_direction(normals, direction):
    """
    Evaluate one candidate mold direction.

    Returns basic normal-alignment statistics.
    """

    direction = np.asarray(direction, dtype=float)

    direction /= np.linalg.norm(direction)

    dots = normals @ direction

    return {
        "mean_abs_dot": float(np.mean(np.abs(dots))),
        "mean_dot": float(np.mean(dots)),
        "min_dot": float(np.min(dots)),
        "max_dot": float(np.max(dots)),
        "positive_ratio": float(np.mean(dots > 0.0)),
        "negative_ratio": float(np.mean(dots < 0.0)),
    }