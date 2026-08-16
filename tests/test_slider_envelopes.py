from pathlib import Path
import sys
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import topexp
from OCC.Core.TopTools import TopTools_IndexedMapOfShape
from OCC.Core.BRepBndLib import brepbndlib
from OCC.Core.Bnd import Bnd_Box

from analysis.slider_analysis import face_normal


STEP_FILE = PROJECT_ROOT / "data" / "Part3.stp"


GROUPS = {
    "SLIDER_X_POS": [
        28, 30, 31, 33,
        353, 354, 355,
        361, 362, 363,
        395, 403,
    ],

    "SLIDER_X_NEG": [
        10, 12, 13, 15,
        336, 344,
        376, 377, 378,
        384, 385, 386,
    ],

    "SLIDER_Y_POS": [
        394, 396, 402, 404,
    ],

    "SLIDER_Y_NEG": [
        335, 337, 343, 345,
    ],
}


def normalize(v):

    v = np.asarray(
        v,
        dtype=float,
    )

    length = np.linalg.norm(v)

    if length < 1e-12:
        return v

    return v / length


def face_bounds(face):

    box = Bnd_Box()

    brepbndlib.Add(
        face,
        box,
    )

    return np.asarray(
        box.Get(),
        dtype=float,
    )


def main():

    reader = STEPControl_Reader()

    if reader.ReadFile(
        str(STEP_FILE)
    ) != IFSelect_RetDone:

        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    shape = reader.OneShape()

    face_map = TopTools_IndexedMapOfShape()

    topexp.MapShapes(
        shape,
        TopAbs_FACE,
        face_map,
    )

    print()
    print("SLIDER FEATURE ENVELOPES")
    print("========================")

    for name, face_ids in GROUPS.items():

        points = []
        normals = []

        for face_id in face_ids:

            face = face_map.FindKey(
                face_id
            )

            bounds = face_bounds(
                face
            )

            xmin, ymin, zmin, xmax, ymax, zmax = bounds

            points.extend([
                [xmin, ymin, zmin],
                [xmax, ymax, zmax],
            ])

            normals.append(
                face_normal(
                    face
                )
            )

        points = np.asarray(
            points,
            dtype=float,
        )

        axis = normalize(
            np.mean(
                [
                    normalize(
                        np.asarray(
                            [
                                n[0],
                                n[1],
                                0.0,
                            ],
                            dtype=float,
                        )
                    )
                    for n in normals
                ],
                axis=0,
            )
        )

        minimum = np.min(
            points,
            axis=0,
        )

        maximum = np.max(
            points,
            axis=0,
        )

        center = (
            minimum +
            maximum
        ) / 2.0

        size = (
            maximum -
            minimum
        )

        print()
        print(name)
        print("-" * len(name))

        print(
            f"Faces       : {len(face_ids)}"
        )

        print(
            f"Axis        : "
            f"[{axis[0]: .4f}, "
            f"{axis[1]: .4f}, "
            f"{axis[2]: .4f}]"
        )

        print(
            f"Min         : "
            f"[{minimum[0]: .3f}, "
            f"{minimum[1]: .3f}, "
            f"{minimum[2]: .3f}]"
        )

        print(
            f"Max         : "
            f"[{maximum[0]: .3f}, "
            f"{maximum[1]: .3f}, "
            f"{maximum[2]: .3f}]"
        )

        print(
            f"Center      : "
            f"[{center[0]: .3f}, "
            f"{center[1]: .3f}, "
            f"{center[2]: .3f}]"
        )

        print(
            f"Envelope    : "
            f"{size[0]: .3f} x "
            f"{size[1]: .3f} x "
            f"{size[2]: .3f}"
        )


if __name__ == "__main__":
    main()
