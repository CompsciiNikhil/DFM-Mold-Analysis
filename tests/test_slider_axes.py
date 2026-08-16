from pathlib import Path
import sys
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopTools import TopTools_IndexedMapOfShape
from OCC.Core.TopExp import topexp

from analysis.slider_analysis import face_normal


STEP_FILE = PROJECT_ROOT / "data" / "Part3.stp"


LATERAL_FACES = [
    10, 12, 13, 15,
    28, 30, 31, 33,
    335, 336, 337,
    343, 344, 345,
    353, 354, 355,
    361, 362, 363,
    376, 377, 378,
    384, 385, 386,
    394, 395, 396,
    402, 403, 404,
]


def normalize(v):

    v = np.asarray(
        v,
        dtype=float,
    )

    length = np.linalg.norm(v)

    if length < 1e-12:
        return v

    return v / length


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

    records = []

    for face_id in LATERAL_FACES:

        face = face_map.FindKey(
            face_id
        )

        normal = face_normal(
            face
        )

        # -------------------------------------------------
        # LATERAL COMPONENT
        # -------------------------------------------------

        lateral = np.array(
            [
                normal[0],
                normal[1],
                0.0,
            ],
            dtype=float,
        )

        lateral = normalize(
            lateral
        )

        records.append(
            (
                face_id,
                normal,
                lateral,
            )
        )

    # -----------------------------------------------------
    # GROUP BY DOMINANT LATERAL DIRECTION
    # -----------------------------------------------------

    groups = {
        "X+": [],
        "X-": [],
        "Y+": [],
        "Y-": [],
    }

    for face_id, normal, lateral in records:

        x = lateral[0]
        y = lateral[1]

        if abs(x) >= abs(y):

            if x >= 0:
                groups["X+"].append(face_id)
            else:
                groups["X-"].append(face_id)

        else:

            if y >= 0:
                groups["Y+"].append(face_id)
            else:
                groups["Y-"].append(face_id)

    print()
    print("SLIDER AXIS ANALYSIS")
    print("====================")

    for name, faces in groups.items():

        print()
        print(
            f"{name} : "
            f"{len(faces)} faces"
        )

        print(
            faces
        )

    # -----------------------------------------------------
    # MEAN LATERAL AXIS
    # -----------------------------------------------------

    print()
    print("MEAN AXES")
    print("=========")

    for name, face_ids in groups.items():

        if not face_ids:
            continue

        vectors = []

        for face_id in face_ids:

            face = face_map.FindKey(
                face_id
            )

            normal = face_normal(
                face
            )

            lateral = np.array(
                [
                    normal[0],
                    normal[1],
                    0.0,
                ],
                dtype=float,
            )

            lateral = normalize(
                lateral
            )

            vectors.append(
                lateral
            )

        mean_axis = normalize(
            np.mean(
                vectors,
                axis=0,
            )
        )

        print(
            f"{name} axis : "
            f"["
            f"{mean_axis[0]: .4f}, "
            f"{mean_axis[1]: .4f}, "
            f"{mean_axis[2]: .4f}"
            f"]"
        )


if __name__ == "__main__":
    main()
