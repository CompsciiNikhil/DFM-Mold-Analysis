import math
import numpy as np


def fibonacci_directions(count=500):
    """
    Generate approximately uniform unit directions over the sphere.

    The six principal Cartesian directions are explicitly included:

        +X, -X
        +Y, -Y
        +Z, -Z

    The remaining directions are generated using Fibonacci
    spherical sampling.
    """

    if count < 6:
        raise ValueError(
            "count must be at least 6."
        )

    principal_directions = np.array([
        [1.0, 0.0, 0.0],
        [-1.0, 0.0, 0.0],

        [0.0, 1.0, 0.0],
        [0.0, -1.0, 0.0],

        [0.0, 0.0, 1.0],
        [0.0, 0.0, -1.0],
    ], dtype=float)

    fibonacci_count = count - 6

    directions = []

    golden_angle = (
        math.pi * (3.0 - math.sqrt(5.0))
    )

    for i in range(fibonacci_count):

        if fibonacci_count == 1:
            y = 0.0
        else:
            y = 1.0 - (
                2.0 * i / (fibonacci_count - 1)
            )

        radius = math.sqrt(
            max(0.0, 1.0 - y * y)
        )

        theta = golden_angle * i

        x = math.cos(theta) * radius
        z = math.sin(theta) * radius

        direction = np.array(
            [x, y, z],
            dtype=float,
        )

        directions.append(direction)

    directions = np.asarray(
        directions,
        dtype=float,
    )

    return np.vstack([
        directions,
        principal_directions,
    ])