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


STEP_FILE = PROJECT_ROOT / "data" / "Part3.stp"


GROUPS = {
    "SLIDER_X_POS": (
        [28, 30, 31, 33,
         353, 354, 355,
         361, 362, 363,
         395, 403],
        np.array([0.8701, 0.4929, 0.0]),
    ),

    "SLIDER_X_NEG": (
        [10, 12, 13, 15,
         336, 344,
         376, 377, 378,
         384, 385, 386],
        np.array([-0.8701, -0.4929, 0.0]),
    ),

    "SLIDER_Y_POS": (
        [394, 396, 402, 404],
        np.array([0.3127, 0.9499, 0.0]),
    ),

    "SLIDER_Y_NEG": (
        [335, 337, 343, 345],
        np.array([-0.3127, -0.9499, 0.0]),
    ),
}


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
    print("SLIDER AXIAL PROJECTION")
    print("=======================")

    for name, (face_ids, axis) in GROUPS.items():

        axis = axis / np.linalg.norm(axis)

        points = []

        for face_id in face_ids:

            face = face_map.FindKey(face_id)

            box = Bnd_Box()

            brepbndlib.Add(
                face,
                box,
            )

            xmin, ymin, zmin, xmax, ymax, zmax = box.Get()

            points.extend([
                [xmin, ymin, zmin],
                [xmin, ymin, zmax],
                [xmin, ymax, zmin],
                [xmin, ymax, zmax],
                [xmax, ymin, zmin],
                [xmax, ymin, zmax],
                [xmax, ymax, zmin],
                [xmax, ymax, zmax],
            ])

        points = np.asarray(
            points,
            dtype=float,
        )

        projections = points @ axis

        pmin = float(np.min(projections))
        pmax = float(np.max(projections))

        print()
        print(name)
        print("-" * len(name))

        print(
            f"Axis       : "
            f"[{axis[0]: .4f}, "
            f"{axis[1]: .4f}, "
            f"{axis[2]: .4f}]"
        )

        print(
            f"Min axial  : {pmin:.4f}"
        )

        print(
            f"Max axial  : {pmax:.4f}"
        )

        print(
            f"Axial span : {pmax - pmin:.4f}"
        )


if __name__ == "__main__":
    main()
