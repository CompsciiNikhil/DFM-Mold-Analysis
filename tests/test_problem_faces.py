import numpy as np

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer

from geometry.topology import build_topology_maps
from geometry.normal_sampler import sample_face_normals

from analysis.mold_direction import get_mold_direction


STEP_FILE = "data/Part3.stp"

TARGET_FACES = [
    364,
    365,
    367,
]


def main():

    # ---------------------------------------------------------
    # Load STEP
    # ---------------------------------------------------------

    reader = STEPControl_Reader()

    if reader.ReadFile(STEP_FILE) != IFSelect_RetDone:
        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    shape = reader.OneShape()

    # ---------------------------------------------------------
    # Canonical topology
    # ---------------------------------------------------------

    face_map, _, _ = build_topology_maps(shape)

    direction = get_mold_direction()

    print("\nPROBLEM FACE INSPECTION")
    print("-----------------------")

    print(
        f"Mold direction : "
        f"[{direction[0]:.6f}, "
        f"{direction[1]:.6f}, "
        f"{direction[2]:.6f}]"
    )

    # ---------------------------------------------------------
    # Inspect target faces
    # ---------------------------------------------------------

    for face_id in TARGET_FACES:

        face = face_map.FindKey(face_id)

        if face.IsNull():
            print(
                f"\nFace {face_id}: NOT FOUND"
            )
            continue

        samples = sample_face_normals(
            face,
            5,
            5,
        )

        dots = []

        print(
            f"\nFACE {face_id}"
        )
        print(
            "--------"
        )

        print(
            f"Normal samples : {len(samples)}"
        )

        for u, v, normal in samples:

            n = np.array([
                normal.X(),
                normal.Y(),
                normal.Z(),
            ])

            dot = float(
                np.dot(
                    n,
                    direction,
                )
            )

            dots.append(dot)

        if not dots:
            print(
                "No normal samples."
            )
            continue

        dots = np.asarray(
            dots,
            dtype=float,
        )

        print(
            f"Min dot       : {np.min(dots): .6f}"
        )

        print(
            f"Max dot       : {np.max(dots): .6f}"
        )

        print(
            f"Mean dot      : {np.mean(dots): .6f}"
        )

        print(
            f"Mean |dot|    : "
            f"{np.mean(np.abs(dots)): .6f}"
        )

        print(
            f"Positive      : "
            f"{np.sum(dots > 0)}"
        )

        print(
            f"Negative      : "
            f"{np.sum(dots < 0)}"
        )

        print(
            f"Near neutral  : "
            f"{np.sum(np.abs(dots) < 0.05)}"
        )

        print("\nSample dots:")

        for i, dot in enumerate(
            dots,
            start=1,
        ):

            print(
                f"  {i:02d}: {dot: .6f}"
            )


if __name__ == "__main__":
    main()