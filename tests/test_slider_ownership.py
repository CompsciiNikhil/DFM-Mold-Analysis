from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Common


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
        raise RuntimeError("STEP file could not be read.")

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


def main():

    print()
    print("SLIDER OWNERSHIP PRECHECK")
    print("==========================")

    shape = load_shape()

    faces = load_faces(shape)

    print(f"Total faces : {len(faces)}")
    print(f"X+ faces   : {len(X_POS)}")
    print(f"X- faces   : {len(X_NEG)}")

    print()
    print("FACE EXISTENCE")
    print("--------------")

    missing_x_pos = [
        face_id
        for face_id in X_POS
        if face_id > len(faces)
    ]

    missing_x_neg = [
        face_id
        for face_id in X_NEG
        if face_id > len(faces)
    ]

    print(
        "X+ missing :",
        missing_x_pos
    )

    print(
        "X- missing :",
        missing_x_neg
    )

    print()
    print("OWNERSHIP GROUPS")
    print("----------------")

    print(
        "X+ :",
        X_POS
    )

    print(
        "X- :",
        X_NEG
    )

    overlap = sorted(
        set(X_POS) & set(X_NEG)
    )

    print()
    print(
        "Overlap :",
        overlap
    )

    if (
        not missing_x_pos
        and not missing_x_neg
        and not overlap
    ):

        print()
        print(
            "RESULT : X+ / X- ownership groups are valid."
        )

    else:

        print()
        print(
            "RESULT : OWNERSHIP GROUP ERROR."
        )


if __name__ == "__main__":
    main()
