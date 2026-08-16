from pathlib import Path
import sys
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRepAdaptor import BRepAdaptor_Surface


STEP_FILE = PROJECT_ROOT / "data" / "Part3.stp"

X_POS = [28, 30, 31, 33, 353, 354, 355, 361, 362, 363, 395, 403]
X_NEG = [10, 12, 13, 15, 336, 344, 376, 377, 378, 384, 385, 386]

Y_POS = [394, 396, 402, 404]
Y_NEG = [335, 337, 343, 345]


def load_faces():

    reader = STEPControl_Reader()

    if reader.ReadFile(str(STEP_FILE)) != IFSelect_RetDone:
        raise RuntimeError("STEP file could not be read.")

    reader.TransferRoots()

    shape = reader.OneShape()

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    faces = []

    while explorer.More():
        faces.append(explorer.Current())
        explorer.Next()

    return faces


def face_samples(face):

    adaptor = BRepAdaptor_Surface(
        face,
        True,
    )

    u0 = adaptor.FirstUParameter()
    u1 = adaptor.LastUParameter()

    v0 = adaptor.FirstVParameter()
    v1 = adaptor.LastVParameter()

    samples = []

    for fu in np.linspace(0.0, 1.0, 3):

        for fv in np.linspace(0.0, 1.0, 3):

            u = u0 + fu * (u1 - u0)
            v = v0 + fv * (v1 - v0)

            p = adaptor.Value(u, v)

            samples.append(
                np.array(
                    [p.X(), p.Y(), p.Z()],
                    dtype=float,
                )
            )

    return samples


def collect_points(faces, ids):

    points = []

    for face_id in ids:

        face = faces[face_id - 1]

        points.extend(
            face_samples(face)
        )

    return np.asarray(points)


def oriented_bounds(points, axis):

    axis = np.asarray(axis, dtype=float)
    axis /= np.linalg.norm(axis)

    # Perpendicular horizontal axis
    v = np.array(
        [-axis[1], axis[0], 0.0],
        dtype=float,
    )

    v /= np.linalg.norm(v)

    u_values = points @ axis
    v_values = points @ v
    z_values = points[:, 2]

    return {
        "u_min": float(u_values.min()),
        "u_max": float(u_values.max()),
        "v_min": float(v_values.min()),
        "v_max": float(v_values.max()),
        "z_min": float(z_values.min()),
        "z_max": float(z_values.max()),
    }


def print_bounds(name, points, axis):

    b = oriented_bounds(points, axis)

    print()
    print(name)
    print("-" * len(name))

    print(
        f"U : {b['u_min']:.3f} -> {b['u_max']:.3f}"
    )

    print(
        f"V : {b['v_min']:.3f} -> {b['v_max']:.3f}"
    )

    print(
        f"Z : {b['z_min']:.3f} -> {b['z_max']:.3f}"
    )

    return b


def contains_bounds(container, target, tolerance=0.5):

    return (
        target["u_min"] >= container["u_min"] - tolerance
        and
        target["u_max"] <= container["u_max"] + tolerance
        and
        target["v_min"] >= container["v_min"] - tolerance
        and
        target["v_max"] <= container["v_max"] + tolerance
        and
        target["z_min"] >= container["z_min"] - tolerance
        and
        target["z_max"] <= container["z_max"] + tolerance
    )


def main():

    print()
    print("Y UNDERCUT vs X SLIDER COVERAGE")
    print("===============================")

    faces = load_faces()

    x_pos_points = collect_points(
        faces,
        X_POS,
    )

    x_neg_points = collect_points(
        faces,
        X_NEG,
    )

    y_pos_points = collect_points(
        faces,
        Y_POS,
    )

    y_neg_points = collect_points(
        faces,
        Y_NEG,
    )

    x_pos_axis = np.array(
        [0.8701, 0.4929, 0.0]
    )

    x_neg_axis = np.array(
        [-0.8701, -0.4929, 0.0]
    )

    print_bounds(
        "X+ UNDERCUT ENVELOPE",
        x_pos_points,
        x_pos_axis,
    )

    print_bounds(
        "X- UNDERCUT ENVELOPE",
        x_neg_points,
        x_neg_axis,
    )

    y_pos_bounds = print_bounds(
        "Y+ UNDERCUT ENVELOPE",
        y_pos_points,
        x_pos_axis,
    )

    y_neg_bounds = print_bounds(
        "Y- UNDERCUT ENVELOPE",
        y_neg_points,
        x_neg_axis,
    )

    x_pos_bounds = oriented_bounds(
        x_pos_points,
        x_pos_axis,
    )

    x_neg_bounds = oriented_bounds(
        x_neg_points,
        x_neg_axis,
    )

    print()
    print("COVERAGE RESULT")
    print("===============")

    y_pos_covered = contains_bounds(
        x_pos_bounds,
        y_pos_bounds,
    )

    y_neg_covered = contains_bounds(
        x_neg_bounds,
        y_neg_bounds,
    )

    print(
        f"Y+ covered by X+ : "
        f"{'YES' if y_pos_covered else 'NO'}"
    )

    print(
        f"Y- covered by X- : "
        f"{'YES' if y_neg_covered else 'NO'}"
    )

    print()

    if y_pos_covered and y_neg_covered:

        print(
            "CONCLUSION : "
            "Y SLIDERS MAY BE REDUNDANT."
        )

    else:

        print(
            "CONCLUSION : "
            "Y SLIDER GEOMETRY REQUIRES FURTHER ANALYSIS."
        )


if __name__ == "__main__":
    main()
