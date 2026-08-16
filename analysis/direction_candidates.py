import numpy as np


def normalize(direction):
    direction = np.asarray(direction, dtype=float)

    length = np.linalg.norm(direction)

    if length == 0:
        raise ValueError("Direction cannot have zero length.")

    return direction / length


def generate_principal_directions():
    """
    Return the six principal Cartesian directions.
    """

    directions = np.array([
        [1.0, 0.0, 0.0],
        [-1.0, 0.0, 0.0],

        [0.0, 1.0, 0.0],
        [0.0, -1.0, 0.0],

        [0.0, 0.0, 1.0],
        [0.0, 0.0, -1.0],
    ])

    return np.array([
        normalize(direction)
        for direction in directions
    ])