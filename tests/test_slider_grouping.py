from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import numpy as np

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopTools import TopTools_IndexedMapOfShape
from OCC.Core.TopExp import topexp

from analysis.slider_analysis import (
    group_undercut_faces,
    summarize_groups,
)


STEP_FILE = (
    PROJECT_ROOT
    / "data"
    / "Part3.stp"
)

MOLD_DIRECTION = np.array(
    [0.0, 0.0, 1.0],
    dtype=float,
)

UNDERCUT_FACE_IDS = [
    10, 12, 13, 15, 28, 30, 31, 33, 37,
    321, 322, 335, 336, 337,
    343, 344, 345,
    353, 354, 355,
    361, 362, 363,
    376, 377, 378,
    384, 385, 386,
    394, 395, 396,
    402, 403, 404,
]


def load_shape():

    reader = STEPControl_Reader()

    if reader.ReadFile(
        str(STEP_FILE)
    ) != IFSelect_RetDone:

        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    return reader.OneShape()


def build_face_map(shape):

    face_map = TopTools_IndexedMapOfShape()

    topexp.MapShapes(
        shape,
        TopAbs_FACE,
        face_map,
    )

    return face_map


def main():

    shape = load_shape()

    face_map = build_face_map(
        shape
    )

    result = group_undercut_faces(
        face_map,
        UNDERCUT_FACE_IDS,
        MOLD_DIRECTION,
    )

    summary = summarize_groups(
        result
    )

    print()
    print("UNDERCUT SLIDER GROUPING")
    print("========================")

    print(
        f"Total undercut faces : "
        f"{len(result['records'])}"
    )

    print()

    for name, data in summary.items():

        print(
            f"{name:<12} : "
            f"{data['count']:>2} faces"
        )

        print(
            f"    Faces : "
            f"{data['faces']}"
        )

    print()
    print("DETAILED FACE ASSIGNMENT")
    print("=========================")

    for record in result["records"]:

        centroid = record[
            "centroid"
        ]

        normal = record[
            "normal"
        ]

        print(
            f"Face {record['face_id']:3d} "
            f"| {record['slider_name']:<2} "
            f"| Normal = "
            f"({normal[0]: .3f}, "
            f"{normal[1]: .3f}, "
            f"{normal[2]: .3f}) "
            f"| Centroid = "
            f"({centroid[0]: .2f}, "
            f"{centroid[1]: .2f}, "
            f"{centroid[2]: .2f})"
        )


if __name__ == "__main__":
    main()
