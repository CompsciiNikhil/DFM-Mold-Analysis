from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import numpy as np

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer

from geometry.normal_sampler import sample_face_normals


STEP_FILE = PROJECT_ROOT / "data" / "Part3.stp"

MOLD_DIRECTION = np.array(
    [0.0, 0.0, 1.0],
    dtype=float,
)

FACE_IDS = [
    10,
    12,
    321,
    322,
]

BLOCKER_IDS = [
    17,
    11,
    320,
    18,
    318,
]


def normal_to_array(normal):
    return np.array(
        [
            normal.X(),
            normal.Y(),
            normal.Z(),
        ],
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

    print()
    print(
        "UNDERCUT BLOCKER ORIENTATION TEST"
    )
    print(
        "================================="
    )

    print()
    print(
        f"Mold direction : "
        f"{MOLD_DIRECTION.tolist()}"
    )

    print()

    for face_id in BLOCKER_IDS:

        face = faces[
            face_id - 1
        ]

        normals = sample_face_normals(
            face,
            3,
            3,
        )

        dots = []

        for _, _, normal in normals:

            n = normal_to_array(
                normal
            )

            magnitude = np.linalg.norm(n)

            if magnitude < 1e-12:
                continue

            n /= magnitude

            dot = float(
                np.dot(
                    n,
                    MOLD_DIRECTION,
                )
            )

            dots.append(dot)

        if not dots:
            continue

        print(
            f"FACE {face_id}"
        )
        print(
            "-" * 50
        )

        print(
            f"Samples       : {len(dots)}"
        )

        print(
            f"Min dot       : {min(dots):.6f}"
        )

        print(
            f"Mean dot      : {np.mean(dots):.6f}"
        )

        print(
            f"Max dot       : {max(dots):.6f}"
        )

        print(
            f"Opposite      : "
            f"{'YES' if np.mean(dots) < 0 else 'NO'}"
        )

        print()

    print(
        "CANDIDATE → BLOCKER PAIRS"
    )
    print(
        "-------------------------"
    )

    pairs = [
        (10, 17),
        (12, 11),
        (321, 320),
        (322, 18),
        (322, 318),
    ]

    for candidate, blocker in pairs:

        print(
            f"Candidate Face {candidate}"
            f"  ->  "
            f"Blocking Face {blocker}"
        )


if __name__ == "__main__":
    main()