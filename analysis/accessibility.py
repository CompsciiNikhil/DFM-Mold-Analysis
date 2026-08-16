import numpy as np


def face_accessibility(normals, direction, threshold=0.0):
    """
    Estimate how much of a face is accessible from a mold direction.

    Returns a value between 0 and 1.
    """

    if not normals:
        return 0.0

    direction = np.asarray(direction, dtype=float)
    direction /= np.linalg.norm(direction)

    dots = []

    for _, _, normal in normals:
        n = np.array([
            normal.X(),
            normal.Y(),
            normal.Z(),
        ])

        dots.append(float(np.dot(n, direction)))

    dots = np.asarray(dots)

    return float(np.mean(dots >= threshold))