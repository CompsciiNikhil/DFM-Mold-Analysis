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
    print("UNDERCUT ORIENTATION CHECK")
    print("==========================")
    print()
    print("ID | Nx | Ny | Nz | LATERAL")
    print("----------------------------")

    lateral = []
    z_facing = []

    for face_id in UNDERCUT_FACE_IDS:

        face = face_map.FindKey(
            face_id
        )

        normal = face_normal(
            face
        )

        nx, ny, nz = normal

        lateral_strength = np.sqrt(
            nx * nx +
            ny * ny
        )

        is_lateral = (
            lateral_strength > 0.25
        )

        if is_lateral:
            lateral.append(
                face_id
            )
            label = "YES"
        else:
            z_facing.append(
                face_id
            )
            label = "NO"

        print(
            f"{face_id:3d} | "
            f"{nx: .3f} | "
            f"{ny: .3f} | "
            f"{nz: .3f} | "
            f"{label}"
        )

    print()
    print("SUMMARY")
    print("=======")

    print(
        f"Lateral undercuts : "
        f"{len(lateral)}"
    )

    print(
        f"Z-facing          : "
        f"{len(z_facing)}"
    )

    print()
    print("LATERAL FACES")
    print("-------------")
    print(lateral)

    print()
    print("Z-FACING FACES")
    print("--------------")
    print(z_facing)


if __name__ == "__main__":
    main()
