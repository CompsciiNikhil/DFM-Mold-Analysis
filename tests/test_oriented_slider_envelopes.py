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


def normalize(v):

    v = np.asarray(
        v,
        dtype=float,
    )

    n = np.linalg.norm(v)

    if n < 1e-12:
        raise ValueError(
            "Zero vector."
        )

    return v / n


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
    print("ORIENTED SLIDER ENVELOPES")
    print("=========================")

    for name, (face_ids, axis) in GROUPS.items():

        u = normalize(axis)

        # Perpendicular horizontal direction.
        v = normalize(
            np.array(
                [
                    -u[1],
                    u[0],
                    0.0,
                ]
            )
        )

        # Vertical direction.
        w = np.array(
            [0.0, 0.0, 1.0]
        )

        points = []

        for face_id in face_ids:

            face = face_map.FindKey(
                face_id
            )

            box = Bnd_Box()

            brepbndlib.Add(
                face,
                box,
            )

            (
                xmin,
                ymin,
                zmin,
                xmax,
                ymax,
                zmax,
            ) = box.Get()

            # All 8 corners of the face AABB.
            for x in (xmin, xmax):
                for y in (ymin, ymax):
                    for z in (zmin, zmax):

                        points.append(
                            [x, y, z]
                        )

        points = np.asarray(
            points,
            dtype=float,
        )

        # Project into slider-local coordinates.
        u_values = points @ u
        v_values = points @ v
        w_values = points @ w

        u_min = float(
            np.min(u_values)
        )
        u_max = float(
            np.max(u_values)
        )

        v_min = float(
            np.min(v_values)
        )
        v_max = float(
            np.max(v_values)
        )

        w_min = float(
            np.min(w_values)
        )
        w_max = float(
            np.max(w_values)
        )

        center_local = np.array(
            [
                (u_min + u_max) / 2.0,
                (v_min + v_max) / 2.0,
                (w_min + w_max) / 2.0,
            ]
        )

        center_world = (
            center_local[0] * u
            + center_local[1] * v
            + center_local[2] * w
        )

        print()
        print(name)
        print("-" * len(name))

        print(
            f"U axis : "
            f"[{u[0]: .4f}, "
            f"{u[1]: .4f}, "
            f"{u[2]: .4f}]"
        )

        print(
            f"V axis : "
            f"[{v[0]: .4f}, "
            f"{v[1]: .4f}, "
            f"{v[2]: .4f}]"
        )

        print(
            f"U span : "
            f"{u_max - u_min:.3f} mm"
        )

        print(
            f"V span : "
            f"{v_max - v_min:.3f} mm"
        )

        print(
            f"Z span : "
            f"{w_max - w_min:.3f} mm"
        )

        print(
            f"Local center : "
            f"[{center_local[0]: .3f}, "
            f"{center_local[1]: .3f}, "
            f"{center_local[2]: .3f}]"
        )

        print(
            f"World center : "
            f"[{center_world[0]: .3f}, "
            f"{center_world[1]: .3f}, "
            f"{center_world[2]: .3f}]"
        )


if __name__ == "__main__":
    main()
