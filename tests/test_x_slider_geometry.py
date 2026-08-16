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
    394, 396, 402, 404,
]

X_NEG = [
    10, 12, 13, 15,
    336, 344,
    376, 377, 378,
    384, 385, 386,
    335, 337, 343, 345,
]


def load_shape():

    reader = STEPControl_Reader()

    if reader.ReadFile(str(STEP_FILE)) != IFSelect_RetDone:
        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    return reader.OneShape()


def load_faces(shape):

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

    for fu in np.linspace(0.0, 1.0, 5):

        for fv in np.linspace(0.0, 1.0, 5):

            u = u0 + fu * (u1 - u0)
            v = v0 + fv * (v1 - v0)

            try:

                p = adaptor.Value(
                    u,
                    v,
                )

                points.append([
                    p.X(),
                    p.Y(),
                    p.Z(),
                ])

            except Exception:
                pass

    return points


def group_envelope(
    faces,
    face_ids,
):

    points = []

    for face_id in face_ids:

        points.extend(
            sample_face(
                faces[face_id - 1]
            )
        )

    points = np.asarray(
        points,
        dtype=float,
    )

    minimum = points.min(
        axis=0
    )

    maximum = points.max(
        axis=0
    )

    center = (
        minimum + maximum
    ) / 2.0

    span = (
        maximum - minimum
    )

    return (
        minimum,
        maximum,
        center,
        span,
    )


def print_group(
    name,
    faces,
    face_ids,
):

    minimum, maximum, center, span = (
        group_envelope(
            faces,
            face_ids,
        )
    )

    print()
    print(name)
    print("-" * len(name))

    print(
        "Faces :",
        len(face_ids)
    )

    print(
        "Min   : "
        f"[{minimum[0]:.3f}, "
        f"{minimum[1]:.3f}, "
        f"{minimum[2]:.3f}]"
    )

    print(
        "Max   : "
        f"[{maximum[0]:.3f}, "
        f"{maximum[1]:.3f}, "
        f"{maximum[2]:.3f}]"
    )

    print(
        "Center: "
        f"[{center[0]:.3f}, "
        f"{center[1]:.3f}, "
        f"{center[2]:.3f}]"
    )

    print(
        "Span  : "
        f"[{span[0]:.3f}, "
        f"{span[1]:.3f}, "
        f"{span[2]:.3f}]"
    )


def main():

    print()
    print(
        "X SLIDER GEOMETRY OWNERSHIP"
    )
    print(
        "==========================="
    )

    shape = load_shape()

    faces = load_faces(shape)

    print_group(
        "X+ CORE REGION",
        faces,
        X_POS,
    )

    print_group(
        "X- CORE REGION",
        faces,
        X_NEG,
    )

    print()
    print(
        "RESULT"
    )
    print(
        "======"
    )

    print(
        "X+ and X- geometry envelopes calculated."
    )


if __name__ == "__main__":
    main()
