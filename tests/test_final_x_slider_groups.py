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

X_POS = [
    28, 30, 31, 33,
    353, 354, 355,
    361, 362, 363,
    395, 403,
]

X_NEG = [
    10, 12, 13, 15,
    336, 344,
    376, 377, 378,
    384, 385, 386,
]

Y_POS = [
    394, 396, 402, 404,
]

Y_NEG = [
    335, 337, 343, 345,
]


def load_faces():

    reader = STEPControl_Reader()

    if reader.ReadFile(str(STEP_FILE)) != IFSelect_RetDone:
        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    shape = reader.OneShape()

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    faces = []

    while explorer.More():

        faces.append(
            explorer.Current()
        )

        explorer.Next()

    return faces


def sample_face(face):

    adaptor = BRepAdaptor_Surface(
        face,
        True,
    )

    u0 = adaptor.FirstUParameter()
    u1 = adaptor.LastUParameter()

    v0 = adaptor.FirstVParameter()
    v1 = adaptor.LastVParameter()

    points = []

    for fu in np.linspace(
        0.0,
        1.0,
        5,
    ):

        for fv in np.linspace(
            0.0,
            1.0,
            5,
        ):

            u = u0 + fu * (
                u1 - u0
            )

            v = v0 + fv * (
                v1 - v0
            )

            p = adaptor.Value(
                u,
                v,
            )

            points.append([
                p.X(),
                p.Y(),
                p.Z(),
            ])

    return points


def collect_points(
    faces,
    ids,
):

    points = []

    for face_id in ids:

        points.extend(
            sample_face(
                faces[face_id - 1]
            )
        )

    return np.asarray(
        points,
        dtype=float,
    )


def envelope(
    points,
    axis,
):

    axis = np.asarray(
        axis,
        dtype=float,
    )

    axis /= np.linalg.norm(
        axis
    )

    v_axis = np.array([
        -axis[1],
        axis[0],
        0.0,
    ])

    v_axis /= np.linalg.norm(
        v_axis
    )

    u = points @ axis
    v = points @ v_axis
    z = points[:, 2]

    return {
        "u_min": float(u.min()),
        "u_max": float(u.max()),
        "v_min": float(v.min()),
        "v_max": float(v.max()),
        "z_min": float(z.min()),
        "z_max": float(z.max()),
    }


def print_envelope(
    name,
    points,
    axis,
):

    e = envelope(
        points,
        axis,
    )

    print()
    print(name)
    print("-" * len(name))

    print(
        f"U : {e['u_min']:.3f}"
        f" -> {e['u_max']:.3f}"
    )

    print(
        f"V : {e['v_min']:.3f}"
        f" -> {e['v_max']:.3f}"
    )

    print(
        f"Z : {e['z_min']:.3f}"
        f" -> {e['z_max']:.3f}"
    )

    print(
        f"U span : "
        f"{e['u_max'] - e['u_min']:.3f}"
    )

    print(
        f"V span : "
        f"{e['v_max'] - e['v_min']:.3f}"
    )

    print(
        f"Z span : "
        f"{e['z_max'] - e['z_min']:.3f}"
    )

    return e


def main():

    print()
    print(
        "FINAL X SLIDER FEATURE GROUPS"
    )
    print(
        "============================"
    )

    faces = load_faces()

    # -----------------------------------------------------
    # MERGED FEATURE GROUPS
    # -----------------------------------------------------

    x_pos_faces = (
        X_POS
        + Y_POS
    )

    x_neg_faces = (
        X_NEG
        + Y_NEG
    )

    x_pos_axis = np.array([
        0.8701,
        0.4929,
        0.0,
    ])

    x_neg_axis = np.array([
        -0.8701,
        -0.4929,
        0.0,
    ])

    x_pos_points = collect_points(
        faces,
        x_pos_faces,
    )

    x_neg_points = collect_points(
        faces,
        x_neg_faces,
    )

    print()
    print(
        "X+ FEATURE GROUP"
    )
    print(
        "----------------"
    )

    print(
        "Faces:",
        x_pos_faces,
    )

    print_envelope(
        "X+ MERGED ENVELOPE",
        x_pos_points,
        x_pos_axis,
    )

    print()
    print(
        "X- FEATURE GROUP"
    )
    print(
        "----------------"
    )

    print(
        "Faces:",
        x_neg_faces,
    )

    print_envelope(
        "X- MERGED ENVELOPE",
        x_neg_points,
        x_neg_axis,
    )

    print()
    print(
        "ARCHITECTURE"
    )
    print(
        "============"
    )

    print(
        "X+ faces :",
        len(x_pos_faces),
    )

    print(
        "X- faces :",
        len(x_neg_faces),
    )

    print()
    print(
        "Y+ merged into X+ : YES"
    )

    print(
        "Y- merged into X- : YES"
    )

    print(
        "Independent Y sliders : NO"
    )


if __name__ == "__main__":
    main()
