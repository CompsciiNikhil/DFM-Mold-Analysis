import math


def calculate_chain_metrics(points):
    if len(points) < 2:
        return {
            "length": 0.0,
            "z_min": 0.0,
            "z_max": 0.0,
            "x_min": 0.0,
            "x_max": 0.0,
            "y_min": 0.0,
            "y_max": 0.0,
        }

    length = 0.0

    for i in range(len(points)):
        a = points[i]
        b = points[(i + 1) % len(points)]

        dx = b[0] - a[0]
        dy = b[1] - a[1]
        dz = b[2] - a[2]

        length += math.sqrt(
            dx * dx +
            dy * dy +
            dz * dz
        )

    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    zs = [p[2] for p in points]

    return {
        "length": length,
        "z_min": min(zs),
        "z_max": max(zs),
        "x_min": min(xs),
        "x_max": max(xs),
        "y_min": min(ys),
        "y_max": max(ys),
    }